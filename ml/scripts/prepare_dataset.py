"""End-to-End Dataset Preparation Script for SWAYAM ML Pipeline.

Orchestrates verification, deduplication, and stratified 70/15/15 splitting
for the four SWAYAM incident classes:
- fire
- road_accident
- flood
- other

Guarantees:
- Reuses SHA-256 cryptographic hashing to prevent duplicate cross-split leakage.
- Validates file decodability and detects corrupted/zero-byte images.
- Refuses to overwrite existing prepared datasets without explicit --force.
- Never deletes raw user files.
- Generates the standardized Dataset Quality Report:
  Class | Total | Train | Validation | Test | Invalid | Duplicate
  along with image dimension statistics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure project root is available in sys.path for direct script execution
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# Import existing verification helpers
from ml.scripts.verify_and_clean_data import (
    KNOWN_CLASSES,
    SUPPORTED_EXTENSIONS,
    compute_sha256,
    inspect_image_file,
)
from ml.scripts.split_dataset import (
    check_destination_empty,
    load_event_metadata,
    split_items,
)

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("prepare_dataset")


def prepare_dataset(
    raw_dir: Path,
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
    metadata_csv: Optional[Path] = None,
    force: bool = False,
    mode: str = "copy",
) -> Dict[str, Any]:
    """Execute end-to-end dataset preparation and report generation."""
    raw_dir = raw_dir.resolve()
    output_dir = output_dir.resolve()

    if not raw_dir.exists():
        raise FileNotFoundError(f"Raw data directory does not exist: {raw_dir}")

    # 1. Overwrite protection
    check_destination_empty(output_dir, force=force)

    # 2. Collect and inspect all raw files by class
    seen_hashes: Dict[str, Tuple[str, Path]] = {}  # sha -> (class, path)

    class_stats: Dict[str, Dict[str, Any]] = {
        cls: {
            "total_raw": 0,
            "valid_unique": [],
            "invalid_files": [],
            "duplicate_files": [],
            "train": [],
            "val": [],
            "test": [],
        }
        for cls in KNOWN_CLASSES
    }

    all_widths: List[int] = []
    all_heights: List[int] = []
    all_aspects: List[float] = []

    for cls in KNOWN_CLASSES:
        cls_dir = raw_dir / cls
        if not cls_dir.exists():
            continue

        for file_path in cls_dir.rglob("*"):
            if not file_path.is_file() or file_path.name == ".gitkeep":
                continue

            class_stats[cls]["total_raw"] += 1
            info = inspect_image_file(file_path)

            # Check invalid / corrupted
            if not info["is_valid"]:
                class_stats[cls]["invalid_files"].append({
                    "path": str(file_path),
                    "filename": file_path.name,
                    "reason": info["error_reason"],
                })
                continue

            # Record dimensions for valid candidate
            if info["dimensions"]:
                w, h = info["dimensions"]
                all_widths.append(w)
                all_heights.append(h)
                all_aspects.append(round(w / h, 3) if h > 0 else 1.0)

            # Check exact duplicate (via SHA-256)
            sha = info["sha256"]
            if sha in seen_hashes:
                prev_cls, prev_path = seen_hashes[sha]
                class_stats[cls]["duplicate_files"].append({
                    "path": str(file_path),
                    "filename": file_path.name,
                    "duplicate_of": str(prev_path),
                    "duplicate_class": prev_cls,
                })
                continue

            seen_hashes[sha] = (cls, file_path)
            class_stats[cls]["valid_unique"].append(file_path)

    # 3. Optional event/group metadata
    event_map = load_event_metadata(metadata_csv)
    if event_map:
        logger.info(f"Loaded event/source metadata for {len(event_map)} images. Group-aware splitting enabled.")
    else:
        logger.info(
            "Notice: No event/source metadata provided. Splitting performed at image level "
            "with exact SHA-256 deduplication. Real-world event-level burst leakage requires explicit event metadata."
        )

    # 4. Perform 70/15/15 split for each class
    for cls in KNOWN_CLASSES:
        valid_items = class_stats[cls]["valid_unique"]
        if not valid_items:
            continue

        if event_map:
            # Group by event_id
            groups: Dict[str, List[Path]] = defaultdict(list)
            for img in valid_items:
                grp = event_map.get(img.name, f"ungrouped_{img.name}")
                groups[grp].append(img)
            
            group_keys = list(groups.keys())
            train_grps, val_grps, test_grps = split_items(
                group_keys, train_ratio, val_ratio, seed=seed + hash(cls) % 1000
            )

            train_imgs = [img for g in train_grps for img in groups[g]]
            val_imgs = [img for g in val_grps for img in groups[g]]
            test_imgs = [img for g in test_grps for img in groups[g]]
        else:
            train_imgs, val_imgs, test_imgs = split_items(
                valid_items, train_ratio, val_ratio, seed=seed + hash(cls) % 1000
            )

        class_stats[cls]["train"] = train_imgs
        class_stats[cls]["val"] = val_imgs
        class_stats[cls]["test"] = test_imgs

        # Copy/link to destination
        for split_name, img_list in [("train", train_imgs), ("val", val_imgs), ("test", test_imgs)]:
            dest_dir = output_dir / split_name / cls
            dest_dir.mkdir(parents=True, exist_ok=True)

            for img in img_list:
                dest_file = dest_dir / img.name
                if mode == "symlink":
                    try:
                        dest_file.symlink_to(img.resolve())
                    except OSError:
                        shutil.copy2(img, dest_file)
                else:
                    shutil.copy2(img, dest_file)

    # 5. Compute summary and dimension statistics
    dimension_stats = {}
    if all_widths and all_heights:
        dimension_stats = {
            "min_width": min(all_widths),
            "max_width": max(all_widths),
            "avg_width": round(sum(all_widths) / len(all_widths), 1),
            "min_height": min(all_heights),
            "max_height": max(all_heights),
            "avg_height": round(sum(all_heights) / len(all_heights), 1),
            "min_aspect_ratio": min(all_aspects),
            "max_aspect_ratio": max(all_aspects),
            "avg_aspect_ratio": round(sum(all_aspects) / len(all_aspects), 3),
        }

    report = {
        "raw_dir": str(raw_dir),
        "output_dir": str(output_dir),
        "seed": seed,
        "train_ratio": train_ratio,
        "val_ratio": val_ratio,
        "test_ratio": round(1.0 - train_ratio - val_ratio, 4),
        "class_table": {
            cls: {
                "total": class_stats[cls]["total_raw"],
                "train": len(class_stats[cls]["train"]),
                "validation": len(class_stats[cls]["val"]),
                "test": len(class_stats[cls]["test"]),
                "invalid": len(class_stats[cls]["invalid_files"]),
                "duplicate": len(class_stats[cls]["duplicate_files"]),
            }
            for cls in KNOWN_CLASSES
        },
        "totals": {
            "total_raw": sum(class_stats[cls]["total_raw"] for cls in KNOWN_CLASSES),
            "train": sum(len(class_stats[cls]["train"]) for cls in KNOWN_CLASSES),
            "validation": sum(len(class_stats[cls]["val"]) for cls in KNOWN_CLASSES),
            "test": sum(len(class_stats[cls]["test"]) for cls in KNOWN_CLASSES),
            "invalid": sum(len(class_stats[cls]["invalid_files"]) for cls in KNOWN_CLASSES),
            "duplicate": sum(len(class_stats[cls]["duplicate_files"]) for cls in KNOWN_CLASSES),
        },
        "dimension_stats": dimension_stats,
        "has_event_metadata": bool(event_map),
        "details": {
            cls: {
                "invalid_files": class_stats[cls]["invalid_files"],
                "duplicate_files": class_stats[cls]["duplicate_files"],
            }
            for cls in KNOWN_CLASSES
        },
    }
    return report


def print_quality_report(report: Dict[str, Any]) -> None:
    """Print the standardized human-readable quality report."""
    print("\n" + "=" * 76)
    print("                     SWAYAM DATASET QUALITY REPORT                      ")
    print("=" * 76)
    print(f"Source Directory:      {report['raw_dir']}")
    print(f"Target Directory:      {report['output_dir']}")
    print(f"Partition Ratios:      {report['train_ratio']*100:.0f}% Train / "
          f"{report['val_ratio']*100:.0f}% Val / {report['test_ratio']*100:.0f}% Test")
    print(f"Random Seed:           {report['seed']}")
    print(f"Event/Group Metadata:  {'Enabled' if report['has_event_metadata'] else 'None (Image-level split)'}")
    print("-" * 76)

    # Standardized Report Table:
    # Class | Total | Train | Validation | Test | Invalid | Duplicate
    print(f"{'Class':<15} | {'Total':>7} | {'Train':>7} | {'Validation':>10} | {'Test':>6} | {'Invalid':>7} | {'Duplicate':>9}")
    print(f"{'-'*15}-+-{'-'*7}-+-{'-'*7}-+-{'-'*10}-+-{'-'*6}-+-{'-'*7}-+-{'-'*9}")

    for cls in KNOWN_CLASSES:
        row = report["class_table"][cls]
        print(f"{cls:<15} | {row['total']:>7} | {row['train']:>7} | {row['validation']:>10} | "
              f"{row['test']:>6} | {row['invalid']:>7} | {row['duplicate']:>9}")

    print(f"{'-'*15}-+-{'-'*7}-+-{'-'*7}-+-{'-'*10}-+-{'-'*6}-+-{'-'*7}-+-{'-'*9}")
    totals = report["totals"]
    print(f"{'TOTAL':<15} | {totals['total_raw']:>7} | {totals['train']:>7} | {totals['validation']:>10} | "
          f"{totals['test']:>6} | {totals['invalid']:>7} | {totals['duplicate']:>9}")
    print("-" * 76)

    # Image Dimension Statistics
    stats = report.get("dimension_stats")
    if stats:
        print("Image Dimension Statistics:")
        print(f"  • Width (px)  : min={stats['min_width']}, max={stats['max_width']}, avg={stats['avg_width']}")
        print(f"  • Height (px) : min={stats['min_height']}, max={stats['max_height']}, avg={stats['avg_height']}")
        print(f"  • Aspect Ratio: min={stats['min_aspect_ratio']}, max={stats['max_aspect_ratio']}, avg={stats['avg_aspect_ratio']}")
    else:
        print("Image Dimension Statistics: (No valid candidate images inspected)")

    print("=" * 76 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify, deduplicate, and split raw images for SWAYAM ML pipeline."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("ml/data/raw"),
        help="Root directory of raw class images (default: ml/data/raw)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("ml/data/dataset"),
        help="Target directory for train/val/test splits (default: ml/data/dataset)",
    )
    parser.add_argument(
        "--train-ratio",
        type=float,
        default=0.70,
        help="Fraction for training split (default: 0.70)",
    )
    parser.add_argument(
        "--val-ratio",
        type=float,
        default=0.15,
        help="Fraction for validation split (default: 0.15)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic random seed (default: 42)",
    )
    parser.add_argument(
        "--metadata-csv",
        type=Path,
        default=None,
        help="Optional CSV file with filename and event_id columns to avoid event-level burst leakage",
    )
    parser.add_argument(
        "--mode",
        choices=["copy", "symlink"],
        default="copy",
        help="File transfer mode: copy or symlink (default: copy)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing prepared dataset if output directory already contains images",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional output path for quality report JSON",
    )

    args = parser.parse_args()

    try:
        report = prepare_dataset(
            raw_dir=args.raw_dir,
            output_dir=args.output_dir,
            train_ratio=args.train_ratio,
            val_ratio=args.val_ratio,
            seed=args.seed,
            metadata_csv=args.metadata_csv,
            force=args.force,
            mode=args.mode,
        )
    except Exception as err:
        logger.error(f"Dataset preparation failed: {err}")
        sys.exit(1)

    print_quality_report(report)

    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        logger.info(f"Report saved to: {args.report_json}")


if __name__ == "__main__":
    main()

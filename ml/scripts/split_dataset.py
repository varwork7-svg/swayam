"""Dataset Splitting Script for SWAYAM ML Pipeline.

Performs stratified train / validation / test dataset splitting (70% / 15% / 15%).
Preserves class labels: fire, road_accident, flood, other.
Ensures exact duplicate prevention via SHA-256 hash tracking.
Includes optional event/group metadata support to prevent event-level leakage.
Refuses to silently overwrite existing datasets without explicit --force flag.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import os
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("split_dataset")

KNOWN_CLASSES = ["fire", "road_accident", "flood", "other"]
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def load_event_metadata(csv_path: Optional[Path]) -> Dict[str, str]:
    """Load optional event/source metadata mapping filename -> event_id."""
    if not csv_path or not csv_path.exists():
        return {}
    mapping = {}
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            fname = row.get("filename") or row.get("file")
            event_id = row.get("event_id") or row.get("event") or row.get("group")
            if fname and event_id:
                mapping[Path(fname).name] = str(event_id).strip()
    return mapping


def check_destination_empty(output_dir: Path, force: bool = False) -> None:
    """Ensure destination directory doesn't already contain images unless force=True."""
    for split in ["train", "val", "test"]:
        split_dir = output_dir / split
        if split_dir.exists():
            existing = [p for p in split_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"]
            if existing:
                if not force:
                    raise FileExistsError(
                        f"Target split directory '{split_dir}' already contains {len(existing)} "
                        f"images. Refusing to overwrite. Use --force to clear and overwrite."
                    )
                else:
                    logger.warning(f"--force specified: Removing {len(existing)} existing files from '{split_dir}'")
                    for p in existing:
                        p.unlink()


def collect_images_by_class(raw_dir: Path) -> Tuple[Dict[str, List[Path]], Dict[str, Any]]:
    """Scan raw directory and group valid unique images by class."""
    class_images: Dict[str, List[Path]] = {cls: [] for cls in KNOWN_CLASSES}
    seen_hashes: Dict[str, Path] = {}
    skipped_duplicates: List[Tuple[Path, Path]] = []
    skipped_unsupported: List[Path] = []

    for file_path in raw_dir.rglob("*"):
        if not file_path.is_file() or file_path.name == ".gitkeep":
            continue

        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            skipped_unsupported.append(file_path)
            continue

        if file_path.stat().st_size == 0:
            continue

        # Detect class from directory structure
        matched_class = None
        for part in file_path.relative_to(raw_dir).parts:
            if part.lower() in KNOWN_CLASSES:
                matched_class = part.lower()
                break

        if not matched_class:
            logger.warning(f"Skipping {file_path.name}: Cannot map to a known class (fire, road_accident, flood, other)")
            continue

        # Duplicate detection
        sha = compute_sha256(file_path)
        if sha in seen_hashes:
            skipped_duplicates.append((file_path, seen_hashes[sha]))
            continue
        seen_hashes[sha] = file_path

        class_images[matched_class].append(file_path)

    stats = {
        "total_collected": sum(len(v) for v in class_images.values()),
        "skipped_duplicates": len(skipped_duplicates),
        "skipped_unsupported": len(skipped_unsupported),
    }
    return class_images, stats


def split_items(
    items: List[Any],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> Tuple[List[Any], List[Any], List[Any]]:
    """Deterministic random split of items into train, val, and test partitions."""
    shuffled = list(items)
    rng = random.Random(seed)
    rng.shuffle(shuffled)

    n_total = len(shuffled)
    n_train = int(round(n_total * train_ratio))
    n_val = int(round(n_total * val_ratio))
    
    # Adjust in case rounding creates out-of-bounds or zero-test
    if n_total >= 3 and (n_train + n_val >= n_total):
        n_train = max(1, n_train - 1)
    
    train_items = shuffled[:n_train]
    val_items = shuffled[n_train:n_train + n_val]
    test_items = shuffled[n_train + n_val:]

    return train_items, val_items, test_items


def perform_split(
    raw_dir: Path,
    output_dir: Path,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
    mode: str = "copy",
    metadata_csv: Optional[Path] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """Execute the dataset split and populate destination folders."""
    test_ratio = round(1.0 - train_ratio - val_ratio, 4)
    if not (0.0 < train_ratio < 1.0 and 0.0 < val_ratio < 1.0 and test_ratio > 0.0):
        raise ValueError(f"Invalid split ratios: {train_ratio=}, {val_ratio=}, {test_ratio=}")

    check_destination_empty(output_dir, force=force)

    class_images, stats = collect_images_by_class(raw_dir)
    event_map = load_event_metadata(metadata_csv)

    if event_map:
        logger.info(f"Loaded event metadata for {len(event_map)} images. Group-aware splitting enabled.")
    else:
        logger.warning(
            "NOTICE: No event/source metadata provided. Splitting is performed at individual "
            "image level with exact SHA-256 deduplication. Real-world event-level burst leakage "
            "cannot be automatically detected without explicit event metadata."
        )

    split_counts: Dict[str, Dict[str, int]] = {
        cls: {"train": 0, "val": 0, "test": 0, "total": 0} for cls in KNOWN_CLASSES
    }

    manifest: List[Dict[str, str]] = []

    for cls in KNOWN_CLASSES:
        images = class_images[cls]
        split_counts[cls]["total"] = len(images)

        if len(images) == 0:
            continue

        if event_map:
            # Group by event_id
            groups: Dict[str, List[Path]] = defaultdict(list)
            for img in images:
                grp = event_map.get(img.name, f"ungrouped_{img.name}")
                groups[grp].append(img)
            
            group_keys = list(groups.keys())
            train_groups, val_groups, test_groups = split_items(
                group_keys, train_ratio, val_ratio, seed=seed + hash(cls) % 1000
            )

            train_imgs = [img for g in train_groups for img in groups[g]]
            val_imgs = [img for g in val_groups for img in groups[g]]
            test_imgs = [img for g in test_groups for img in groups[g]]
        else:
            train_imgs, val_imgs, test_imgs = split_items(
                images, train_ratio, val_ratio, seed=seed + hash(cls) % 1000
            )

        split_assignments = [
            ("train", train_imgs),
            ("val", val_imgs),
            ("test", test_imgs),
        ]

        for split_name, item_list in split_assignments:
            dest_dir = output_dir / split_name / cls
            dest_dir.mkdir(parents=True, exist_ok=True)

            for img_path in item_list:
                dest_file = dest_dir / img_path.name
                if mode == "symlink":
                    try:
                        dest_file.symlink_to(img_path.resolve())
                    except OSError:
                        # Fallback to copy if symlink fails (e.g. non-admin Windows)
                        shutil.copy2(img_path, dest_file)
                else:
                    shutil.copy2(img_path, dest_file)

                split_counts[cls][split_name] += 1
                manifest.append({
                    "original_path": str(img_path.resolve()),
                    "destination_path": str(dest_file.resolve()),
                    "class": cls,
                    "split": split_name,
                })

    summary = {
        "raw_dir": str(raw_dir.resolve()),
        "output_dir": str(output_dir.resolve()),
        "seed": seed,
        "mode": mode,
        "ratios": {"train": train_ratio, "val": val_ratio, "test": test_ratio},
        "has_event_metadata": bool(event_map),
        "split_counts": split_counts,
        "total_images": sum(v["total"] for v in split_counts.values()),
        "total_train": sum(v["train"] for v in split_counts.values()),
        "total_val": sum(v["val"] for v in split_counts.values()),
        "total_test": sum(v["test"] for v in split_counts.values()),
        "skipped_exact_duplicates": stats["skipped_duplicates"],
        "skipped_unsupported_files": stats["skipped_unsupported"],
    }
    return summary


def print_split_summary(summary: Dict[str, Any]) -> None:
    """Print readable summary table of dataset split."""
    print("\n" + "=" * 68)
    print("                SWAYAM DATASET SPLIT SUMMARY                ")
    print("=" * 68)
    print(f"Source Directory:      {summary['raw_dir']}")
    print(f"Destination:           {summary['output_dir']}")
    print(f"Random Seed:           {summary['seed']}")
    print(f"Transfer Mode:         {summary['mode']}")
    print(f"Split Ratios:          {summary['ratios']['train']*100:.0f}% Train / "
          f"{summary['ratios']['val']*100:.0f}% Val / {summary['ratios']['test']*100:.0f}% Test")
    print(f"Group/Event Metadata:  {'Enabled' if summary['has_event_metadata'] else 'None (Image-level split)'}")
    print(f"Skipped Duplicates:    {summary['skipped_exact_duplicates']}")
    print("-" * 68)
    print(f"{'Class':<16} | {'Train':>8} | {'Val':>8} | {'Test':>8} | {'Total':>8}")
    print("-" * 68)
    for cls in KNOWN_CLASSES:
        counts = summary["split_counts"][cls]
        print(f"{cls:<16} | {counts['train']:>8} | {counts['val']:>8} | {counts['test']:>8} | {counts['total']:>8}")
    print("-" * 68)
    print(f"{'TOTAL':<16} | {summary['total_train']:>8} | {summary['total_val']:>8} | "
          f"{summary['total_test']:>8} | {summary['total_images']:>8}")
    print("=" * 68 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Split raw images into train/validation/test partitions for SWAYAM ML pipeline."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("ml/data/raw"),
        help="Input raw dataset directory containing class subfolders (default: ml/data/raw)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("ml/data/dataset"),
        help="Target directory to create train/val/test splits (default: ml/data/dataset)",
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
        "--mode",
        choices=["copy", "symlink"],
        default="copy",
        help="File transfer mode: copy or symlink (default: copy)",
    )
    parser.add_argument(
        "--metadata-csv",
        type=Path,
        default=None,
        help="Optional CSV file with filename and event_id columns to avoid event-level leakage",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing images in target split directories without aborting",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional output path for split manifest JSON summary",
    )

    args = parser.parse_args()

    try:
        summary = perform_split(
            raw_dir=args.raw_dir,
            output_dir=args.output_dir,
            train_ratio=args.train_ratio,
            val_ratio=args.val_ratio,
            seed=args.seed,
            mode=args.mode,
            metadata_csv=args.metadata_csv,
            force=args.force,
        )
    except Exception as err:
        logger.error(f"Dataset split failed: {str(err)}")
        sys.exit(1)

    print_split_summary(summary)

    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        logger.info(f"Split summary written to: {args.report_json}")


if __name__ == "__main__":
    main()

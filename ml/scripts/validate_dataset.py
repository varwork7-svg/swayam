"""Dataset Validation and Reporting Utility for SWAYAM ML Pipeline.

Inspects prepared dataset partitions (train, val, test) and reports:
- Total images and class distributions.
- Train / Val / Test partition counts.
- Corrupted or zero-byte files.
- Unsupported extensions or format anomalies.
- Exact duplicate detection across or within partitions.
- Image dimension statistics (min, max, mean width/height, aspect ratios).
- Low-resolution warnings (< 224x224 pixels).

This utility is strictly read-only and does not modify the dataset.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("validate_dataset")

KNOWN_CLASSES = ["fire", "road_accident", "flood", "other"]
EXPECTED_SPLITS = ["train", "val", "test"]
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MIN_RECOMMENDED_DIM = 224


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def inspect_image_dimensions(file_path: Path) -> Tuple[Optional[Tuple[int, int]], Optional[str], Optional[str]]:
    """Inspect image dimensions and format using PIL or return None.
    
    Returns (dimensions, format, error_reason).
    """
    if not HAS_PIL:
        return None, None, None
    try:
        with Image.open(file_path) as img:
            return img.size, img.format, None
    except Exception as exc:
        return None, None, f"Failed to decode: {str(exc)}"


def validate_dataset(dataset_dir: Path) -> Dict[str, Any]:
    """Inspect dataset directory and generate detailed statistics."""
    dataset_dir = dataset_dir.resolve()
    if not dataset_dir.exists():
        raise FileNotFoundError(f"Dataset directory does not exist: {dataset_dir}")

    total_images = 0
    split_counts: Dict[str, Dict[str, int]] = {
        s: {c: 0 for c in KNOWN_CLASSES} for s in EXPECTED_SPLITS
    }
    class_totals: Dict[str, int] = {c: 0 for c in KNOWN_CLASSES}

    corrupt_files: List[Dict[str, str]] = []
    unsupported_files: List[Dict[str, str]] = []
    low_res_images: List[Dict[str, Any]] = []

    # Duplicate tracking: hash -> list of (split, class, path)
    sha_map: Dict[str, List[Dict[str, str]]] = defaultdict(list)

    widths: List[int] = []
    heights: List[int] = []
    aspect_ratios: List[float] = []

    for file_path in dataset_dir.rglob("*"):
        if not file_path.is_file() or file_path.name == ".gitkeep":
            continue

        rel_parts = file_path.relative_to(dataset_dir).parts
        split_name = rel_parts[0] if len(rel_parts) > 0 else "unknown"
        class_name = rel_parts[1] if len(rel_parts) > 1 else "unknown"

        # Check unsupported extension
        ext = file_path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            unsupported_files.append({
                "path": str(file_path),
                "reason": f"Unsupported extension '{ext}'",
            })
            continue

        # Check file size
        size = file_path.stat().st_size
        if size == 0:
            corrupt_files.append({
                "path": str(file_path),
                "reason": "Zero-byte file",
            })
            continue

        # Hash for duplicates
        try:
            sha = compute_sha256(file_path)
            sha_map[sha].append({
                "split": split_name,
                "class": class_name,
                "path": str(file_path),
            })
        except Exception as exc:
            corrupt_files.append({
                "path": str(file_path),
                "reason": f"Hash computation error: {str(exc)}",
            })
            continue

        # Dimension and format inspection
        dims, fmt, err = inspect_image_dimensions(file_path)
        if err:
            corrupt_files.append({
                "path": str(file_path),
                "reason": err,
            })
            continue

        if dims:
            w, h = dims
            widths.append(w)
            heights.append(h)
            aspect_ratios.append(round(w / h, 3) if h > 0 else 1.0)

            if w < MIN_RECOMMENDED_DIM or h < MIN_RECOMMENDED_DIM:
                low_res_images.append({
                    "path": str(file_path),
                    "dimensions": f"{w}x{h}",
                })

        total_images += 1
        if split_name in split_counts and class_name in split_counts[split_name]:
            split_counts[split_name][class_name] += 1
        if class_name in class_totals:
            class_totals[class_name] += 1

    # Identify duplicates
    duplicates_within_split: List[Dict[str, Any]] = []
    duplicates_across_splits: List[Dict[str, Any]] = []

    for sha, occurrences in sha_map.items():
        if len(occurrences) > 1:
            splits_involved = {o["split"] for o in occurrences}
            if len(splits_involved) > 1:
                duplicates_across_splits.append({
                    "sha256": sha,
                    "occurrences": occurrences,
                })
            else:
                duplicates_within_split.append({
                    "sha256": sha,
                    "occurrences": occurrences,
                })

    # Compute dimension statistics
    dimension_stats = {}
    if widths and heights:
        dimension_stats = {
            "min_width": min(widths),
            "max_width": max(widths),
            "avg_width": round(sum(widths) / len(widths), 1),
            "min_height": min(heights),
            "max_height": max(heights),
            "avg_height": round(sum(heights) / len(heights), 1),
            "min_aspect_ratio": min(aspect_ratios),
            "max_aspect_ratio": max(aspect_ratios),
            "avg_aspect_ratio": round(sum(aspect_ratios) / len(aspect_ratios), 3),
        }

    return {
        "dataset_dir": str(dataset_dir),
        "total_valid_images": total_images,
        "split_counts": split_counts,
        "class_totals": class_totals,
        "corrupt_files_count": len(corrupt_files),
        "unsupported_files_count": len(unsupported_files),
        "low_res_count": len(low_res_images),
        "duplicates_within_split": duplicates_within_split,
        "duplicates_across_splits": duplicates_across_splits,
        "dimension_stats": dimension_stats,
        "details": {
            "corrupt_files": corrupt_files,
            "unsupported_files": unsupported_files,
            "low_res_images": low_res_images[:20],
        },
    }


def print_validation_report(res: Dict[str, Any]) -> None:
    """Print readable validation summary to stdout."""
    print("\n" + "=" * 70)
    print("                 SWAYAM DATASET VALIDATION REPORT                 ")
    print("=" * 70)
    print(f"Dataset Root:          {res['dataset_dir']}")
    print(f"Total Valid Images:    {res['total_valid_images']}")
    print(f"Corrupt / Unreadable:  {res['corrupt_files_count']}")
    print(f"Unsupported Files:     {res['unsupported_files_count']}")
    print(f"Low-Res (<{MIN_RECOMMENDED_DIM}px):       {res['low_res_count']}")
    print(f"Duplicates within split:  {len(res['duplicates_within_split'])}")
    print(f"Duplicates across splits: {len(res['duplicates_across_splits'])} "
          f"{'(!) DATA LEAKAGE WARNING' if res['duplicates_across_splits'] else ''}")
    print("-" * 70)
    print("Partition & Class Distribution:")
    print(f"{'Class':<16} | {'Train':>8} | {'Val':>8} | {'Test':>8} | {'Class Total':>12}")
    print("-" * 70)
    for cls in KNOWN_CLASSES:
        train_c = res["split_counts"].get("train", {}).get(cls, 0)
        val_c = res["split_counts"].get("val", {}).get(cls, 0)
        test_c = res["split_counts"].get("test", {}).get(cls, 0)
        total_c = res["class_totals"].get(cls, 0)
        print(f"{cls:<16} | {train_c:>8} | {val_c:>8} | {test_c:>8} | {total_c:>12}")
    print("-" * 70)

    stats = res.get("dimension_stats")
    if stats:
        print("Image Dimensions Statistics:")
        print(f"  • Width  : min={stats['min_width']}px, max={stats['max_width']}px, "
              f"avg={stats['avg_width']}px")
        print(f"  • Height : min={stats['min_height']}px, max={stats['max_height']}px, "
              f"avg={stats['avg_height']}px")
        print(f"  • Aspect : min={stats['min_aspect_ratio']}, max={stats['max_aspect_ratio']}, "
              f"avg={stats['avg_aspect_ratio']}")
    else:
        print("Image Dimensions Statistics: (No dimensional data available or PIL not installed)")
    print("=" * 70 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate and report statistics for a SWAYAM dataset directory."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path("ml/data/dataset"),
        help="Root directory of dataset containing train/val/test splits (default: ml/data/dataset)",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional path to output JSON validation report",
    )

    args = parser.parse_args()

    try:
        report = validate_dataset(args.dataset_dir)
    except Exception as err:
        logger.error(f"Validation failed: {str(err)}")
        return

    print_validation_report(report)

    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        logger.info(f"Validation JSON report saved to: {args.report_json}")


if __name__ == "__main__":
    main()

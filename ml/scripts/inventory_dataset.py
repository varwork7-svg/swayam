"""Dataset Inventory and Reporting Script for SWAYAM ML Pipeline.

Recursively inventories and audits an image directory (raw or split) to report:
- Total image count and class breakdown
- File extension breakdown
- Image dimension statistics (min, max, mean width/height, aspect ratios)
- Unusually small images (< 224x224 pixels)
- Corrupted / zero-byte / unreadable images
- Exact duplicate images (via SHA-256 hash)
- Near-duplicate images (via pHash if imagehash is installed)
- Per-source and per-license breakdown if dataset_sources.csv exists
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    from PIL import Image, UnidentifiedImageError
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import imagehash
    HAS_IMAGEHASH = True
except ImportError:
    HAS_IMAGEHASH = False

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("inventory_dataset")

KNOWN_CLASSES = ["fire", "road_accident", "flood", "other"]
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_MIN_DIMENSION = 224


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def load_dataset_sources(sources_csv: Optional[Path]) -> Dict[str, Dict[str, str]]:
    """Load metadata mapping from filename -> {class, source, license, source_url}."""
    if not sources_csv or not sources_csv.exists() or not sources_csv.is_file():
        return {}

    manifest: Dict[str, Dict[str, str]] = {}
    try:
        with open(sources_csv, "r", encoding="utf-8") as f:
            # Skip comment lines
            lines = [line for line in f if not line.strip().startswith("#")]
            reader = csv.DictReader(lines)
            for row in reader:
                fname = row.get("filename", "").strip()
                if fname:
                    normalized = fname.replace("\\", "/")
                    entry = {
                        "class": row.get("class", "").strip().lower(),
                        "source": row.get("source", "Unknown").strip(),
                        "license": row.get("license", "Unspecified").strip(),
                        "source_url": row.get("source_url", "").strip(),
                    }
                    manifest[normalized] = entry
                    manifest[Path(fname).name] = entry
    except Exception as exc:
        logger.warning(f"Could not parse sources CSV '{sources_csv}': {exc}")
    return manifest


def inventory_directory(
    data_dir: Path,
    sources_csv: Optional[Path] = None,
    min_dimension: int = DEFAULT_MIN_DIMENSION,
    check_phash: bool = True,
    phash_threshold: int = 4,
) -> Dict[str, Any]:
    """Execute complete inventory of the dataset directory."""
    data_dir = data_dir.resolve()
    if not data_dir.exists():
        raise FileNotFoundError(f"Target directory does not exist: {data_dir}")

    sources_map = load_dataset_sources(sources_csv)

    all_files: List[Path] = [
        p for p in data_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"
    ]

    total_scanned = len(all_files)
    extension_counts: Dict[str, int] = defaultdict(int)
    class_counts: Dict[str, int] = {cls: 0 for cls in KNOWN_CLASSES}
    class_counts["unclassified"] = 0

    valid_images: List[Dict[str, Any]] = []
    corrupt_images: List[Dict[str, Any]] = []
    unsupported_files: List[Dict[str, Any]] = []
    small_images: List[Dict[str, Any]] = []

    sha_seen: Dict[str, str] = {}  # sha -> original_file_path
    exact_duplicates: List[Dict[str, Any]] = []

    phash_seen: List[Tuple[Any, str]] = []  # (phash, file_path)
    near_duplicates: List[Dict[str, Any]] = []

    widths: List[int] = []
    heights: List[int] = []
    aspect_ratios: List[float] = []

    for file_path in all_files:
        ext = file_path.suffix.lower()
        extension_counts[ext or "[no-extension]"] += 1

        rel_path = file_path.relative_to(data_dir)
        size_bytes = file_path.stat().st_size

        # Detect class from parent directory parts or sources manifest
        detected_class = "unclassified"
        for part in rel_path.parts:
            if part.lower() in KNOWN_CLASSES:
                detected_class = part.lower()
                break

        if detected_class == "unclassified" and file_path.name in sources_map:
            detected_class = sources_map[file_path.name].get("class", "unclassified")

        # Check unsupported extension
        if ext not in SUPPORTED_EXTENSIONS:
            unsupported_files.append({
                "path": str(file_path),
                "filename": file_path.name,
                "reason": f"Unsupported extension '{ext}'",
                "class": detected_class,
            })
            continue

        # Check zero-byte file
        if size_bytes == 0:
            corrupt_images.append({
                "path": str(file_path),
                "filename": file_path.name,
                "reason": "Zero-byte file",
                "class": detected_class,
            })
            continue

        # Compute SHA-256
        try:
            sha = compute_sha256(file_path)
        except Exception as exc:
            corrupt_images.append({
                "path": str(file_path),
                "filename": file_path.name,
                "reason": f"Hash computation error: {exc}",
                "class": detected_class,
            })
            continue

        # Check exact duplicate
        if sha in sha_seen:
            exact_duplicates.append({
                "path": str(file_path),
                "filename": file_path.name,
                "duplicate_of": sha_seen[sha],
                "sha256": sha,
                "class": detected_class,
            })
            continue
        else:
            sha_seen[sha] = str(file_path)

        # Inspect dimensions and integrity via PIL
        img_dims: Optional[Tuple[int, int]] = None
        img_fmt: Optional[str] = None
        if HAS_PIL:
            try:
                with Image.open(file_path) as img:
                    img.verify()
                with Image.open(file_path) as img:
                    img.load()
                    img_dims = img.size
                    img_fmt = img.format
            except Exception as exc:
                corrupt_images.append({
                    "path": str(file_path),
                    "filename": file_path.name,
                    "reason": f"Decodability/corrupt error: {exc}",
                    "class": detected_class,
                })
                continue
        else:
            # Fallback magic bytes check
            try:
                with open(file_path, "rb") as f:
                    header = f.read(16)
                if not (header.startswith(b"\xff\xd8\xff") or
                        header.startswith(b"\x89PNG\r\n\x1a\n") or
                        (header.startswith(b"RIFF") and header[8:12] == b"WEBP")):
                    corrupt_images.append({
                        "path": str(file_path),
                        "filename": file_path.name,
                        "reason": "Invalid magic bytes header",
                        "class": detected_class,
                    })
                    continue
            except Exception as exc:
                corrupt_images.append({
                    "path": str(file_path),
                    "filename": file_path.name,
                    "reason": f"Read error: {exc}",
                    "class": detected_class,
                })
                continue

        # Check dimensions
        if img_dims:
            w, h = img_dims
            widths.append(w)
            heights.append(h)
            aspect_ratios.append(round(w / h, 3) if h > 0 else 1.0)
            if w < min_dimension or h < min_dimension:
                small_images.append({
                    "path": str(file_path),
                    "filename": file_path.name,
                    "dimensions": f"{w}x{h}",
                    "class": detected_class,
                })

        # Perceptual hash near-duplicate detection
        if check_phash and HAS_IMAGEHASH and HAS_PIL:
            try:
                with Image.open(file_path) as img:
                    curr_phash = imagehash.phash(img)
                is_near_dup = False
                for prev_phash, original_file in phash_seen:
                    dist = curr_phash - prev_phash
                    if dist <= phash_threshold:
                        near_duplicates.append({
                            "path": str(file_path),
                            "filename": file_path.name,
                            "near_duplicate_of": original_file,
                            "distance": dist,
                            "class": detected_class,
                        })
                        is_near_dup = True
                        break
                if not is_near_dup:
                    phash_seen.append((curr_phash, str(file_path)))
            except Exception:
                pass

        posix_rel = str(file_path.relative_to(data_dir)).replace("\\", "/")
        valid_images.append({
            "path": str(file_path),
            "filename": file_path.name,
            "rel_path": posix_rel,
            "class": detected_class,
            "dimensions": f"{img_dims[0]}x{img_dims[1]}" if img_dims else "unknown",
            "format": img_fmt or ext.replace(".", "").upper(),
        })
        class_counts[detected_class] += 1

    # Source and License Breakdowns
    source_counts: Dict[str, int] = defaultdict(int)
    license_counts: Dict[str, int] = defaultdict(int)
    matched_manifest_count = 0

    if sources_map:
        for v in valid_images:
            fname = v["filename"]
            rel = v.get("rel_path", fname)
            matched_entry = sources_map.get(rel) or sources_map.get(fname)
            if matched_entry:
                matched_manifest_count += 1
                source_counts[matched_entry["source"]] += 1
                license_counts[matched_entry["license"]] += 1
            else:
                source_counts["Unlisted in Manifest"] += 1
                license_counts["Unlisted in Manifest"] += 1

    # Dimension Summary
    dimension_stats: Dict[str, Any] = {}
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

    report = {
        "target_dir": str(data_dir),
        "total_files_scanned": total_scanned,
        "valid_images_count": len(valid_images),
        "class_counts": dict(class_counts),
        "extension_counts": dict(extension_counts),
        "corrupt_images_count": len(corrupt_images),
        "unsupported_files_count": len(unsupported_files),
        "exact_duplicates_count": len(exact_duplicates),
        "near_duplicates_count": len(near_duplicates),
        "small_images_count": len(small_images),
        "min_dimension_threshold": min_dimension,
        "dimension_stats": dimension_stats,
        "sources_summary": {
            "manifest_file": str(sources_csv.resolve()) if sources_csv and sources_csv.exists() else None,
            "manifest_entries": len(sources_map),
            "matched_entries": matched_manifest_count,
            "by_source": dict(source_counts),
            "by_license": dict(license_counts),
        },
        "details": {
            "corrupt_images": corrupt_images,
            "unsupported_files": unsupported_files,
            "exact_duplicates": exact_duplicates,
            "near_duplicates": near_duplicates,
            "small_images": small_images[:25],
        },
    }
    return report


def print_inventory_report(report: Dict[str, Any]) -> None:
    """Print readable formatted inventory tables to stdout."""
    print("\n" + "=" * 72)
    print("                    SWAYAM DATASET INVENTORY REPORT                     ")
    print("=" * 72)
    print(f"Target Directory:          {report['target_dir']}")
    print(f"Total Files Scanned:       {report['total_files_scanned']}")
    print(f"Valid Unique Images:       {report['valid_images_count']}")
    print(f"Corrupted / Unreadable:    {report['corrupt_images_count']}")
    print(f"Unsupported Format Files:  {report['unsupported_files_count']}")
    print(f"Exact Duplicate Files:     {report['exact_duplicates_count']}")
    print(f"Near Duplicates (pHash):   {report['near_duplicates_count']}")
    print(f"Small Images (<{report['min_dimension_threshold']}px):    {report['small_images_count']}")
    print("-" * 72)

    # Class Counts Table
    print("Class Distribution:")
    print(f"  {'Class':<18} | {'Image Count':>14}")
    print(f"  {'-'*18}-+-{'-'*14}")
    for cls in KNOWN_CLASSES:
        print(f"  {cls:<18} | {report['class_counts'].get(cls, 0):>14}")
    if report['class_counts'].get("unclassified", 0) > 0:
        print(f"  {'unclassified':<18} | {report['class_counts']['unclassified']:>14}")
    print("-" * 72)

    # Extension Counts Table
    print("File Extensions:")
    ext_str = ", ".join(f"{ext}: {count}" for ext, count in sorted(report["extension_counts"].items()))
    print(f"  {ext_str or 'None'}")
    print("-" * 72)

    # Dimension Stats Table
    stats = report.get("dimension_stats")
    if stats:
        print("Image Dimensions & Resolution:")
        print(f"  • Width (px)  : min={stats['min_width']}, max={stats['max_width']}, avg={stats['avg_width']}")
        print(f"  • Height (px) : min={stats['min_height']}, max={stats['max_height']}, avg={stats['avg_height']}")
        print(f"  • Aspect Ratio: min={stats['min_aspect_ratio']}, max={stats['max_aspect_ratio']}, avg={stats['avg_aspect_ratio']}")
    else:
        print("Image Dimensions: (No dimension data collected)")
    print("-" * 72)

    # Sources Breakdown Table (if manifest exists)
    src_info = report.get("sources_summary", {})
    if src_info.get("by_source"):
        print("Source & Licensing Provenance:")
        print(f"  Manifest: {src_info['manifest_file']} ({src_info['matched_entries']} matched images)")
        print(f"  {'Source':<24} | {'Count':>10}")
        print(f"  {'-'*24}-+-{'-'*10}")
        for s_name, count in sorted(src_info["by_source"].items()):
            print(f"  {s_name:<24} | {count:>10}")
        print(f"\n  {'License':<24} | {'Count':>10}")
        print(f"  {'-'*24}-+-{'-'*10}")
        for l_name, count in sorted(src_info["by_license"].items()):
            print(f"  {l_name:<24} | {count:>10}")
        print("-" * 72)
    elif src_info.get("manifest_file"):
        print(f"Source Provenance: Manifest found ({src_info['manifest_file']}) but zero images matched.")
        print("-" * 72)
    else:
        print("Source Provenance: No dataset_sources.csv manifest provided (optional).")
        print("-" * 72)

    print("=" * 72 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recursively inventory and audit dataset images for SWAYAM ML pipeline."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("ml/data/raw"),
        help="Directory to inventory (default: ml/data/raw)",
    )
    parser.add_argument(
        "--sources-csv",
        type=Path,
        default=Path("ml/dataset_sources.csv"),
        help="Path to dataset sources CSV (default: ml/dataset_sources.csv)",
    )
    parser.add_argument(
        "--min-dimension",
        type=int,
        default=DEFAULT_MIN_DIMENSION,
        help=f"Minimum dimension threshold in pixels for warning (default: {DEFAULT_MIN_DIMENSION})",
    )
    parser.add_argument(
        "--no-phash",
        action="store_true",
        help="Disable perceptual hash calculation for near-duplicates",
    )
    parser.add_argument(
        "--phash-threshold",
        type=int,
        default=4,
        help="Hamming distance threshold for pHash (default: 4)",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional path to output complete JSON report",
    )

    args = parser.parse_args()

    # If default sources-csv doesn't exist, check example or pass None
    sources_csv = args.sources_csv if args.sources_csv.exists() else None

    try:
        report = inventory_directory(
            data_dir=args.data_dir,
            sources_csv=sources_csv,
            min_dimension=args.min_dimension,
            check_phash=not args.no_phash,
            phash_threshold=args.phash_threshold,
        )
    except FileNotFoundError as err:
        logger.error(str(err))
        sys.exit(1)

    print_inventory_report(report)

    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        logger.info(f"Inventory report saved to: {args.report_json}")


if __name__ == "__main__":
    main()

"""Automated Dataset Source Manifest Generator for SWAYAM ML Pipeline.

Scans the raw dataset directory (ml/data/raw/) across the four incident classes:
- fire
- flood
- road_accident
- other

Generates a deterministic CSV manifest (ml/dataset_sources.csv) documenting:
filename,class,source,license,source_url

Guarantees:
- Uses relative POSIX paths (forward slashes) compatible across Windows and Linux.
- Preserves existing custom provenance records if the CSV already exists.
- Incurs zero side effects: does not copy, move, or modify any image files.
- Ignores non-image files (e.g. .gitkeep, metadata notes).
- Flags any image files located outside the four recognized class folders.
- Deterministic output sorted by class and relative filename.
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure project root is available in sys.path when executed directly as a script
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("generate_dataset_sources")

KNOWN_CLASSES = ["fire", "flood", "road_accident", "other"]
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

DEFAULT_SOURCE = "manually_curated_public_datasets"
DEFAULT_LICENSE = "verify_source"
DEFAULT_SOURCE_URL = ""


def load_existing_manifest(output_csv: Path) -> Dict[str, Dict[str, str]]:
    """Load existing manifest entries to preserve previously documented provenance."""
    existing_entries: Dict[str, Dict[str, str]] = {}
    if not output_csv.exists() or not output_csv.is_file():
        return existing_entries

    try:
        with open(output_csv, "r", encoding="utf-8") as f:
            lines = [line for line in f if not line.strip().startswith("#")]
            reader = csv.DictReader(lines)
            for row in reader:
                fname = row.get("filename", "").strip().replace("\\", "/")
                if fname:
                    existing_entries[fname] = {
                        "filename": fname,
                        "class": row.get("class", "").strip().lower(),
                        "source": row.get("source", DEFAULT_SOURCE).strip(),
                        "license": row.get("license", DEFAULT_LICENSE).strip(),
                        "source_url": row.get("source_url", DEFAULT_SOURCE_URL).strip(),
                    }
        logger.info(f"Loaded {len(existing_entries)} existing provenance records from {output_csv}")
    except Exception as exc:
        logger.warning(f"Could not read existing manifest {output_csv}: {exc}")

    return existing_entries


def collect_raw_image_records(raw_dir: Path) -> Tuple[List[Dict[str, str]], List[Path], List[Path]]:
    """Recursively scan raw_dir and collect image records for the 4 known classes.

    Returns:
        (valid_records, rejected_images, ignored_non_images)
    """
    raw_dir = raw_dir.resolve()
    if not raw_dir.exists():
        raise FileNotFoundError(f"Raw directory does not exist: {raw_dir}")

    valid_records: List[Dict[str, str]] = []
    rejected_images: List[Path] = []
    ignored_non_images: List[Path] = []

    for file_path in raw_dir.rglob("*"):
        if not file_path.is_file():
            continue

        rel_path = file_path.relative_to(raw_dir)
        ext = file_path.suffix.lower()

        # Ignore non-image files (.gitkeep, .txt, .json, etc.)
        if ext not in SUPPORTED_EXTENSIONS:
            ignored_non_images.append(file_path)
            continue

        # Determine class from parent directory parts
        detected_class = None
        for part in rel_path.parts:
            if part.lower() in KNOWN_CLASSES:
                detected_class = part.lower()
                break

        if not detected_class:
            logger.warning(f"Rejected image outside recognized class directories: {rel_path.as_posix()}")
            rejected_images.append(file_path)
            continue

        posix_rel_path = rel_path.as_posix()
        valid_records.append({
            "filename": posix_rel_path,
            "class": detected_class,
        })

    return valid_records, rejected_images, ignored_non_images


def generate_sources_csv(
    raw_dir: Path,
    output_csv: Path,
) -> Dict[str, Any]:
    """Scan raw_dir and generate/update output_csv with deterministic ordering."""
    valid_records, rejected_images, ignored_non_images = collect_raw_image_records(raw_dir)
    existing_manifest = load_existing_manifest(output_csv)

    # Deterministic sorting by class, then filename
    valid_records.sort(key=lambda r: (r["class"], r["filename"]))

    final_rows: List[Dict[str, str]] = []
    class_counts: Dict[str, int] = {cls: 0 for cls in KNOWN_CLASSES}
    reused_count = 0
    new_count = 0

    for rec in valid_records:
        rel_fn = rec["filename"]
        cls = rec["class"]
        class_counts[cls] += 1

        if rel_fn in existing_manifest:
            prev = existing_manifest[rel_fn]
            final_rows.append({
                "filename": rel_fn,
                "class": cls,
                "source": prev.get("source") or DEFAULT_SOURCE,
                "license": prev.get("license") or DEFAULT_LICENSE,
                "source_url": prev.get("source_url") or DEFAULT_SOURCE_URL,
            })
            reused_count += 1
        else:
            final_rows.append({
                "filename": rel_fn,
                "class": cls,
                "source": DEFAULT_SOURCE,
                "license": DEFAULT_LICENSE,
                "source_url": DEFAULT_SOURCE_URL,
            })
            new_count += 1

    # Write CSV output deterministically
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(output_csv, "w", encoding="utf-8", newline="") as f:
        fieldnames = ["filename", "class", "source", "license", "source_url"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(final_rows)

    summary = {
        "raw_dir": str(raw_dir),
        "output_csv": str(output_csv.resolve()),
        "total_images": len(final_rows),
        "class_counts": class_counts,
        "new_records": new_count,
        "preserved_records": reused_count,
        "rejected_images_count": len(rejected_images),
        "ignored_non_images_count": len(ignored_non_images),
        "rejected_images": [p.as_posix() for p in rejected_images],
    }
    return summary


def print_generation_summary(summary: Dict[str, Any]) -> None:
    """Print readable summary report to stdout."""
    print("\n" + "=" * 68)
    print("           SWAYAM DATASET SOURCE MANIFEST GENERATION            ")
    print("=" * 68)
    print(f"Raw Images Directory:  {summary['raw_dir']}")
    print(f"Output Manifest CSV:   {summary['output_csv']}")
    print(f"Total Images Documented: {summary['total_images']}")
    print(f"New Records Added:       {summary['new_records']}")
    print(f"Preserved Past Records:  {summary['preserved_records']}")
    print(f"Rejected Image Files:    {summary['rejected_images_count']}")
    print(f"Ignored Non-Image Files: {summary['ignored_non_images_count']}")
    print("-" * 68)
    print("Images Documented by Class:")
    print(f"  {'Class':<18} | {'Image Count':>14}")
    print(f"  {'-'*18}-+-{'-'*14}")
    for cls in KNOWN_CLASSES:
        print(f"  {cls:<18} | {summary['class_counts'].get(cls, 0):>14}")
    print("=" * 68 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate dataset_sources.csv manifest automatically from raw image directories."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("ml/data/raw"),
        help="Root directory of raw class images (default: ml/data/raw)",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=Path("ml/dataset_sources.csv"),
        help="Path for output sources CSV (default: ml/dataset_sources.csv)",
    )

    args = parser.parse_args()

    try:
        summary = generate_sources_csv(
            raw_dir=args.raw_dir,
            output_csv=args.output_csv,
        )
    except Exception as err:
        logger.error(f"Manifest generation failed: {err}")
        sys.exit(1)

    print_generation_summary(summary)


if __name__ == "__main__":
    main()

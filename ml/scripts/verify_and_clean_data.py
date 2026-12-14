"""Data Verification and Cleaning Script for SWAYAM Incident Images.

Inspects raw dataset directories to:
- Verify file integrity and image decodability.
- Detect zero-byte and corrupted image files.
- Compute SHA-256 cryptographic hashes to identify exact byte duplicates.
- Compute perceptual hashes (pHash) to identify near-duplicates (if imagehash is installed).
- Produce a clear diagnostic summary without silently deleting user files.
- Safely quarantine defective/duplicate files only when explicitly requested.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Attempt to import PIL for image verification
try:
    from PIL import Image, UnidentifiedImageError
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# Attempt to import imagehash for perceptual near-duplicate detection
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
logger = logging.getLogger("verify_and_clean_data")

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
KNOWN_CLASSES = {"fire", "road_accident", "flood", "other"}


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 cryptographic hash of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            sha256.update(chunk)
    return sha256.hexdigest()


def inspect_image_file(file_path: Path) -> Dict[str, Any]:
    """Inspect and verify a single image file.

    Returns a status dictionary with keys:
    - path: str
    - filename: str
    - size_bytes: int
    - is_valid: bool
    - error_reason: str | None
    - dimensions: (width, height) | None
    - format: str | None
    - sha256: str | None
    """
    res: Dict[str, Any] = {
        "path": str(file_path.resolve()),
        "filename": file_path.name,
        "extension": file_path.suffix.lower(),
        "size_bytes": 0,
        "is_valid": False,
        "error_reason": None,
        "dimensions": None,
        "format": None,
        "sha256": None,
    }

    if not file_path.exists():
        res["error_reason"] = "File not found"
        return res

    size = file_path.stat().st_size
    res["size_bytes"] = size

    if size == 0:
        res["error_reason"] = "Zero-byte file"
        return res

    if res["extension"] not in SUPPORTED_EXTENSIONS:
        res["error_reason"] = f"Unsupported extension: {res['extension']}"
        return res

    # Compute SHA-256
    try:
        res["sha256"] = compute_sha256(file_path)
    except Exception as exc:
        res["error_reason"] = f"Failed to compute hash: {str(exc)}"
        return res

    if not HAS_PIL:
        # Fallback check on magic bytes if PIL is not installed
        try:
            with open(file_path, "rb") as f:
                header = f.read(16)
            if header.startswith(b"\xff\xd8\xff"):
                res["format"] = "JPEG"
                res["is_valid"] = True
            elif header.startswith(b"\x89PNG\r\n\x1a\n"):
                res["format"] = "PNG"
                res["is_valid"] = True
            elif header.startswith(b"RIFF") and header[8:12] == b"WEBP":
                res["format"] = "WEBP"
                res["is_valid"] = True
            else:
                res["error_reason"] = "Invalid image magic bytes header"
        except Exception as exc:
            res["error_reason"] = f"Error reading file header: {str(exc)}"
        return res

    # Thorough verification with PIL
    try:
        with Image.open(file_path) as img:
            img.verify()
        
        # img.verify() closes or invalidates the handle in some PIL versions;
        # re-open to load pixel buffer and ensure no truncated data
        with Image.open(file_path) as img:
            img.load()
            res["dimensions"] = img.size  # (width, height)
            res["format"] = img.format
            res["is_valid"] = True

    except (UnidentifiedImageError, OSError, ValueError) as img_err:
        res["error_reason"] = f"Corrupted or invalid image: {str(img_err)}"
    except Exception as exc:
        res["error_reason"] = f"Unexpected verification error: {str(exc)}"

    return res


def scan_directory(
    data_dir: Path,
    phash_threshold: int = 4,
    check_phash: bool = True,
) -> Dict[str, Any]:
    """Scan and verify all image files under the target directory."""
    logger.info(f"Scanning directory: {data_dir.resolve()}")
    if not data_dir.exists():
        raise FileNotFoundError(f"Target directory does not exist: {data_dir}")

    all_files: List[Path] = [p for p in data_dir.rglob("*") if p.is_file() and p.name != ".gitkeep"]

    results: List[Dict[str, Any]] = []
    sha_map: Dict[str, str] = {}  # sha256 -> original_file_path
    exact_duplicates: List[Dict[str, Any]] = []
    corrupt_or_invalid: List[Dict[str, Any]] = []
    unsupported_files: List[Dict[str, Any]] = []
    valid_images: List[Dict[str, Any]] = []

    # Perceptual hash tracker
    phash_list: List[Tuple[Any, str]] = []  # (phash_obj, file_path)
    near_duplicates: List[Dict[str, Any]] = []

    class_counts: Dict[str, int] = defaultdict(int)

    for file_path in all_files:
        info = inspect_image_file(file_path)
        rel_path = str(file_path.relative_to(data_dir))
        info["relative_path"] = rel_path

        # Determine class if inside a class folder
        parts = file_path.relative_to(data_dir).parts
        detected_class = "unclassified"
        for part in parts:
            if part.lower() in KNOWN_CLASSES:
                detected_class = part.lower()
                break
        info["class"] = detected_class

        if not info["is_valid"]:
            if info["error_reason"] and "Unsupported extension" in info["error_reason"]:
                unsupported_files.append(info)
            else:
                corrupt_or_invalid.append(info)
            results.append(info)
            continue

        # Check exact duplicate via SHA-256
        sha = info["sha256"]
        if sha in sha_map:
            info["is_exact_duplicate"] = True
            info["duplicate_of"] = sha_map[sha]
            exact_duplicates.append(info)
            results.append(info)
            continue
        else:
            info["is_exact_duplicate"] = False
            sha_map[sha] = info["path"]

        # Check perceptual near-duplicate if enabled
        is_near_dup = False
        if check_phash and HAS_IMAGEHASH and HAS_PIL:
            try:
                with Image.open(file_path) as img:
                    curr_phash = imagehash.phash(img)
                
                for existing_phash, original_path in phash_list:
                    distance = curr_phash - existing_phash
                    if distance <= phash_threshold:
                        info["is_near_duplicate"] = True
                        info["near_duplicate_of"] = original_path
                        info["phash_distance"] = distance
                        near_duplicates.append(info)
                        is_near_dup = True
                        break
                
                if not is_near_dup:
                    phash_list.append((curr_phash, info["path"]))
            except Exception as phash_err:
                logger.debug(f"pHash calculation skipped for {file_path.name}: {phash_err}")

        if not is_near_dup:
            valid_images.append(info)
            class_counts[detected_class] += 1

        results.append(info)

    summary = {
        "data_dir": str(data_dir.resolve()),
        "total_files_scanned": len(all_files),
        "valid_unique_images": len(valid_images),
        "exact_duplicates": len(exact_duplicates),
        "near_duplicates": len(near_duplicates),
        "corrupt_or_invalid": len(corrupt_or_invalid),
        "unsupported_files": len(unsupported_files),
        "class_counts": dict(class_counts),
        "details": {
            "valid_images": [v["path"] for v in valid_images],
            "exact_duplicates": [
                {"file": d["path"], "duplicate_of": d.get("duplicate_of")}
                for d in exact_duplicates
            ],
            "near_duplicates": [
                {
                    "file": d["path"],
                    "near_duplicate_of": d.get("near_duplicate_of"),
                    "distance": d.get("phash_distance"),
                }
                for d in near_duplicates
            ],
            "corrupt_or_invalid": [
                {"file": c["path"], "reason": c.get("error_reason")}
                for c in corrupt_or_invalid
            ],
            "unsupported_files": [
                {"file": u["path"], "reason": u.get("error_reason")}
                for u in unsupported_files
            ],
        },
    }
    return summary


def quarantine_defective_files(summary: Dict[str, Any], quarantine_root: Path) -> int:
    """Safely move corrupt and duplicate files into a quarantine directory."""
    quarantine_root = quarantine_root.resolve()
    corrupt_dir = quarantine_root / "corrupt"
    duplicate_dir = quarantine_root / "duplicates"
    corrupt_dir.mkdir(parents=True, exist_ok=True)
    duplicate_dir.mkdir(parents=True, exist_ok=True)

    moved_count = 0

    # Move corrupt files
    for item in summary["details"]["corrupt_or_invalid"]:
        src = Path(item["file"])
        if src.exists() and src.is_file():
            dst = corrupt_dir / f"{src.stem}_{src.name}"
            shutil.move(str(src), str(dst))
            moved_count += 1
            logger.info(f"Quarantined corrupt file: {src.name} -> {dst}")

    # Move exact duplicates
    for item in summary["details"]["exact_duplicates"]:
        src = Path(item["file"])
        if src.exists() and src.is_file():
            dst = duplicate_dir / f"exact_{src.stem}_{src.name}"
            shutil.move(str(src), str(dst))
            moved_count += 1
            logger.info(f"Quarantined duplicate file: {src.name} -> {dst}")

    return moved_count


def print_summary_report(summary: Dict[str, Any]) -> None:
    """Print formatted diagnostic summary to stdout."""
    print("\n" + "=" * 65)
    print("        SWAYAM DATASET VERIFICATION & CLEANING REPORT        ")
    print("=" * 65)
    print(f"Target Directory:      {summary['data_dir']}")
    print(f"Total Files Scanned:   {summary['total_files_scanned']}")
    print(f"Valid Unique Images:   {summary['valid_unique_images']}")
    print(f"Exact Duplicates:      {summary['exact_duplicates']}")
    print(f"Near Duplicates (pHash): {summary['near_duplicates']}")
    print(f"Corrupt / Invalid:     {summary['corrupt_or_invalid']}")
    print(f"Unsupported Files:     {summary['unsupported_files']}")
    print("-" * 65)
    print("Detected Class Breakdown (Valid Unique Images):")
    if summary["class_counts"]:
        for cls, count in summary["class_counts"].items():
            print(f"  • {cls:<16}: {count} images")
    else:
        print("  (No valid images detected)")
    print("=" * 65)

    if summary["corrupt_or_invalid"] > 0:
        print("\n[!] Corrupted Files Detected:")
        for c in summary["details"]["corrupt_or_invalid"][:10]:
            print(f"  - {Path(c['file']).name}: {c['reason']}")
        if len(summary["details"]["corrupt_or_invalid"]) > 10:
            print(f"  ... and {len(summary['details']['corrupt_or_invalid']) - 10} more.")

    if summary["exact_duplicates"] > 0:
        print("\n[!] Exact Duplicates Detected:")
        for d in summary["details"]["exact_duplicates"][:10]:
            print(f"  - {Path(d['file']).name} (Duplicate of: {Path(d['duplicate_of']).name})")
        if len(summary["details"]["exact_duplicates"]) > 10:
            print(f"  ... and {len(summary['details']['exact_duplicates']) - 10} more.")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify and clean dataset images for SWAYAM ML pipeline."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("ml/data/raw"),
        help="Root directory of images to inspect (default: ml/data/raw)",
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=None,
        help="Optional path to output JSON verification report",
    )
    parser.add_argument(
        "--quarantine-dir",
        type=Path,
        default=None,
        help="Optional destination directory to safely isolate corrupt/duplicate files",
    )
    parser.add_argument(
        "--phash-threshold",
        type=int,
        default=4,
        help="Hamming distance threshold for pHash near-duplicate detection (default: 4)",
    )
    parser.add_argument(
        "--no-phash",
        action="store_true",
        help="Disable perceptual hash computation",
    )

    args = parser.parse_args()

    try:
        summary = scan_directory(
            data_dir=args.data_dir,
            phash_threshold=args.phash_threshold,
            check_phash=not args.no_phash,
        )
    except FileNotFoundError as err:
        logger.error(str(err))
        sys.exit(1)

    print_summary_report(summary)

    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        logger.info(f"JSON report saved to: {args.report_json}")

    if args.quarantine_dir:
        moved = quarantine_defective_files(summary, args.quarantine_dir)
        logger.info(f"Quarantined {moved} defective/duplicate files into: {args.quarantine_dir}")


if __name__ == "__main__":
    main()

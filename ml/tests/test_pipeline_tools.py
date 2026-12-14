"""Integration and Unit Tests for SWAYAM ML Pipeline Scripts.

Tests:
1. verify_and_clean_data.py (valid images, corrupt files, zero-byte files, duplicates, quarantine)
2. split_dataset.py (stratified 70/15/15 split, class preservation, overwrite protection)
3. validate_dataset.py (dataset auditing, dimension reporting, duplicate detection)

Uses a temporary directory that is automatically deleted after test completion.
Does not contaminate the production or ML dataset directories.
"""

from __future__ import annotations

import io
import shutil
import struct
import tempfile
from pathlib import Path

# Try to use PIL if available; otherwise generate minimal valid binary PNG/JPEG buffers
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from ml.scripts.verify_and_clean_data import inspect_image_file, scan_directory, quarantine_defective_files
from ml.scripts.split_dataset import perform_split
from ml.scripts.validate_dataset import validate_dataset


def create_minimal_png(width: int = 10, height: int = 10, color: tuple = (255, 0, 0)) -> bytes:
    """Generate a minimal valid PNG in memory."""
    if HAS_PIL:
        img = Image.new("RGB", (width, height), color=color)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    else:
        # Fallback raw 1x1 PNG bytes
        return (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
            b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
        )


def test_pipeline_tools() -> None:
    print("[TEST] Initializing temporary synthetic environment...")
    with tempfile.TemporaryDirectory() as temp_dir_str:
        temp_dir = Path(temp_dir_str)
        raw_dir = temp_dir / "raw"
        dataset_dir = temp_dir / "dataset"
        quarantine_dir = temp_dir / "quarantine"

        # Create class folders under raw
        classes = ["fire", "road_accident", "flood", "other"]
        for cls in classes:
            (raw_dir / cls).mkdir(parents=True, exist_ok=True)

        # 1. Populate valid synthetic images
        png_sample_1 = create_minimal_png(250, 250, (255, 0, 0))
        png_sample_2 = create_minimal_png(300, 300, (0, 255, 0))
        png_sample_3 = create_minimal_png(100, 100, (0, 0, 255))  # low-res test

        for cls_idx, cls in enumerate(classes):
            for i in range(10):
                # Generate unique content by varying size or pixels
                content = create_minimal_png(240 + i, 240 + cls_idx, (50 * cls_idx, 20 * i, 100))
                (raw_dir / cls / f"{cls}_{i:02d}.png").write_bytes(content)

        # 2. Add an exact duplicate in 'fire'
        (raw_dir / "fire" / "fire_exact_dup.png").write_bytes(
            (raw_dir / "fire" / "fire_00.png").read_bytes()
        )

        # 3. Add a corrupt image (garbage bytes with .jpg extension)
        (raw_dir / "flood" / "corrupted_flood.jpg").write_bytes(b"NOT_AN_IMAGE_RANDOM_CORRUPT_BYTES_XYZ")

        # 4. Add a zero-byte image
        (raw_dir / "other" / "zero_byte.png").write_bytes(b"")

        # 5. Add an unsupported file format
        (raw_dir / "road_accident" / "accident_notes.txt").write_text("Crash witness notes")

        print("  -> Created synthetic test files across 4 classes.")

        # =========================================================================
        # Test 1: verify_and_clean_data.py
        # =========================================================================
        print("[TEST] Running verify_and_clean_data...")
        summary = scan_directory(raw_dir, check_phash=False)

        assert summary["total_files_scanned"] == 44, f"Expected 44 files, got {summary['total_files_scanned']}"
        assert summary["valid_unique_images"] == 40, f"Expected 40 valid unique images, got {summary['valid_unique_images']}"
        assert summary["exact_duplicates"] == 1, f"Expected 1 exact duplicate, got {summary['exact_duplicates']}"
        assert summary["corrupt_or_invalid"] == 2, f"Expected 2 corrupt/zero-byte files, got {summary['corrupt_or_invalid']}"
        assert summary["unsupported_files"] == 1, f"Expected 1 unsupported file, got {summary['unsupported_files']}"
        print("  [PASS] verify_and_clean_data correctly detected valid, duplicate, corrupt, and unsupported files.")

        # Test quarantine
        moved = quarantine_defective_files(summary, quarantine_dir)
        assert moved == 3, f"Expected 3 files moved to quarantine, got {moved}"
        assert (quarantine_dir / "corrupt").exists()
        assert (quarantine_dir / "duplicates").exists()
        print(f"  [PASS] Successfully quarantined {moved} defective/duplicate files.")

        # =========================================================================
        # Test 2: split_dataset.py
        # =========================================================================
        print("[TEST] Running split_dataset (70/15/15)...")
        split_summary = perform_split(
            raw_dir=raw_dir,
            output_dir=dataset_dir,
            train_ratio=0.70,
            val_ratio=0.15,
            seed=42,
            mode="copy",
            force=False,
        )

        assert split_summary["total_images"] == 40, f"Expected 40 split images, got {split_summary['total_images']}"
        for cls in classes:
            c = split_summary["split_counts"][cls]
            # 10 images per class: 7 train, 1-2 val, 1-2 test
            assert c["train"] == 7, f"Expected 7 train images for {cls}, got {c['train']}"
            assert c["val"] in (1, 2), f"Expected 1 or 2 val images for {cls}, got {c['val']}"
            assert c["test"] in (1, 2), f"Expected 1 or 2 test images for {cls}, got {c['test']}"
            assert c["train"] + c["val"] + c["test"] == 10

        print("  [PASS] Stratified split correctly distributed images into train/val/test.")

        # Test overwrite protection without --force
        try:
            perform_split(raw_dir=raw_dir, output_dir=dataset_dir, force=False)
            raise AssertionError("Should have raised FileExistsError without --force flag!")
        except FileExistsError:
            print("  [PASS] Overwrite protection correctly blocked silent overwriting without --force.")

        # =========================================================================
        # Test 3: validate_dataset.py
        # =========================================================================
        print("[TEST] Running validate_dataset...")
        val_report = validate_dataset(dataset_dir)

        assert val_report["total_valid_images"] == 40
        assert val_report["corrupt_files_count"] == 0
        assert val_report["unsupported_files_count"] == 0
        assert len(val_report["duplicates_across_splits"]) == 0, "No duplicates should exist across splits!"
        print("  [PASS] validate_dataset successfully audited the dataset with zero corruption and zero cross-split leakage.")

    print("\n[SUCCESS] ALL PIPELINE SCRIPT TESTS PASSED SUCCESSFULLY!\n")


if __name__ == "__main__":
    test_pipeline_tools()

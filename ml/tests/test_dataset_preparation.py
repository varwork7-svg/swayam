"""Integration Tests for SWAYAM Dataset Preparation and Inventory Pipeline.

Tests:
1. inventory_dataset.py:
   - File extensions, image decodability, corruption detection, zero-byte detection
   - Exact duplicate detection (SHA-256)
   - Dimension statistics and low-res detection (<224px)
   - Source and license parsing via dataset_sources.csv
2. prepare_dataset.py:
   - Stratified 70/15/15 train/val/test splitting
   - Deduplication before splitting (no duplicates in splits)
   - Overwrite protection
   - Human-readable quality report generation (Class | Total | Train | Validation | Test | Invalid | Duplicate)

Operates in an isolated temporary directory and cleans up completely after execution.
"""

from __future__ import annotations

import io
import tempfile
from pathlib import Path

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from ml.scripts.inventory_dataset import inventory_directory
from ml.scripts.prepare_dataset import prepare_dataset, print_quality_report


def create_test_image(width: int, height: int, color: tuple = (200, 50, 50)) -> bytes:
    """Generate in-memory valid PNG image bytes."""
    if HAS_PIL:
        img = Image.new("RGB", (width, height), color=color)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    else:
        # Minimal 1x1 PNG fallback
        return (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
            b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
        )


def test_dataset_preparation_pipeline() -> None:
    print("\n[TEST] Setting up synthetic dataset environment...")
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        raw_dir = tmp_dir / "raw"
        dataset_dir = tmp_dir / "dataset"
        sources_csv = tmp_dir / "dataset_sources.csv"

        classes = ["fire", "road_accident", "flood", "other"]
        for cls in classes:
            (raw_dir / cls).mkdir(parents=True, exist_ok=True)

        # 1. Create valid images (10 per class)
        for cls_idx, cls in enumerate(classes):
            for i in range(10):
                w = 240 + i * 10
                h = 240 + cls_idx * 10
                content = create_test_image(w, h, color=(40 * cls_idx, 20 * i, 120))
                (raw_dir / cls / f"{cls}_{i:02d}.png").write_bytes(content)

        # 2. Add an exact duplicate in 'fire'
        (raw_dir / "fire" / "fire_duplicate.png").write_bytes(
            (raw_dir / "fire" / "fire_00.png").read_bytes()
        )

        # 3. Add a corrupted file in 'fire'
        (raw_dir / "fire" / "corrupted_fire.jpg").write_bytes(b"NOT_A_VALID_JPEG_HEADER_RANDOM_DATA")

        # 4. Add a zero-byte file in 'flood'
        (raw_dir / "flood" / "empty_flood.png").write_bytes(b"")

        # 5. Add an unsupported text file in 'road_accident'
        (raw_dir / "road_accident" / "crash_report.txt").write_text("Crash witness details")

        # 6. Add a low-res image in 'other' (<224px)
        low_res_bytes = create_test_image(150, 150, color=(100, 100, 100))
        (raw_dir / "other" / "other_low_res.png").write_bytes(low_res_bytes)

        # 7. Create sources CSV manifest
        sources_csv.write_text(
            "filename,class,source,license,source_url\n"
            "fire_00.png,fire,Unsplash,Unsplash-License,https://example.com/fire00\n"
            "fire_01.png,fire,Wikimedia,CC-BY-4.0,https://example.com/fire01\n"
            "road_accident_00.png,road_accident,Pexels,CC0,https://example.com/accident00\n"
            "flood_00.png,flood,Wikimedia,Public-Domain,https://example.com/flood00\n"
            "other_00.png,other,LocalServices,Gov-Open,https://example.com/other00\n",
            encoding="utf-8",
        )

        print("  -> Created synthetic test assets across 4 classes.")

        # =========================================================================
        # Test 1: inventory_dataset.py
        # =========================================================================
        print("\n[TEST] Running inventory_directory...")
        inv_report = inventory_directory(
            data_dir=raw_dir,
            sources_csv=sources_csv,
            min_dimension=224,
            check_phash=False,
        )

        # Total files = 40 (valid) + 1 (low_res valid) + 1 (duplicate) + 1 (corrupt) + 1 (zero-byte) + 1 (txt) = 45 files
        assert inv_report["total_files_scanned"] == 45, f"Expected 45 files, got {inv_report['total_files_scanned']}"
        assert inv_report["exact_duplicates_count"] == 1, f"Expected 1 exact duplicate, got {inv_report['exact_duplicates_count']}"
        assert inv_report["corrupt_images_count"] == 2, f"Expected 2 corrupt/zero-byte files, got {inv_report['corrupt_images_count']}"
        assert inv_report["unsupported_files_count"] == 1, f"Expected 1 unsupported file, got {inv_report['unsupported_files_count']}"
        assert inv_report["small_images_count"] == 1, f"Expected 1 small image, got {inv_report['small_images_count']}"
        assert inv_report["valid_images_count"] == 41, f"Expected 41 unique valid images, got {inv_report['valid_images_count']}"

        # Source manifest verification
        src_summary = inv_report["sources_summary"]
        assert src_summary["matched_entries"] == 5, f"Expected 5 matched manifest entries, got {src_summary['matched_entries']}"
        assert "Unsplash" in src_summary["by_source"]
        assert "Wikimedia" in src_summary["by_source"]
        print("  [PASS] inventory_dataset verified: correct file counts, corruption flags, duplicates, dimensions, and sources.")

        # =========================================================================
        # Test 2: prepare_dataset.py
        # =========================================================================
        print("\n[TEST] Running prepare_dataset (70/15/15)...")
        prep_report = prepare_dataset(
            raw_dir=raw_dir,
            output_dir=dataset_dir,
            train_ratio=0.70,
            val_ratio=0.15,
            seed=42,
            force=False,
        )

        # Print quality report to verify table formatting
        print_quality_report(prep_report)

        table = prep_report["class_table"]
        totals = prep_report["totals"]

        # Assertions on quality report table
        assert totals["total_raw"] == 45, f"Expected 45 total raw files, got {totals['total_raw']}"
        assert totals["duplicate"] == 1, f"Expected 1 duplicate, got {totals['duplicate']}"
        assert totals["invalid"] == 3, f"Expected 3 invalid (corrupt+zero+txt), got {totals['invalid']}"
        assert totals["train"] + totals["validation"] + totals["test"] == 41, "Sum of splits must equal valid unique images (41)"

        # Check fire class specifically: 12 total, 10 valid, 1 corrupt, 1 duplicate
        assert table["fire"]["total"] == 12
        assert table["fire"]["invalid"] == 1
        assert table["fire"]["duplicate"] == 1
        assert table["fire"]["train"] == 7
        assert table["fire"]["validation"] in (1, 2)
        assert table["fire"]["test"] in (1, 2)

        # Check road_accident: 11 total, 10 valid, 1 invalid (txt), 0 duplicate
        assert table["road_accident"]["total"] == 11
        assert table["road_accident"]["invalid"] == 1
        assert table["road_accident"]["duplicate"] == 0

        # Check flood: 11 total, 10 valid, 1 invalid (zero-byte), 0 duplicate
        assert table["flood"]["total"] == 11
        assert table["flood"]["invalid"] == 1
        assert table["flood"]["duplicate"] == 0

        # Check other: 11 total (10 standard + 1 low-res), all valid
        assert table["other"]["total"] == 11
        assert table["other"]["invalid"] == 0
        assert table["other"]["duplicate"] == 0

        # Verify duplicate did not end up in any split
        duplicate_name = "fire_duplicate.png"
        for split in ["train", "val", "test"]:
            assert not (dataset_dir / split / "fire" / duplicate_name).exists(), f"{duplicate_name} must NOT exist in {split}!"

        # Overwrite protection test
        try:
            prepare_dataset(raw_dir=raw_dir, output_dir=dataset_dir, force=False)
            raise AssertionError("prepare_dataset should have raised FileExistsError without --force!")
        except FileExistsError:
            print("  [PASS] Overwrite protection prevented accidental clobbering.")

        # Overwrite with --force test
        prepare_report_forced = prepare_dataset(raw_dir=raw_dir, output_dir=dataset_dir, force=True)
        assert prepare_report_forced["totals"]["train"] == totals["train"]
        print("  [PASS] Overwrite with --force completed cleanly.")

    print("\n[SUCCESS] ALL DATASET PREPARATION PIPELINE TESTS PASSED SUCCESSFULLY!\n")


if __name__ == "__main__":
    test_dataset_preparation_pipeline()

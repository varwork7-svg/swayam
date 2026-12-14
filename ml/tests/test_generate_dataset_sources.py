"""Unit and Integration Tests for generate_dataset_sources.py.

Tests:
1. Correct class inference from folder structure.
2. Deterministic CSV generation (repeated runs yield identical output).
3. Nested image paths correctly scanned and recorded.
4. Non-image files (.txt, .json, .gitkeep) ignored.
5. Unsupported class directories rejected/flagged.
6. Empty directory handling.
7. CSV header correctness (filename,class,source,license,source_url).
8. Windows-compatible POSIX paths (forward slashes in filename).
9. Correct total row count matching valid image records.
10. Preservation of existing custom provenance records.
"""

from __future__ import annotations

import csv
import io
import tempfile
from pathlib import Path

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from ml.scripts.generate_dataset_sources import (
    DEFAULT_LICENSE,
    DEFAULT_SOURCE,
    DEFAULT_SOURCE_URL,
    collect_raw_image_records,
    generate_sources_csv,
    load_existing_manifest,
)


def create_dummy_image(path: Path) -> None:
    """Create a minimal dummy image at path."""
    if HAS_PIL:
        img = Image.new("RGB", (20, 20), color=(100, 100, 100))
        img.save(path, format="JPEG" if path.suffix.lower() in (".jpg", ".jpeg") else "PNG")
    else:
        # Fallback minimal JPEG header
        path.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xdb\x00C\x00\xff\xd9")


def test_generate_dataset_sources() -> None:
    print("\n[TEST] Running generate_dataset_sources test suite...")
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        raw_dir = tmp_dir / "raw"
        out_csv = tmp_dir / "dataset_sources.csv"

        # 1. Setup folders: 4 valid classes + 1 unsupported class + 1 empty class
        classes = ["fire", "flood", "road_accident", "other"]
        for cls in classes:
            (raw_dir / cls).mkdir(parents=True, exist_ok=True)
        (raw_dir / "unsupported_cats").mkdir(parents=True, exist_ok=True)
        (raw_dir / "empty_class").mkdir(parents=True, exist_ok=True)

        # 2. Add valid images
        create_dummy_image(raw_dir / "fire" / "fire_01.jpg")
        create_dummy_image(raw_dir / "fire" / "fire_02.png")
        create_dummy_image(raw_dir / "flood" / "flood_01.jpeg")
        create_dummy_image(raw_dir / "road_accident" / "crash_01.jpg")
        create_dummy_image(raw_dir / "other" / "sinkhole_01.webp")

        # 3. Add nested image paths
        nested_dir = raw_dir / "fire" / "subfolder" / "batch1"
        nested_dir.mkdir(parents=True, exist_ok=True)
        create_dummy_image(nested_dir / "fire_nested.jpg")

        # 4. Add non-image files (must be ignored)
        (raw_dir / "fire" / ".gitkeep").write_text("")
        (raw_dir / "fire" / "notes.txt").write_text("Witness note")
        (raw_dir / "flood" / "_annotations.coco.json").write_text('{"info": "test"}')

        # 5. Add image in unsupported class directory (must be rejected)
        create_dummy_image(raw_dir / "unsupported_cats" / "cat.jpg")

        print("  -> Synthetic directory structure created.")

        # Test A: collect_raw_image_records
        valid_recs, rejected, ignored = collect_raw_image_records(raw_dir)

        # Valid images: fire_01, fire_02, fire_nested (3 fire) + flood_01 (1) + crash_01 (1) + sinkhole_01 (1) = 6
        assert len(valid_recs) == 6, f"Expected 6 valid records, got {len(valid_recs)}"
        assert len(rejected) == 1, f"Expected 1 rejected image, got {len(rejected)}"
        assert rejected[0].name == "cat.jpg"
        assert len(ignored) >= 3, f"Expected at least 3 ignored non-image files, got {len(ignored)}"

        # Test B: generate_sources_csv
        summary1 = generate_sources_csv(raw_dir, out_csv)
        assert summary1["total_images"] == 6
        assert summary1["class_counts"]["fire"] == 3
        assert summary1["class_counts"]["flood"] == 1
        assert summary1["class_counts"]["road_accident"] == 1
        assert summary1["class_counts"]["other"] == 1
        assert summary1["rejected_images_count"] == 1
        assert out_csv.exists()

        # Test C: Header correctness and POSIX paths
        with open(out_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == ["filename", "class", "source", "license", "source_url"], "Header mismatch!"
            rows = list(reader)

        assert len(rows) == 6, f"Expected 6 CSV rows, got {len(rows)}"

        for r in rows:
            assert "\\" not in r["filename"], f"Windows backslash detected in path: {r['filename']}"
            assert "/" in r["filename"], f"Expected relative directory prefix in path: {r['filename']}"
            assert r["source"] == DEFAULT_SOURCE
            assert r["license"] == DEFAULT_LICENSE
            assert r["source_url"] == DEFAULT_SOURCE_URL

        # Test nested path formatting
        nested_entries = [r for r in rows if "fire_nested.jpg" in r["filename"]]
        assert len(nested_entries) == 1
        assert nested_entries[0]["filename"] == "fire/subfolder/batch1/fire_nested.jpg"
        assert nested_entries[0]["class"] == "fire"

        # Test D: Deterministic generation
        content1 = out_csv.read_text(encoding="utf-8")
        summary2 = generate_sources_csv(raw_dir, out_csv)
        content2 = out_csv.read_text(encoding="utf-8")
        assert content1 == content2, "Repeated CSV generation must be strictly deterministic!"

        # Test E: Custom provenance preservation
        # Modify one row to have custom provenance
        rows[0]["source"] = "TestCustomArchive"
        rows[0]["license"] = "CC-BY-4.0"
        rows[0]["source_url"] = "https://custom.org/image"
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        # Re-run generator
        summary3 = generate_sources_csv(raw_dir, out_csv)
        assert summary3["preserved_records"] >= 1
        with open(out_csv, "r", encoding="utf-8") as f:
            re_read_rows = list(csv.DictReader(f))
        custom_row = next(r for r in re_read_rows if r["filename"] == rows[0]["filename"])
        assert custom_row["source"] == "TestCustomArchive", "Custom source was not preserved!"
        assert custom_row["license"] == "CC-BY-4.0", "Custom license was not preserved!"
        assert custom_row["source_url"] == "https://custom.org/image"

        print("  [PASS] Class inference, POSIX paths, headers, determinism, and provenance preservation verified.")

    print("\n[SUCCESS] ALL generate_dataset_sources TESTS PASSED SUCCESSFULLY!\n")


if __name__ == "__main__":
    test_generate_dataset_sources()

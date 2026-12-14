from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from app.ai.base import BaseImageClassifier
from app.ai.classifier import (
    PrototypeImageClassifier,
    get_classifier,
    set_classifier,
)
from app.ai.schemas import AIStatus, ClassifierCategory

# Valid minimal test image bytes
TINY_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00"
    b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t"
    b"\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a"
    b"\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342"
    b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4"
    b"\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00"
    b"\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b"
    b"\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"
)

TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00"
    b"\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)

TINY_WEBP = (
    b"RIFF\x1a\x00\x00\x00WEBPVP8 \x0e\x00\x00\x00"
    b"\x30\x01\x00\x9d\x01\x2a\x01\x00\x01\x00\x02\x00\x34\x25"
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for standalone test image files."""
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


def test_classifier_reports_unavailable_when_no_trained_model(temp_dir: Path):
    """Test that when no trained model weights exist, classifier explicitly returns UNAVAILABLE.

    Does not fabricate predictions or pretend genuine AI classification occurred.
    """
    img_path = temp_dir / "valid.jpg"
    img_path.write_bytes(TINY_JPEG)

    classifier = PrototypeImageClassifier(model_path=None, allow_prototype_mock=False)
    assert not classifier.is_model_available()

    result = classifier.classify_image(img_path)

    assert result.status == AIStatus.UNAVAILABLE
    assert result.predicted_category is None
    assert result.confidence is None
    assert result.details is not None
    assert "No trained model weights configured" in result.details


def test_classifier_prototype_mock_mode_with_valid_images(temp_dir: Path):
    """Test prototype mock mode produces valid category, confidence within bounds for JPEG/PNG/WEBP."""
    classifier = PrototypeImageClassifier(allow_prototype_mock=True)
    allowed_categories = {
        ClassifierCategory.FIRE.value,
        ClassifierCategory.ROAD_ACCIDENT.value,
        ClassifierCategory.FLOOD.value,
        ClassifierCategory.OTHER.value,
    }

    # 1. JPEG
    jpeg_path = temp_dir / "fire.jpg"
    jpeg_path.write_bytes(TINY_JPEG)
    res_jpeg = classifier.classify_image(jpeg_path)
    assert res_jpeg.status == AIStatus.SUCCESS
    assert res_jpeg.predicted_category in allowed_categories
    assert isinstance(res_jpeg.confidence, float)
    assert 0.0 <= res_jpeg.confidence <= 1.0

    # 2. PNG
    png_path = temp_dir / "accident.png"
    png_path.write_bytes(TINY_PNG)
    res_png = classifier.classify_image(png_path)
    assert res_png.status == AIStatus.SUCCESS
    assert res_png.predicted_category in allowed_categories
    assert 0.0 <= res_png.confidence <= 1.0

    # 3. WEBP
    webp_path = temp_dir / "flood.webp"
    webp_path.write_bytes(TINY_WEBP)
    res_webp = classifier.classify_image(webp_path)
    assert res_webp.status == AIStatus.SUCCESS
    assert res_webp.predicted_category in allowed_categories
    assert 0.0 <= res_webp.confidence <= 1.0


def test_classifier_missing_image_path_handled_safely():
    """Test that a missing/nonexistent image file path returns FAILED without crashing."""
    classifier = PrototypeImageClassifier()
    nonexistent_path = Path("this_file_definitely_does_not_exist_98765.jpg")

    result = classifier.classify_image(nonexistent_path)

    assert result.status == AIStatus.FAILED
    assert result.predicted_category is None
    assert result.confidence is None
    assert result.error is not None
    assert "does not exist" in result.error


def test_classifier_empty_file_handled_safely(temp_dir: Path):
    """Test that a zero-byte file returns FAILED safely."""
    empty_path = temp_dir / "empty.jpg"
    empty_path.write_bytes(b"")

    classifier = PrototypeImageClassifier()
    result = classifier.classify_image(empty_path)

    assert result.status == AIStatus.FAILED
    assert result.error is not None
    assert "empty" in result.error.lower()


def test_classifier_non_image_content_handled_safely(temp_dir: Path):
    """Test that a non-image file (e.g. text/script) returns FAILED safely."""
    fake_path = temp_dir / "fake.jpg"
    fake_path.write_bytes(b"This is a text file renamed with a .jpg extension.")

    classifier = PrototypeImageClassifier()
    result = classifier.classify_image(fake_path)

    assert result.status == AIStatus.FAILED
    assert result.error is not None
    assert "invalid or corrupted" in result.error.lower()


def test_classifier_corrupted_image_bytes_handled_safely(temp_dir: Path):
    """Test that corrupted/truncated image bytes return FAILED safely."""
    corrupted_path = temp_dir / "corrupted.jpg"
    corrupted_path.write_bytes(TINY_JPEG[:20])  # Truncated before EOI marker

    classifier = PrototypeImageClassifier()
    result = classifier.classify_image(corrupted_path)

    assert result.status == AIStatus.FAILED
    assert result.error is not None
    assert "invalid or corrupted" in result.error.lower()


def test_classifier_singleton_loader():
    """Test that get_classifier provides a cached singleton instance and supports overrides."""
    set_classifier(None)  # Reset to ensure clean state
    inst1 = get_classifier()
    inst2 = get_classifier()
    assert inst1 is inst2
    assert isinstance(inst1, BaseImageClassifier)

    # Test override
    mock_classifier = PrototypeImageClassifier(allow_prototype_mock=True)
    set_classifier(mock_classifier)
    assert get_classifier() is mock_classifier

    # Restore default
    set_classifier(None)

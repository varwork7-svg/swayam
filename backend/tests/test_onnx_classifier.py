"""Backend tests for ONNX Runtime AI Classifier Integration.

Verifies:
1. ONNX classifier loads valid model and initializes session once.
2. Inference on valid image produces one of the 4 canonical categories.
3. Confidence is bounded in [0.0, 1.0] and probabilities sum to 1.0.
4. Missing or invalid model paths fail safely (returns UNAVAILABLE without crashing).
5. Defective images (empty, corrupt, missing) return FAILED with descriptive error.
6. Session is reused across multiple inference requests.
7. Model path resolution is robust across CWD variations.
8. Real ONNX model inference through FastAPI media upload endpoint (E2E).
9. Incident type is strictly preserved and never overwritten by AI predictions.
10. Upload succeeds even when AI is disabled or fails.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

from app.ai import (
    AIStatus,
    ClassifierCategory,
    ONNXImageClassifier,
    get_classifier,
    resolve_model_path,
    set_classifier,
)
from app.core.config import settings
from app.main import app
from app.models.enums import IncidentType

# Locate test assets
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = REPO_ROOT / "ml" / "models" / "swayam_mobilenetv3_small.onnx"
FIRE_SAMPLE_IMAGE = REPO_ROOT / "ml" / "data" / "dataset" / "test" / "fire" / "C_forest_001318_jpg.rf.sxHwjlsmueTgp4RvJNEf.jpg"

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


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


from tests.test_media_upload import (
    create_test_user,
    create_test_incident as base_create_test_incident,
)


def create_test_incident(client: TestClient, headers: dict, incident_type: str = "FIRE") -> dict:
    payload = {
        "title": f"Incident of type {incident_type}",
        "description": "Emergency situation report for testing",
        "incident_type": incident_type,
        "severity": "HIGH",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "address": "Bangalore, India",
    }
    res = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert res.status_code == 201
    return res.json()


# ==============================================================================
# Unit Tests for ONNXImageClassifier
# ==============================================================================

def test_onnx_classifier_loads_valid_model():
    """1. Test ONNX classifier loads valid model and initializes session once."""
    assert MODEL_PATH.is_file(), f"Verified model missing at {MODEL_PATH}"
    classifier = ONNXImageClassifier(model_path=MODEL_PATH)

    assert classifier.is_model_available() is True
    assert classifier._session is not None
    assert classifier._input_name == "input"
    assert classifier._output_name == "output"


def test_onnx_classifier_inference_valid_image(temp_dir: Path):
    """2-4. Test valid image produces canonical category, confidence in [0,1], probabilities sum to 1."""
    classifier = ONNXImageClassifier(model_path=MODEL_PATH)

    test_img = FIRE_SAMPLE_IMAGE if FIRE_SAMPLE_IMAGE.is_file() else temp_dir / "test.jpg"
    if not FIRE_SAMPLE_IMAGE.is_file():
        test_img.write_bytes(TINY_JPEG)

    result = classifier.classify_image(test_img)

    assert result.status == AIStatus.SUCCESS
    allowed_categories = {c.value for c in ClassifierCategory}
    assert result.predicted_category in allowed_categories
    assert isinstance(result.confidence, float)
    assert 0.0 <= result.confidence <= 1.0

    # Probabilities verification
    assert result.details is not None
    details_data = json.loads(result.details)
    assert "probabilities" in details_data
    probs = details_data["probabilities"]
    assert len(probs) == 4
    for cat in allowed_categories:
        assert cat in probs
        assert 0.0 <= probs[cat] <= 1.0

    prob_sum = sum(probs.values())
    assert prob_sum == pytest.approx(1.0, abs=1e-3)


def test_onnx_classifier_missing_model_fails_safely(temp_dir: Path):
    """5. Test missing model path does not crash and returns UNAVAILABLE."""
    nonexistent = temp_dir / "nonexistent_model.onnx"
    classifier = ONNXImageClassifier(model_path=nonexistent)

    assert classifier.is_model_available() is False

    img_path = temp_dir / "img.jpg"
    img_path.write_bytes(TINY_JPEG)
    result = classifier.classify_image(img_path)

    assert result.status == AIStatus.UNAVAILABLE
    assert result.predicted_category is None
    assert result.confidence is None
    assert result.details is not None


def test_onnx_classifier_empty_image_returns_failed(temp_dir: Path):
    """6a. Test zero-byte image returns FAILED without crashing."""
    classifier = ONNXImageClassifier(model_path=MODEL_PATH)
    empty_img = temp_dir / "empty.jpg"
    empty_img.write_bytes(b"")

    result = classifier.classify_image(empty_img)
    assert result.status == AIStatus.FAILED
    assert result.error is not None
    assert "empty" in result.error.lower()


def test_onnx_classifier_corrupt_image_returns_failed(temp_dir: Path):
    """6b. Test corrupted image returns FAILED safely."""
    classifier = ONNXImageClassifier(model_path=MODEL_PATH)
    corrupt_img = temp_dir / "corrupt.jpg"
    corrupt_img.write_bytes(b"Not an image file at all")

    result = classifier.classify_image(corrupt_img)
    assert result.status == AIStatus.FAILED
    assert result.error is not None
    assert "invalid or corrupted" in result.error.lower()


def test_onnx_classifier_missing_image_returns_failed():
    """6c. Test missing image path returns FAILED safely."""
    classifier = ONNXImageClassifier(model_path=MODEL_PATH)
    result = classifier.classify_image(Path("missing_file_xyz_123.jpg"))

    assert result.status == AIStatus.FAILED
    assert result.error is not None
    assert "does not exist" in result.error.lower()


def test_onnx_classifier_session_is_reused(temp_dir: Path):
    """9. Test ONNX session is reused and not recreated per inference."""
    classifier = ONNXImageClassifier(model_path=MODEL_PATH)
    initial_session = classifier._session

    img_path = temp_dir / "img.jpg"
    img_path.write_bytes(TINY_JPEG)

    _ = classifier.classify_image(img_path)
    session_after_first = classifier._session

    _ = classifier.classify_image(img_path)
    session_after_second = classifier._session

    assert initial_session is session_after_first
    assert session_after_first is session_after_second


def test_path_resolution_robustness():
    """Test resolve_model_path works with relative and project paths."""
    resolved_1 = resolve_model_path("../ml/models/swayam_mobilenetv3_small.onnx")
    resolved_2 = resolve_model_path("ml/models/swayam_mobilenetv3_small.onnx")
    resolved_3 = resolve_model_path("swayam_mobilenetv3_small.onnx")

    assert resolved_1 is not None and resolved_1.is_file()
    assert resolved_2 is not None and resolved_2.is_file()
    assert resolved_3 is not None and resolved_3.is_file()
    assert resolved_1 == resolved_2 == resolved_3


# ==============================================================================
# End-to-End Media Upload Endpoint Tests
# ==============================================================================

def test_media_upload_real_onnx_inference_e2e(client: TestClient):
    """8, 9. E2E: Real ONNX inference via POST /incidents/{id}/media.

    Verifies:
    - Real ONNX classification returns SUCCESS.
    - Fire image is recognized as Fire with high confidence (>90%).
    - Incident type is set to MEDICAL_EMERGENCY and is NEVER overwritten by AI prediction.
    """
    assert MODEL_PATH.is_file()
    assert FIRE_SAMPLE_IMAGE.is_file()

    # Set active classifier to real ONNX model
    real_classifier = ONNXImageClassifier(model_path=MODEL_PATH)
    set_classifier(real_classifier)

    try:
        user, headers = create_test_user(client)
        # Create an incident of type MEDICAL_EMERGENCY deliberately
        incident = create_test_incident(client, headers, incident_type="MEDICAL_EMERGENCY")
        incident_id = incident["id"]

        with open(FIRE_SAMPLE_IMAGE, "rb") as f:
            fire_bytes = f.read()

        files = {"file": ("fire_scene.jpg", io.BytesIO(fire_bytes), "image/jpeg")}
        response = client.post(
            f"/api/v1/incidents/{incident_id}/media",
            files=files,
            headers=headers,
        )

        assert response.status_code == 201
        data = response.json()

        # AI Prediction Assertions
        assert data["ai_status"] == "SUCCESS"
        assert data["ai_predicted_category"] == "Fire"
        assert data["ai_confidence"] is not None
        assert data["ai_confidence"] >= 0.90
        assert data["ai_processed_at"] is not None
        assert data["ai_error"] is None  # Successful inference must have null ai_error

        # Critical: Verify Incident type remains strictly unchanged
        inc_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
        assert inc_res.status_code == 200
        assert inc_res.json()["incident_type"] == "MEDICAL_EMERGENCY"

    finally:
        set_classifier(None)


def test_media_upload_when_ai_disabled_e2e(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    """7. Test image upload succeeds without incident when AI is disabled."""
    monkeypatch.setattr(settings, "AI_ENABLED", False)
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers, incident_type="FLOOD")
    incident_id = incident["id"]

    files = {"file": ("flood.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["ai_status"] is None  # Skipped because AI_ENABLED=False
    assert data["ai_predicted_category"] is None
    assert data["file_url"] is not None


def test_media_upload_ai_failure_tolerance_e2e(client: TestClient):
    """6. Test upload succeeds even if AI classifier throws an unexpected error."""
    class CrashingClassifier(ONNXImageClassifier):
        def classify_image(self, image_path):
            raise RuntimeError("Simulated crash during inference")

    set_classifier(CrashingClassifier())

    try:
        user, headers = create_test_user(client)
        incident = create_test_incident(client, headers, incident_type="ROAD_ACCIDENT")
        incident_id = incident["id"]

        files = {"file": ("crash.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
        response = client.post(
            f"/api/v1/incidents/{incident_id}/media",
            files=files,
            headers=headers,
        )

        assert response.status_code == 201
        data = response.json()
        assert data["ai_status"] == "FAILED"
        assert "Simulated crash" in data["ai_error"]
        assert data["ai_predicted_category"] is None

        # Verify incident still intact
        inc_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
        assert inc_res.status_code == 200
        assert inc_res.json()["incident_type"] == "ROAD_ACCIDENT"

    finally:
        set_classifier(None)

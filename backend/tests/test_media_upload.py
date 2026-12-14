from __future__ import annotations

import io
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.ai import (
    AIStatus,
    BaseImageClassifier,
    ClassificationResult,
    PrototypeImageClassifier,
    set_classifier,
)
from app.core.config import settings
from app.main import app

# Minimal valid 1x1 pixel JPEG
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

# Minimal valid 1x1 pixel PNG
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00"
    b"\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)

# Minimal valid 1x1 pixel WEBP
TINY_WEBP = (
    b"RIFF\x1a\x00\x00\x00WEBPVP8 \x0e\x00\x00\x00"
    b"\x30\x01\x00\x9d\x01\x2a\x01\x00\x01\x00\x02\x00\x34\x25"
)


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


def create_test_user(client: TestClient, role: str = "CITIZEN") -> tuple[dict, dict]:
    """Helper to create and login a user with given role."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"

    # Registration endpoint permits CITIZEN and VOLUNTEER.
    reg_role = role if role in ("CITIZEN", "VOLUNTEER") else "CITIZEN"
    reg_payload = {
        "full_name": f"Test User {uuid.uuid4().hex[:4]}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": reg_role,
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()

    # If ADMIN role requested, update directly in DB
    if role == "ADMIN":
        from app.db.session import SessionLocal
        from app.models.enums import UserRole
        from app.models.user import User

        with SessionLocal() as db:
            db_user = db.query(User).filter(User.id == uuid.UUID(user_data["id"])).first()
            if db_user:
                db_user.role = UserRole.ADMIN
                db.commit()
                user_data["role"] = "ADMIN"

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


def create_test_incident(client: TestClient, headers: dict) -> dict:
    """Helper to report an incident."""
    payload = {
        "title": "Incident with Media Attachment",
        "description": "Ground photos attached for verification.",
        "incident_type": "FIRE",
        "severity": "HIGH",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "address": "T. Nagar, Chennai",
    }
    res = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert res.status_code == 201
    return res.json()


def test_upload_jpeg_image_success(client: TestClient):
    """Test successful upload of a valid JPEG image."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("fire_scene.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()

    # Verify response schema fields
    assert "id" in data
    assert data["incident_id"] == incident_id
    assert data["uploader_id"] == user["id"]
    assert data["media_type"] == "IMAGE"
    assert data["file_name"] == "fire_scene.jpg"
    assert data["content_type"] == "image/jpeg"
    assert data["file_size"] == len(TINY_JPEG)
    assert data["file_url"].startswith(f"{settings.UPLOAD_URL_PREFIX}/incidents/")
    assert data["file_url"].endswith(".jpg")

    # Verify physical file existence on disk
    rel_path = data["file_url"].replace(settings.UPLOAD_URL_PREFIX, "").lstrip("/")
    stored_path = Path(settings.UPLOAD_DIR).resolve() / rel_path
    assert stored_path.exists()
    assert stored_path.read_bytes() == TINY_JPEG

    # Verify static file serving via GET on the file_url
    static_res = client.get(data["file_url"])
    assert static_res.status_code == 200
    assert static_res.content == TINY_JPEG


def test_upload_png_image_success(client: TestClient):
    """Test successful upload of a valid PNG image."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("road_accident.png", io.BytesIO(TINY_PNG), "image/png")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()

    assert data["media_type"] == "IMAGE"
    assert data["file_name"] == "road_accident.png"
    assert data["content_type"] == "image/png"
    assert data["file_size"] == len(TINY_PNG)
    assert data["file_url"].endswith(".png")


def test_upload_webp_image_success(client: TestClient):
    """Test successful upload of a valid WEBP image."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("flood_water.webp", io.BytesIO(TINY_WEBP), "image/webp")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()

    assert data["media_type"] == "IMAGE"
    assert data["file_name"] == "flood_water.webp"
    assert data["content_type"] == "image/webp"
    assert data["file_size"] == len(TINY_WEBP)
    assert data["file_url"].endswith(".webp")


def test_upload_image_requires_authentication(client: TestClient):
    """Test that uploading without authentication returns 401 Unauthorized."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("photo.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(f"/api/v1/incidents/{incident_id}/media", files=files)
    assert response.status_code == 401


def test_upload_image_unauthorized_incident_forbidden(client: TestClient):
    """Test that User B cannot upload media to an incident reported by User A."""
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    incident = create_test_incident(client, headers_a)
    incident_id = incident["id"]

    files = {"file": ("hijack.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers_b,
    )
    assert response.status_code == 403
    assert "not permitted" in response.json()["detail"].lower()


def test_upload_image_admin_allowed_on_any_incident(client: TestClient):
    """Test that an ADMIN user is authorized to attach media to any user's incident."""
    user_a, headers_a = create_test_user(client)
    admin_user, admin_headers = create_test_user(client, role="ADMIN")

    incident = create_test_incident(client, headers_a)
    incident_id = incident["id"]

    files = {"file": ("official_inspection.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=admin_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["uploader_id"] == admin_user["id"]
    assert data["incident_id"] == incident_id


def test_upload_image_nonexistent_incident(client: TestClient):
    """Test uploading to a non-existent incident returns 404 Not Found."""
    user, headers = create_test_user(client)
    random_id = str(uuid.uuid4())

    files = {"file": ("test.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{random_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 404
    assert "Incident not found" in response.json()["detail"]


def test_upload_image_invalid_uuid(client: TestClient):
    """Test uploading to an invalid non-UUID path returns 422 Unprocessable Entity."""
    user, headers = create_test_user(client)
    files = {"file": ("test.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        "/api/v1/incidents/not-a-valid-uuid/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 422


def test_upload_image_unsupported_file_extension(client: TestClient):
    """Test uploading a file with an unsupported extension (.txt, .pdf) returns 400 Bad Request."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("notes.txt", io.BytesIO(b"Just text notes"), "text/plain")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 400
    assert "unsupported file extension" in response.json()["detail"].lower()


def test_upload_image_unsupported_mime_type(client: TestClient):
    """Test uploading with an unallowed MIME type header returns 400 Bad Request."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("image.jpg", io.BytesIO(TINY_JPEG), "application/pdf")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 400
    assert "unsupported content-type" in response.json()["detail"].lower()


def test_upload_image_corrupted_or_disguised_file(client: TestClient):
    """Test uploading non-image payload renamed to .jpg is rejected as invalid/corrupted."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    # Text content disguised as .jpg
    fake_image_bytes = b"Hello, I am actually a text file pretending to be an image!"
    files = {"file": ("fake.jpg", io.BytesIO(fake_image_bytes), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 400
    assert "invalid or corrupted" in response.json()["detail"].lower()

    # Truncated JPEG missing EOI marker
    truncated_jpeg = TINY_JPEG[:25]
    files = {"file": ("truncated.jpg", io.BytesIO(truncated_jpeg), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 400
    assert "invalid or corrupted" in response.json()["detail"].lower()


def test_upload_image_oversized_file(client: TestClient):
    """Test uploading an image larger than MAX_UPLOAD_SIZE_BYTES (5 MB) returns 413."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    # Generate oversized content: 5MB + 1024 bytes
    oversized_size = settings.MAX_UPLOAD_SIZE_BYTES + 1024
    oversized_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * (oversized_size - 6) + b"\xff\xd9"
    files = {"file": ("huge_photo.jpg", io.BytesIO(oversized_bytes), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 413
    assert "exceeds maximum allowed size" in response.json()["detail"].lower()


def test_upload_image_empty_file(client: TestClient):
    """Test uploading a 0-byte file returns 400 Bad Request."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("empty.jpg", io.BytesIO(b""), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_list_incident_media(client: TestClient):
    """Test retrieving all media attachments for an incident ordered chronologically."""
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    # Upload 2 images
    client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files={"file": ("first.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")},
        headers=headers,
    )
    client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files={"file": ("second.png", io.BytesIO(TINY_PNG), "image/png")},
        headers=headers,
    )

    # List media
    list_res = client.get(f"/api/v1/incidents/{incident_id}/media", headers=headers)
    assert list_res.status_code == 200
    media_list = list_res.json()

    assert len(media_list) == 2
    assert media_list[0]["file_name"] == "first.jpg"
    assert media_list[1]["file_name"] == "second.png"
    assert media_list[0]["media_type"] == "IMAGE"
    assert media_list[1]["media_type"] == "IMAGE"

    # Another authenticated user can view the incident media list
    other_user, other_headers = create_test_user(client)
    other_list_res = client.get(f"/api/v1/incidents/{incident_id}/media", headers=other_headers)
    assert other_list_res.status_code == 200
    assert len(other_list_res.json()) == 2


def test_list_incident_media_nonexistent_incident(client: TestClient):
    """Test GET media for a non-existent incident returns 404 Not Found."""
    user, headers = create_test_user(client)
    random_id = str(uuid.uuid4())
    res = client.get(f"/api/v1/incidents/{random_id}/media", headers=headers)
    assert res.status_code == 404
    assert "Incident not found" in res.json()["detail"]


def test_upload_image_e2e_ai_integration_default_unavailable(client: TestClient):
    """E2E Test: Uploading an image with no model configured returns UNAVAILABLE status.

    Verifies:
    - IncidentMedia record has ai_status="UNAVAILABLE" and ai_processed_at set.
    - AI does NOT fabricate predicted_category or confidence.
    - Incident remains completely intact.
    """
    set_classifier(None)  # Default state without weights
    user, headers = create_test_user(client)
    incident = create_test_incident(client, headers)
    incident_id = incident["id"]

    files = {"file": ("scene.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
    response = client.post(
        f"/api/v1/incidents/{incident_id}/media",
        files=files,
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()

    assert data["ai_status"] == "UNAVAILABLE"
    assert data["ai_predicted_category"] is None
    assert data["ai_confidence"] is None
    assert data["ai_processed_at"] is not None

    # Verify incident record itself is completely unchanged
    inc_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
    assert inc_res.status_code == 200
    assert inc_res.json()["incident_type"] == incident["incident_type"]


def test_upload_image_e2e_ai_prototype_mock_mode(client: TestClient):
    """E2E Test: Uploading an image with prototype mock classifier enabled.

    Verifies:
    - Returns ai_status="SUCCESS".
    - ai_predicted_category is one of the 4 valid categories.
    - ai_confidence is between 0.0 and 1.0.
    - Results persist in database and appear in GET media.
    """
    mock_classifier = PrototypeImageClassifier(allow_prototype_mock=True)
    set_classifier(mock_classifier)
    try:
        user, headers = create_test_user(client)
        incident = create_test_incident(client, headers)
        incident_id = incident["id"]

        files = {"file": ("fire_evidence.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
        response = client.post(
            f"/api/v1/incidents/{incident_id}/media",
            files=files,
            headers=headers,
        )
        assert response.status_code == 201
        data = response.json()

        assert data["ai_status"] == "SUCCESS"
        assert data["ai_predicted_category"] in ["Fire", "Road Accident", "Flood", "Other"]
        assert isinstance(data["ai_confidence"], float)
        assert 0.0 <= data["ai_confidence"] <= 1.0
        assert data["ai_processed_at"] is not None

        # Verify persistence in database via GET media list
        get_res = client.get(f"/api/v1/incidents/{incident_id}/media", headers=headers)
        assert get_res.status_code == 200
        media_items = get_res.json()
        assert len(media_items) == 1
        assert media_items[0]["ai_status"] == "SUCCESS"
        assert media_items[0]["ai_predicted_category"] == data["ai_predicted_category"]
        assert media_items[0]["ai_confidence"] == data["ai_confidence"]
    finally:
        set_classifier(None)


def test_upload_image_e2e_ai_failure_tolerance(client: TestClient):
    """E2E Test: If the AI classifier throws an unexpected error, the media upload and incident STILL SUCCEED.

    Assistance-only invariant:
    - AI failure must NEVER cancel, delete, suppress, or prevent an emergency incident.
    """
    class CrashingClassifier(BaseImageClassifier):
        def is_model_available(self) -> bool:
            return True

        def classify_image(self, image_path):
            raise RuntimeError("Simulated crash in ML inference engine!")

    set_classifier(CrashingClassifier())
    try:
        user, headers = create_test_user(client)
        incident = create_test_incident(client, headers)
        incident_id = incident["id"]

        files = {"file": ("test.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
        response = client.post(
            f"/api/v1/incidents/{incident_id}/media",
            files=files,
            headers=headers,
        )
        # Upload must STILL succeed with 201 Created!
        assert response.status_code == 201
        data = response.json()

        # AI status reflects the failure gracefully
        assert data["ai_status"] == "FAILED"
        assert "Simulated crash in ML inference engine!" in data["ai_error"]
        assert data["ai_predicted_category"] is None
        assert data["ai_confidence"] is None

        # Incident is fully intact
        inc_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
        assert inc_res.status_code == 200
        assert inc_res.json()["id"] == incident_id
    finally:
        set_classifier(None)


def test_upload_image_e2e_user_incident_type_never_overwritten(client: TestClient):
    """E2E Test: AI predicted category NEVER overwrites user-reported incident type.

    Example: User reports FLOOD, AI predicts FIRE -> incident remains FLOOD.
    """
    class ForceFireClassifier(BaseImageClassifier):
        def is_model_available(self) -> bool:
            return True

        def classify_image(self, image_path):
            return ClassificationResult(
                predicted_category="Fire",
                confidence=0.92,
                status=AIStatus.SUCCESS,
            )

    set_classifier(ForceFireClassifier())
    try:
        user, headers = create_test_user(client)

        # User reports FLOOD incident
        flood_payload = {
            "title": "Severe Street Flooding",
            "description": "Water rising rapidly up to knees.",
            "incident_type": "FLOOD",
            "severity": "HIGH",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "address": "Marina Beach Road, Chennai",
        }
        inc_res = client.post("/api/v1/incidents", json=flood_payload, headers=headers)
        assert inc_res.status_code == 201
        incident = inc_res.json()
        incident_id = incident["id"]
        assert incident["incident_type"] == "FLOOD"

        # User uploads an image, classifier predicts "Fire"
        files = {"file": ("flood_photo.jpg", io.BytesIO(TINY_JPEG), "image/jpeg")}
        media_res = client.post(
            f"/api/v1/incidents/{incident_id}/media",
            files=files,
            headers=headers,
        )
        assert media_res.status_code == 201
        media_data = media_res.json()
        assert media_data["ai_predicted_category"] == "Fire"
        assert media_data["ai_status"] == "SUCCESS"

        # Crucial check: Incident type remains FLOOD, NOT Fire!
        check_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
        assert check_res.status_code == 200
        assert check_res.json()["incident_type"] == "FLOOD"
    finally:
        set_classifier(None)

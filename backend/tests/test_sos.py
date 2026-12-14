from __future__ import annotations

import uuid
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType, NotificationType
from app.models.notification import Notification


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Database session fixture for querying database records in assertions."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_test_user(client: TestClient) -> tuple[dict, dict]:
    """Helper to register and login a unique citizen user, returning (user_data, auth_headers)."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"citizen_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"
    reg_payload = {
        "full_name": f"User {uuid.uuid4().hex[:4]}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": "CITIZEN",
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


# 1. SUCCESSFUL SOS CREATION
def test_create_sos_success(client: TestClient):
    """Test successful SOS creation returns 201 and valid IncidentResponse."""
    user_data, headers = create_test_user(client)
    payload = {
        "latitude": 23.0225,
        "longitude": 72.5714,
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    assert "id" in data
    assert data["id"] is not None
    assert data["title"] == "SOS Alert"
    assert data["description"] == "Emergency SOS triggered"
    assert data["incident_type"] == "OTHER"
    assert data["severity"] == "CRITICAL"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == 23.0225
    assert float(data["longitude"]) == 72.5714
    assert data["reporter_id"] == user_data["id"]
    assert "created_at" in data
    assert "updated_at" in data


# 2. UNAUTHENTICATED SOS RETURNS 401
def test_create_sos_unauthenticated(client: TestClient):
    """Test that triggering SOS without authentication credentials returns 401 Unauthorized."""
    payload = {
        "latitude": 23.0225,
        "longitude": 72.5714,
    }
    response = client.post("/api/v1/incidents/sos", json=payload)
    assert response.status_code == 401


# 3. INVALID LATITUDE RETURNS 422
@pytest.mark.parametrize(
    "invalid_lat",
    [90.00001, 100.0, -90.00001, -150.0, "not-a-number"],
)
def test_create_sos_invalid_latitude(client: TestClient, invalid_lat):
    """Test that out-of-bounds or non-numeric latitude returns 422 Unprocessable Entity."""
    _, headers = create_test_user(client)
    payload = {
        "latitude": invalid_lat,
        "longitude": 72.5714,
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 422


# 4. INVALID LONGITUDE RETURNS 422
@pytest.mark.parametrize(
    "invalid_lon",
    [180.00001, 200.0, -180.00001, -250.0, "not-a-number"],
)
def test_create_sos_invalid_longitude(client: TestClient, invalid_lon):
    """Test that out-of-bounds or non-numeric longitude returns 422 Unprocessable Entity."""
    _, headers = create_test_user(client)
    payload = {
        "latitude": 23.0225,
        "longitude": invalid_lon,
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 422


# 5. CREATED INCIDENT HAS SEVERITY CRITICAL
def test_sos_incident_has_severity_critical(client: TestClient):
    """Test that the created incident always has severity CRITICAL, ignoring client inputs."""
    user_data, headers = create_test_user(client)
    # Attempt to supply a different severity
    payload = {
        "latitude": 28.6139,
        "longitude": 77.2090,
        "severity": "LOW",
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["severity"] == IncidentSeverity.CRITICAL.value


# 6. CREATED INCIDENT HAS STATUS PENDING
def test_sos_incident_has_status_pending(client: TestClient):
    """Test that the created incident always has status PENDING, ignoring client inputs."""
    user_data, headers = create_test_user(client)
    # Attempt to supply a different status
    payload = {
        "latitude": 19.0760,
        "longitude": 72.8777,
        "status": "RESOLVED",
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == IncidentStatus.PENDING.value


# 7. CREATED INCIDENT HAS REPORTER_ID EQUAL TO AUTHENTICATED USER
def test_sos_incident_has_reporter_id_equal_to_current_user(client: TestClient):
    """Test that reporter_id strictly matches the authenticated user and cannot be spoofed."""
    user_data, headers = create_test_user(client)
    spoofed_uuid = str(uuid.uuid4())
    payload = {
        "latitude": 13.0827,
        "longitude": 80.2707,
        "reporter_id": spoofed_uuid,
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["reporter_id"] == user_data["id"]
    assert data["reporter_id"] != spoofed_uuid


# 8. SOS INCIDENT STORES THE SUPPLIED LATITUDE AND LONGITUDE
def test_sos_incident_stores_supplied_coordinates(client: TestClient):
    """Test that high-precision coordinates are accurately stored and returned."""
    _, headers = create_test_user(client)
    exact_lat = 12.9715987
    exact_lon = 77.5945627
    payload = {
        "latitude": exact_lat,
        "longitude": exact_lon,
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert float(data["latitude"]) == pytest.approx(exact_lat, abs=1e-6)
    assert float(data["longitude"]) == pytest.approx(exact_lon, abs=1e-6)


# 9. SOS INCIDENT APPEARS IN THE AUTHENTICATED USER'S INCIDENT LIST
def test_sos_incident_appears_in_my_incidents(client: TestClient):
    """Test that a triggered SOS incident appears in the user's /incidents/my list."""
    user_data, headers = create_test_user(client)
    payload = {
        "latitude": 22.5726,
        "longitude": 88.3639,
    }
    sos_response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert sos_response.status_code == 201
    sos_incident_id = sos_response.json()["id"]

    # Query user's incident list
    my_incidents_res = client.get("/api/v1/incidents/my", headers=headers)
    assert my_incidents_res.status_code == 200
    my_incidents = my_incidents_res.json()

    matching = [inc for inc in my_incidents if inc["id"] == sos_incident_id]
    assert len(matching) == 1
    assert matching[0]["title"] == "SOS Alert"
    assert matching[0]["severity"] == "CRITICAL"
    assert matching[0]["status"] == "PENDING"
    assert matching[0]["incident_type"] == "OTHER"


# 10. NOTIFICATION RECORD CREATION WITH SOS_ALERT
def test_sos_creates_notification_record(client: TestClient, db_session):
    """Test that triggering an SOS creates an internal Notification record with SOS_ALERT type."""
    user_data, headers = create_test_user(client)
    payload = {
        "latitude": 26.9124,
        "longitude": 75.7873,
    }
    response = client.post("/api/v1/incidents/sos", json=payload, headers=headers)
    assert response.status_code == 201
    sos_incident_id = uuid.UUID(response.json()["id"])
    user_uuid = uuid.UUID(user_data["id"])

    # Query the database for notification created during SOS
    notification = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == sos_incident_id,
            Notification.user_id == user_uuid,
        )
        .first()
    )

    assert notification is not None
    assert notification.notification_type == NotificationType.SOS_ALERT
    assert notification.title == "SOS Alert Sent"
    assert "SOS alert has been created" in notification.message
    assert notification.is_read is False

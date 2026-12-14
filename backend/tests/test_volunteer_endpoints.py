"""Tests for volunteer self-service API endpoints."""
import uuid
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.enums import UserRole
from app.models.user import User
from app.models.volunteer import Volunteer


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, role: str) -> tuple[dict, dict]:
    """Helper to create and login a user with the given role."""
    unique_suffix = uuid.uuid4().hex[:8]
    unique_phone = f"+9199{uuid.uuid4().int % 100000000:08d}"
    unique_email = f"user_{unique_suffix}@selfservicetest.org"
    password = "SecurePassword123!"

    reg_payload = {
        "full_name": f"{role.capitalize()} {unique_suffix}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": role,
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201, f"Failed registration: {reg_res.text}"
    user_data = reg_res.json()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200, f"Failed login: {login_res.text}"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


def test_volunteer_profile_read_and_update_lifecycle(client: TestClient):
    """Verify volunteer can fetch their profile, update location, and toggle availability."""
    user_data, headers = register_and_login(client, UserRole.VOLUNTEER.value)

    # 1. GET /api/v1/volunteers/me
    get_res = client.get("/api/v1/volunteers/me", headers=headers)
    assert get_res.status_code == 200, get_res.text
    profile = get_res.json()
    assert profile["user_id"] == user_data["id"]
    assert profile["is_available"] is True
    initial_updated_at = profile["updated_at"]

    # 2. PATCH /api/v1/volunteers/me/location
    loc_payload = {
        "latitude": 28.6304,
        "longitude": 77.2177,
    }
    loc_res = client.patch("/api/v1/volunteers/me/location", json=loc_payload, headers=headers)
    assert loc_res.status_code == 200, loc_res.text
    loc_data = loc_res.json()
    assert float(loc_data["current_latitude"]) == 28.6304
    assert float(loc_data["current_longitude"]) == 77.2177

    # 3. PATCH /api/v1/volunteers/me/availability (Go off-duty)
    avail_payload = {"is_available": False}
    avail_res = client.patch("/api/v1/volunteers/me/availability", json=avail_payload, headers=headers)
    assert avail_res.status_code == 200, avail_res.text
    avail_data = avail_res.json()
    assert avail_data["is_available"] is False

    # 4. Turn back on-duty
    avail_res2 = client.patch("/api/v1/volunteers/me/availability", json={"is_available": True}, headers=headers)
    assert avail_res2.status_code == 200
    assert avail_res2.json()["is_available"] is True


def test_volunteer_endpoints_access_control(client: TestClient):
    """Verify non-volunteers (citizens) and unauthenticated callers are rejected."""
    # Unauthenticated
    unauth_res = client.get("/api/v1/volunteers/me")
    assert unauth_res.status_code == 401

    # Citizen role
    citizen_user, citizen_headers = register_and_login(client, UserRole.CITIZEN.value)
    forbidden_get = client.get("/api/v1/volunteers/me", headers=citizen_headers)
    assert forbidden_get.status_code == 403

    forbidden_loc = client.patch(
        "/api/v1/volunteers/me/location",
        json={"latitude": 28.63, "longitude": 77.21},
        headers=citizen_headers,
    )
    assert forbidden_loc.status_code == 403


def test_volunteer_location_validation(client: TestClient):
    """Verify out-of-range latitude/longitude coordinates are rejected with 422."""
    _, headers = register_and_login(client, UserRole.VOLUNTEER.value)

    invalid_lat = client.patch(
        "/api/v1/volunteers/me/location",
        json={"latitude": 95.0, "longitude": 77.21},
        headers=headers,
    )
    assert invalid_lat.status_code == 422

    invalid_lon = client.patch(
        "/api/v1/volunteers/me/location",
        json={"latitude": 28.63, "longitude": 200.0},
        headers=headers,
    )
    assert invalid_lon.status_code == 422

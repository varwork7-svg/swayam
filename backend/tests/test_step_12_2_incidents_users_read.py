from __future__ import annotations

import uuid
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType, UserRole
from app.models.incident import Incident
from app.models.user import EmergencyContact, User


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    """Database session fixture."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_user_with_role(client: TestClient, role: UserRole, is_active: bool = True) -> tuple[dict, dict]:
    """Helper to create and log in a user with a specific role."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"

    # Register initially as citizen
    reg_payload = {
        "full_name": f"Test {role.value}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": "CITIZEN",
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    user_id = uuid.UUID(user_data["id"])

    # Update role and active status in DB directly if not CITIZEN
    with SessionLocal() as session:
        u = session.query(User).filter(User.id == user_id).first()
        assert u is not None
        u.role = role
        u.is_active = is_active
        session.commit()

    if not is_active:
        return user_data, {}

    # Login to acquire token
    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


# ============================================================================
# 1. Authorization Tests
# ============================================================================
def test_admin_endpoints_require_admin_role(client: TestClient):
    """Test that non-admin and unauthenticated users cannot access admin endpoints."""
    # 1. Unauthenticated -> 401
    res_unauth = client.get("/api/v1/admin/incidents")
    assert res_unauth.status_code == 401

    # 2. Citizen -> 403
    _, citizen_headers = create_user_with_role(client, UserRole.CITIZEN)
    res_citizen = client.get("/api/v1/admin/incidents", headers=citizen_headers)
    assert res_citizen.status_code == 403
    assert "Operation not permitted" in res_citizen.json()["detail"]

    # 3. Volunteer -> 403
    _, vol_headers = create_user_with_role(client, UserRole.VOLUNTEER)
    res_vol = client.get("/api/v1/admin/incidents", headers=vol_headers)
    assert res_vol.status_code == 403

    # 4. Admin -> 200
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    res_admin = client.get("/api/v1/admin/incidents", headers=admin_headers)
    assert res_admin.status_code == 200


def test_inactive_admin_blocked(client: TestClient):
    """Test that deactivated admin accounts receive 400 Bad Request."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    token = admin_headers["Authorization"].split(" ")[1]

    # Deactivate the admin in DB
    from app.core.security import decode_access_token
    payload = decode_access_token(token)
    admin_id = uuid.UUID(payload["sub"])

    with SessionLocal() as session:
        u = session.query(User).filter(User.id == admin_id).first()
        assert u is not None
        u.is_active = False
        session.commit()

    res = client.get("/api/v1/admin/incidents", headers=admin_headers)
    assert res.status_code == 400
    assert "Inactive user account" in res.json()["detail"]


# ============================================================================
# 2. Incidents List & Filtering Tests
# ============================================================================
def test_admin_incidents_filtering_and_pagination(client: TestClient, db):
    """Test incident querying with status, severity, search, and pagination."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)

    unique_keyword = f"Warehouse_{uuid.uuid4().hex[:6]}"
    # Create distinct incidents for filtering
    inc_fire = Incident(
        title="Admin Test Fire Incident",
        description=f"Major fire in {unique_keyword}",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.CRITICAL,
        status=IncidentStatus.PENDING,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
        address="Andheri East",
    )
    inc_medical = Incident(
        title="Admin Test Medical Incident",
        description="Ambulance needed",
        incident_type=IncidentType.MEDICAL_EMERGENCY,
        severity=IncidentSeverity.MEDIUM,
        status=IncidentStatus.RESOLVED,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
        address="Bandra West",
    )
    inc_sos = Incident(
        title="SOS Alert",
        description="Emergency SOS triggered",
        incident_type=IncidentType.OTHER,
        severity=IncidentSeverity.CRITICAL,
        status=IncidentStatus.PENDING,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
    )
    db.add_all([inc_fire, inc_medical, inc_sos])
    db.commit()

    # 1. Filter by status=PENDING
    res_pending = client.get("/api/v1/admin/incidents?status=PENDING", headers=admin_headers)
    assert res_pending.status_code == 200
    data_pending = res_pending.json()
    for item in data_pending["items"]:
        assert item["status"] == "PENDING"

    # 2. Filter by incident_type=FIRE
    res_type = client.get("/api/v1/admin/incidents?incident_type=FIRE", headers=admin_headers)
    assert res_type.status_code == 200
    data_type = res_type.json()
    for item in data_type["items"]:
        assert item["incident_type"] == "FIRE"

    # 3. Search query using unique keyword
    res_search = client.get(f"/api/v1/admin/incidents?search={unique_keyword}", headers=admin_headers)
    assert res_search.status_code == 200
    data_search = res_search.json()
    assert data_search["total"] == 1
    assert data_search["items"][0]["description"] == f"Major fire in {unique_keyword}"

    # 4. Check SOS flag
    res_sos = client.get(f"/api/v1/admin/incidents/{inc_sos.id}", headers=admin_headers)
    assert res_sos.status_code == 200
    assert res_sos.json()["is_sos"] is True

    # 5. Pagination boundary validation
    res_invalid_page = client.get("/api/v1/admin/incidents?page=0", headers=admin_headers)
    assert res_invalid_page.status_code == 422
    res_invalid_size = client.get("/api/v1/admin/incidents?page_size=101", headers=admin_headers)
    assert res_invalid_size.status_code == 422

    # Cleanup
    db.delete(inc_fire)
    db.delete(inc_medical)
    db.delete(inc_sos)
    db.commit()


def test_admin_incident_detail_not_found(client: TestClient):
    """Test 404 response for non-existent incident ID."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    random_id = uuid.uuid4()
    res = client.get(f"/api/v1/admin/incidents/{random_id}", headers=admin_headers)
    assert res.status_code == 404
    assert res.json()["detail"] == "Incident not found"


# ============================================================================
# 3. Users List & Detail Tests
# ============================================================================
def test_admin_users_filtering_and_detail(client: TestClient, db):
    """Test user directory filtering by role, status, and detail retrieval."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    citizen_user, _ = create_user_with_role(client, UserRole.CITIZEN)

    citizen_id = uuid.UUID(citizen_user["id"])
    # Add an emergency contact for the citizen
    contact = EmergencyContact(
        user_id=citizen_id,
        name="Guardian Contact",
        phone_number="+919876543210",
        relationship="Parent",
    )
    db.add(contact)
    db.commit()

    # 1. Filter by role=CITIZEN
    res_role = client.get("/api/v1/admin/users?role=CITIZEN", headers=admin_headers)
    assert res_role.status_code == 200
    data_role = res_role.json()
    assert data_role["total"] >= 1
    for item in data_role["items"]:
        assert item["role"] == "CITIZEN"
        assert "***" in item["phone_number_masked"]

    # 2. Inspect user detail
    res_detail = client.get(f"/api/v1/admin/users/{citizen_id}", headers=admin_headers)
    assert res_detail.status_code == 200
    detail = res_detail.json()
    assert detail["id"] == str(citizen_id)
    assert detail["phone_number"] == citizen_user["phone_number"]  # Unmasked in detail
    assert len(detail["emergency_contacts"]) == 1
    assert detail["emergency_contacts"][0]["name"] == "Guardian Contact"

    # 3. Non-existent user -> 404
    res_404 = client.get(f"/api/v1/admin/users/{uuid.uuid4()}", headers=admin_headers)
    assert res_404.status_code == 404

    # Cleanup
    db.delete(contact)
    db.commit()

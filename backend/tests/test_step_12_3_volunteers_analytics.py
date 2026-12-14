from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.assignment import IncidentAssignment
from app.models.enums import (
    AssignmentStatus,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    UserRole,
)
from app.models.incident import Incident
from app.models.user import User
from app.models.volunteer import Volunteer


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


def create_user_with_role(client: TestClient, role: UserRole) -> tuple[dict, dict]:
    """Helper to create and log in a user with a specific role."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"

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

    with SessionLocal() as session:
        u = session.query(User).filter(User.id == user_id).first()
        assert u is not None
        u.role = role
        session.commit()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


# ============================================================================
# 1. Volunteer Roster & Inspection Tests
# ============================================================================
def test_admin_volunteers_list_and_detail(client: TestClient, db):
    """Test volunteer roster filtering, masking, assignment counts, and detailed inspection."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)

    # Create two volunteers: one available, one busy/unavailable
    unique_vol_token = uuid.uuid4().hex[:6]
    vol_user_1 = User(
        full_name=f"Volunteer Alpha_{unique_vol_token}",
        phone_number=f"+9198{uuid.uuid4().hex[:8]}",
        email=f"vol1_{unique_vol_token}@example.com",
        role=UserRole.VOLUNTEER,
        is_active=True,
    )
    vol_user_2 = User(
        full_name=f"Volunteer Beta_{unique_vol_token}",
        phone_number=f"+9198{uuid.uuid4().hex[:8]}",
        email=f"vol2_{unique_vol_token}@example.com",
        role=UserRole.VOLUNTEER,
        is_active=True,
    )
    db.add_all([vol_user_1, vol_user_2])
    db.flush()

    vol_profile_1 = Volunteer(
        user_id=vol_user_1.id,
        is_available=True,
        current_latitude=Decimal("19.0760"),
        current_longitude=Decimal("72.8777"),
    )
    vol_profile_2 = Volunteer(
        user_id=vol_user_2.id,
        is_available=False,
        current_latitude=Decimal("28.6139"),
        current_longitude=Decimal("77.2090"),
    )
    db.add_all([vol_profile_1, vol_profile_2])
    db.flush()

    # Create an active assignment for volunteer 1 and completed assignment for volunteer 2
    inc = Incident(
        title="Volunteer Test Incident",
        severity=IncidentSeverity.HIGH,
        status=IncidentStatus.ASSIGNED,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
    )
    db.add(inc)
    db.flush()

    assign_1 = IncidentAssignment(
        incident_id=inc.id,
        volunteer_id=vol_profile_1.id,
        status=AssignmentStatus.IN_PROGRESS,
    )
    assign_2 = IncidentAssignment(
        incident_id=inc.id,
        volunteer_id=vol_profile_2.id,
        status=AssignmentStatus.COMPLETED,
    )
    db.add_all([assign_1, assign_2])
    db.commit()

    # 1. Search by unique token
    res_search = client.get(
        f"/api/v1/admin/volunteers?search={unique_vol_token}",
        headers=admin_headers,
    )
    assert res_search.status_code == 200
    data_search = res_search.json()
    assert data_search["total"] == 2

    # Check phone masking
    for v in data_search["items"]:
        assert "***" in v["phone_number_masked"]

    # 2. Filter by is_available=True
    res_avail = client.get(
        f"/api/v1/admin/volunteers?search={unique_vol_token}&is_available=true",
        headers=admin_headers,
    )
    assert res_avail.status_code == 200
    data_avail = res_avail.json()
    assert data_avail["total"] == 1
    assert data_avail["items"][0]["is_available"] is True
    assert data_avail["items"][0]["active_assignments_count"] == 1

    # 3. Inspect volunteer detail
    res_detail = client.get(
        f"/api/v1/admin/volunteers/{vol_profile_1.id}",
        headers=admin_headers,
    )
    assert res_detail.status_code == 200
    detail = res_detail.json()
    assert detail["id"] == str(vol_profile_1.id)
    assert detail["phone_number"] == vol_user_1.phone_number  # Unmasked in detail
    assert len(detail["assignments"]) == 1
    assert detail["assignments"][0]["status"] == "IN_PROGRESS"

    # 4. Non-existent volunteer -> 404
    res_404 = client.get(f"/api/v1/admin/volunteers/{uuid.uuid4()}", headers=admin_headers)
    assert res_404.status_code == 404

    # Cleanup
    db.delete(assign_1)
    db.delete(assign_2)
    db.delete(inc)
    db.delete(vol_profile_1)
    db.delete(vol_profile_2)
    db.delete(vol_user_1)
    db.delete(vol_user_2)
    db.commit()


# ============================================================================
# 2. Statistics & Analytics Tests
# ============================================================================
def test_admin_stats_overview(client: TestClient):
    """Test top-level dashboard KPI counters."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)

    res = client.get("/api/v1/admin/stats/overview", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()

    # Verify all expected keys exist and are valid non-negative integers
    expected_keys = [
        "total_incidents",
        "active_emergencies",
        "pending_incidents",
        "assigned_incidents",
        "in_progress_incidents",
        "resolved_incidents",
        "cancelled_incidents",
        "sos_incidents",
        "total_users",
        "total_citizens",
        "total_volunteers",
        "available_volunteers",
    ]
    for key in expected_keys:
        assert key in data
        assert isinstance(data[key], int)
        assert data[key] >= 0

    assert data["total_users"] >= data["total_citizens"] + data["total_volunteers"]


def test_admin_incident_analytics_and_latency(client: TestClient, db):
    """Test incident distributions, time trends, and latency calculation."""
    _, admin_headers = create_user_with_role(client, UserRole.ADMIN)

    # Seed an incident with known timeline to verify latency
    now = datetime.now(timezone.utc)
    t_created = now - timedelta(minutes=30)
    t_assigned = now - timedelta(minutes=25)  # 5 min assignment latency = 300 seconds
    t_resolved = now - timedelta(minutes=10)  # 20 min resolution latency = 1200 seconds

    inc = Incident(
        title="Analytics Latency Test Fire",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.CRITICAL,
        status=IncidentStatus.RESOLVED,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
        created_at=t_created,
        updated_at=t_resolved,
    )
    db.add(inc)
    db.flush()

    # Create dummy volunteer for assignment
    vol_user = User(
        full_name="Latency Volunteer",
        phone_number=f"+9198{uuid.uuid4().hex[:8]}",
        role=UserRole.VOLUNTEER,
        is_active=True,
    )
    db.add(vol_user)
    db.flush()

    vol = Volunteer(user_id=vol_user.id, is_available=True)
    db.add(vol)
    db.flush()

    assign = IncidentAssignment(
        incident_id=inc.id,
        volunteer_id=vol.id,
        status=AssignmentStatus.COMPLETED,
        assigned_at=t_assigned,
        completed_at=t_resolved,
    )
    db.add(assign)
    db.commit()

    # Query analytics
    res = client.get("/api/v1/admin/stats/incidents?days=7", headers=admin_headers)
    assert res.status_code == 200
    stats = res.json()

    assert "type_distribution" in stats
    assert "severity_distribution" in stats
    assert "status_distribution" in stats
    assert "daily_trends" in stats
    assert "avg_assignment_time_seconds" in stats
    assert "avg_resolution_time_seconds" in stats

    # Latency numbers should be non-negative floats
    assert isinstance(stats["avg_assignment_time_seconds"], float)
    assert isinstance(stats["avg_resolution_time_seconds"], float)
    assert stats["avg_assignment_time_seconds"] > 0
    assert stats["avg_resolution_time_seconds"] > 0

    # Cleanup
    db.delete(assign)
    db.delete(inc)
    db.delete(vol)
    db.delete(vol_user)
    db.commit()

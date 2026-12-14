from __future__ import annotations

import uuid
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.assignment import IncidentAssignment
from app.models.audit_log import AdminAuditLog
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
# 1. Incident Status Override & Assignment Reconciliation Tests
# ============================================================================
def test_admin_incident_status_override_and_audit(client: TestClient, db):
    """Test admin overriding incident status, reconciling assignments, and audit logging."""
    admin_data, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    admin_id = uuid.UUID(admin_data["id"])

    # Create incident with open assignment
    inc = Incident(
        title="Status Override Test Fire",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.HIGH,
        status=IncidentStatus.ASSIGNED,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
    )
    db.add(inc)
    db.flush()

    vol_user = User(
        full_name="Assigned Responder",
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
        status=AssignmentStatus.IN_PROGRESS,
    )
    db.add(assign)
    db.commit()

    # Admin forces status to RESOLVED
    res = client.patch(
        f"/api/v1/admin/incidents/{inc.id}/status",
        json={"status": "RESOLVED", "reason": "Incident verified resolved on ground"},
        headers=admin_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "RESOLVED"

    # Verify open assignment was reconciled to COMPLETED
    db.refresh(assign)
    assert assign.status == AssignmentStatus.COMPLETED
    assert assign.completed_at is not None

    # Verify AdminAuditLog entry was created
    audit = (
        db.query(AdminAuditLog)
        .filter(
            AdminAuditLog.target_type == "INCIDENT",
            AdminAuditLog.target_id == inc.id,
            AdminAuditLog.action == "INCIDENT_STATUS_OVERRIDE",
        )
        .first()
    )
    assert audit is not None
    assert audit.admin_id == admin_id
    assert "RESOLVED" in audit.details
    assert audit.reason == "Incident verified resolved on ground"

    # Cleanup
    db.delete(audit)
    db.delete(assign)
    db.delete(inc)
    db.delete(vol)
    db.delete(vol_user)
    db.commit()


# ============================================================================
# 2. Administrative Volunteer Assignment Tests
# ============================================================================
def test_admin_manual_volunteer_assignment(client: TestClient, db):
    """Test admin manually dispatching volunteer, preventing duplicates, and audit logging."""
    admin_data, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    admin_id = uuid.UUID(admin_data["id"])

    # Create pending incident
    inc = Incident(
        title="Dispatch Test Incident",
        severity=IncidentSeverity.MEDIUM,
        status=IncidentStatus.PENDING,
        latitude=Decimal("19.0760"),
        longitude=Decimal("72.8777"),
    )
    db.add(inc)
    db.flush()

    # Create active volunteer
    vol_user = User(
        full_name="Quick Responder",
        phone_number=f"+9198{uuid.uuid4().hex[:8]}",
        role=UserRole.VOLUNTEER,
        is_active=True,
    )
    db.add(vol_user)
    db.flush()

    vol = Volunteer(user_id=vol_user.id, is_available=True)
    db.add(vol)
    db.commit()

    # 1. Manual assignment succeeds
    payload = {
        "volunteer_id": str(vol.id),
        "notes": "Dispatcher prioritized route",
        "reason": "Nearest available responder",
    }
    res = client.post(
        f"/api/v1/admin/incidents/{inc.id}/assign",
        json=payload,
        headers=admin_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ASSIGNED"
    assert len(data["assignments"]) == 1
    assert data["assignments"][0]["volunteer_id"] == str(vol.id)
    assert data["assignments"][0]["notes"] == "Dispatcher prioritized route"

    # Verify audit log
    audit = (
        db.query(AdminAuditLog)
        .filter(
            AdminAuditLog.target_type == "INCIDENT",
            AdminAuditLog.target_id == inc.id,
            AdminAuditLog.action == "INCIDENT_ASSIGNMENT",
        )
        .first()
    )
    assert audit is not None
    assert audit.admin_id == admin_id
    assert audit.reason == "Nearest available responder"

    # 2. Duplicate assignment rejected -> 409 Conflict
    res_dup = client.post(
        f"/api/v1/admin/incidents/{inc.id}/assign",
        json=payload,
        headers=admin_headers,
    )
    assert res_dup.status_code == 409
    assert "already actively assigned" in res_dup.json()["detail"]

    # 3. Cannot assign to resolved incident -> 409 Conflict
    inc.status = IncidentStatus.RESOLVED
    db.commit()

    vol_user2 = User(
        full_name="Second Responder",
        phone_number=f"+9198{uuid.uuid4().hex[:8]}",
        role=UserRole.VOLUNTEER,
        is_active=True,
    )
    db.add(vol_user2)
    db.flush()
    vol2 = Volunteer(user_id=vol_user2.id, is_available=True)
    db.add(vol2)
    db.commit()

    res_resolved = client.post(
        f"/api/v1/admin/incidents/{inc.id}/assign",
        json={"volunteer_id": str(vol2.id)},
        headers=admin_headers,
    )
    assert res_resolved.status_code == 409
    assert "Cannot assign volunteer" in res_resolved.json()["detail"]

    # Cleanup
    db.query(IncidentAssignment).filter(IncidentAssignment.incident_id == inc.id).delete()
    db.delete(audit)
    db.delete(inc)
    db.delete(vol)
    db.delete(vol2)
    db.delete(vol_user)
    db.delete(vol_user2)
    db.commit()


# ============================================================================
# 3. User Status & Self-Lockout Prevention Tests
# ============================================================================
def test_admin_user_status_and_self_lockout(client: TestClient, db):
    """Test user deactivation, audit logging, and prevention of admin self-lockout."""
    admin_data, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    admin_id = uuid.UUID(admin_data["id"])

    citizen_data, _ = create_user_with_role(client, UserRole.CITIZEN)
    citizen_id = uuid.UUID(citizen_data["id"])

    # 1. Admin deactivates citizen -> 200 OK
    res_deactivate = client.patch(
        f"/api/v1/admin/users/{citizen_id}/status",
        json={"is_active": False, "reason": "Policy violation investigation"},
        headers=admin_headers,
    )
    assert res_deactivate.status_code == 200
    assert res_deactivate.json()["is_active"] is False

    # Verify audit log
    audit = (
        db.query(AdminAuditLog)
        .filter(
            AdminAuditLog.target_type == "USER",
            AdminAuditLog.target_id == citizen_id,
            AdminAuditLog.action == "USER_STATUS_UPDATE",
        )
        .first()
    )
    assert audit is not None
    assert audit.admin_id == admin_id
    assert audit.reason == "Policy violation investigation"

    # 2. Administrator attempts self-deactivation -> 400 Bad Request
    res_self = client.patch(
        f"/api/v1/admin/users/{admin_id}/status",
        json={"is_active": False, "reason": "Accidental lockout test"},
        headers=admin_headers,
    )
    assert res_self.status_code == 400
    assert "cannot deactivate their own account" in res_self.json()["detail"]

    # Cleanup
    db.delete(audit)
    db.commit()


# ============================================================================
# 4. Volunteer Availability Override Tests
# ============================================================================
def test_admin_volunteer_availability_override(client: TestClient, db):
    """Test admin overriding volunteer availability and audit logging."""
    admin_data, admin_headers = create_user_with_role(client, UserRole.ADMIN)
    admin_id = uuid.UUID(admin_data["id"])

    vol_user = User(
        full_name="Availability Test Vol",
        phone_number=f"+9198{uuid.uuid4().hex[:8]}",
        role=UserRole.VOLUNTEER,
        is_active=True,
    )
    db.add(vol_user)
    db.flush()

    vol = Volunteer(user_id=vol_user.id, is_available=True)
    db.add(vol)
    db.commit()

    # Override availability to False
    res = client.patch(
        f"/api/v1/admin/volunteers/{vol.id}/availability",
        json={"is_available": False, "reason": "Off-shift admin override"},
        headers=admin_headers,
    )
    assert res.status_code == 200
    assert res.json()["is_available"] is False

    # Verify audit log
    audit = (
        db.query(AdminAuditLog)
        .filter(
            AdminAuditLog.target_type == "VOLUNTEER",
            AdminAuditLog.target_id == vol.id,
            AdminAuditLog.action == "VOLUNTEER_AVAILABILITY_OVERRIDE",
        )
        .first()
    )
    assert audit is not None
    assert audit.admin_id == admin_id
    assert audit.reason == "Off-shift admin override"

    # Cleanup
    db.delete(audit)
    db.delete(vol)
    db.delete(vol_user)
    db.commit()

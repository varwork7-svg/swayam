from __future__ import annotations

import uuid
from datetime import datetime
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.assignment import IncidentAssignment
from app.models.enums import AssignmentStatus, IncidentStatus, UserRole
from app.models.incident import Incident
from app.models.volunteer import Volunteer


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Database session fixture for verifying database records."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_user_with_role(client: TestClient, role: str) -> tuple[dict, dict]:
    """Helper to register and login a user with the specified role."""
    unique_phone = f"+9197{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"
    reg_payload = {
        "full_name": f"{role.capitalize()} {uuid.uuid4().hex[:4]}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": role,
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201, f"Failed to register user: {reg_res.text}"
    user_data = reg_res.json()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200, f"Failed to login: {login_res.text}"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


def create_pending_incident(client: TestClient, citizen_headers: dict) -> dict:
    """Helper to create an incident with initial PENDING status."""
    payload = {
        "title": f"Test Emergency {uuid.uuid4().hex[:6]}",
        "description": "Urgent assistance requested",
        "incident_type": "FIRE",
        "severity": "HIGH",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "address": "123 Rescue Avenue",
    }
    res = client.post("/api/v1/incidents", json=payload, headers=citizen_headers)
    assert res.status_code == 201, f"Failed to create incident: {res.text}"
    data = res.json()
    assert data["status"] == "PENDING"
    return data


# ============================================================================
# A. Volunteer can list pending incidents
# ============================================================================
def test_volunteer_can_list_pending_incidents(client: TestClient):
    """Test A: Volunteer can retrieve list of pending incidents filtered by ?status=PENDING."""
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, volunteer_headers = create_user_with_role(client, "VOLUNTEER")

    incident = create_pending_incident(client, citizen_headers)

    response = client.get("/api/v1/incidents?status=PENDING", headers=volunteer_headers)
    assert response.status_code == 200
    incidents = response.json()
    assert isinstance(incidents, list)

    matching = [inc for inc in incidents if inc["id"] == incident["id"]]
    assert len(matching) == 1
    assert matching[0]["status"] == "PENDING"


# ============================================================================
# B, C, D. Pending incident can be accepted by a volunteer
# ============================================================================
def test_accept_incident_success(client: TestClient, db_session):
    """Test B, C, D: Pending incident accepted by volunteer transitions to ASSIGNED

    and creates an IncidentAssignment record with ACCEPTED status.
    """
    citizen_user, citizen_headers = create_user_with_role(client, "CITIZEN")
    volunteer_user, volunteer_headers = create_user_with_role(client, "VOLUNTEER")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    accept_res = client.post(
        f"/api/v1/incidents/{incident_id}/accept",
        headers=volunteer_headers,
    )
    assert accept_res.status_code == 200
    updated_incident = accept_res.json()

    # C. Status changed to ASSIGNED
    assert updated_incident["id"] == incident_id
    assert updated_incident["status"] == "ASSIGNED"

    # D. Assignment is created with ACCEPTED status in database
    volunteer_rec = (
        db_session.query(Volunteer)
        .filter(Volunteer.user_id == uuid.UUID(volunteer_user["id"]))
        .first()
    )
    assert volunteer_rec is not None

    assignment = (
        db_session.query(IncidentAssignment)
        .filter(
            IncidentAssignment.incident_id == uuid.UUID(incident_id),
            IncidentAssignment.volunteer_id == volunteer_rec.id,
        )
        .first()
    )
    assert assignment is not None
    assert assignment.status == AssignmentStatus.ACCEPTED
    assert assignment.assigned_at is not None


# ============================================================================
# E. Second volunteer cannot accept the already-assigned incident
# ============================================================================
def test_second_volunteer_cannot_accept_already_assigned_incident(client: TestClient, db_session):
    """Test E: A second volunteer attempting to accept an already-assigned incident is rejected with 409.

    Verifies only one active assignment exists and incident remains assigned to the first volunteer.
    """
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    volunteer1_user, volunteer1_headers = create_user_with_role(client, "VOLUNTEER")
    _, volunteer2_headers = create_user_with_role(client, "VOLUNTEER")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    # First volunteer accepts
    res1 = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer1_headers)
    assert res1.status_code == 200
    assert res1.json()["status"] == "ASSIGNED"

    # Second volunteer attempts to accept
    res2 = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer2_headers)
    assert res2.status_code == 409
    assert "Only PENDING incidents can be accepted" in res2.json()["detail"]

    # Verify database integrity: only one assignment exists and incident is assigned to Volunteer 1
    assignments = (
        db_session.query(IncidentAssignment)
        .filter(IncidentAssignment.incident_id == uuid.UUID(incident_id))
        .all()
    )
    assert len(assignments) == 1
    vol1_rec = (
        db_session.query(Volunteer)
        .filter(Volunteer.user_id == uuid.UUID(volunteer1_user["id"]))
        .first()
    )
    assert assignments[0].volunteer_id == vol1_rec.id
    assert assignments[0].status == AssignmentStatus.ACCEPTED

    db_incident = db_session.query(Incident).filter(Incident.id == uuid.UUID(incident_id)).first()
    assert db_incident.status == IncidentStatus.ASSIGNED


# ============================================================================
# Duplicate acceptance by same volunteer is safely rejected
# ============================================================================
def test_same_volunteer_duplicate_acceptance_rejected(client: TestClient):
    """Test duplicate acceptance by the same volunteer is rejected with 409."""
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, volunteer_headers = create_user_with_role(client, "VOLUNTEER")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    res1 = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
    assert res1.status_code == 200

    # Repeat accept call
    res2 = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
    assert res2.status_code == 409


# ============================================================================
# F, G. Assigned volunteer can change ASSIGNED → IN_PROGRESS
# ============================================================================
def test_transition_assigned_to_in_progress(client: TestClient, db_session):
    """Test F, G: Assigned volunteer can transition incident to IN_PROGRESS.

    Assignment status updates to IN_PROGRESS and responded_at is populated.
    """
    volunteer_user, volunteer_headers = create_user_with_role(client, "VOLUNTEER")
    _, citizen_headers = create_user_with_role(client, "CITIZEN")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    # Accept incident
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)

    # Transition to IN_PROGRESS
    patch_res = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=volunteer_headers,
    )
    assert patch_res.status_code == 200
    data = patch_res.json()
    assert data["status"] == "IN_PROGRESS"

    # Verify assignment in DB
    volunteer_rec = (
        db_session.query(Volunteer)
        .filter(Volunteer.user_id == uuid.UUID(volunteer_user["id"]))
        .first()
    )
    assignment = (
        db_session.query(IncidentAssignment)
        .filter(
            IncidentAssignment.incident_id == uuid.UUID(incident_id),
            IncidentAssignment.volunteer_id == volunteer_rec.id,
        )
        .first()
    )
    assert assignment.status == AssignmentStatus.IN_PROGRESS
    assert assignment.responded_at is not None


# ============================================================================
# H, I. IN_PROGRESS → RESOLVED works and assignment changes to COMPLETED
# ============================================================================
def test_transition_in_progress_to_resolved(client: TestClient, db_session):
    """Test H, I: Assigned volunteer transitions IN_PROGRESS to RESOLVED.

    Assignment status updates to COMPLETED and completed_at is populated.
    """
    volunteer_user, volunteer_headers = create_user_with_role(client, "VOLUNTEER")
    _, citizen_headers = create_user_with_role(client, "CITIZEN")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    # Accept -> ASSIGNED
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)

    # ASSIGNED -> IN_PROGRESS
    client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=volunteer_headers,
    )

    # IN_PROGRESS -> RESOLVED
    res = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "RESOLVED"},
        headers=volunteer_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "RESOLVED"

    # Verify assignment in DB
    volunteer_rec = (
        db_session.query(Volunteer)
        .filter(Volunteer.user_id == uuid.UUID(volunteer_user["id"]))
        .first()
    )
    assignment = (
        db_session.query(IncidentAssignment)
        .filter(
            IncidentAssignment.incident_id == uuid.UUID(incident_id),
            IncidentAssignment.volunteer_id == volunteer_rec.id,
        )
        .first()
    )
    assert assignment.status == AssignmentStatus.COMPLETED
    assert assignment.completed_at is not None


# ============================================================================
# J. Unassigned volunteer cannot change another volunteer's incident
# ============================================================================
def test_unassigned_volunteer_cannot_modify_status(client: TestClient, db_session):
    """Test J: A volunteer cannot update the status of an incident assigned to another volunteer.

    Verifies HTTP 403 on both IN_PROGRESS and RESOLVED transitions, and verifies
    incident remains ASSIGNED and owned by Volunteer 1 in database.
    """
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    volunteer1_user, volunteer1_headers = create_user_with_role(client, "VOLUNTEER")
    _, volunteer2_headers = create_user_with_role(client, "VOLUNTEER")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    # Volunteer 1 accepts
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer1_headers)

    # Volunteer 2 attempts to change status to IN_PROGRESS
    res1 = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=volunteer2_headers,
    )
    assert res1.status_code == 403
    assert "You do not have an active assignment" in res1.json()["detail"]

    # Volunteer 2 attempts to change status to RESOLVED
    res2 = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "RESOLVED"},
        headers=volunteer2_headers,
    )
    assert res2.status_code == 403
    assert "You do not have an active assignment" in res2.json()["detail"]

    # Verify database state: remains ASSIGNED to Volunteer 1
    db_incident = db_session.query(Incident).filter(Incident.id == uuid.UUID(incident_id)).first()
    assert db_incident.status == IncidentStatus.ASSIGNED

    vol1_rec = (
        db_session.query(Volunteer)
        .filter(Volunteer.user_id == uuid.UUID(volunteer1_user["id"]))
        .first()
    )
    assignments = (
        db_session.query(IncidentAssignment)
        .filter(IncidentAssignment.incident_id == uuid.UUID(incident_id))
        .all()
    )
    assert len(assignments) == 1
    assert assignments[0].volunteer_id == vol1_rec.id
    assert assignments[0].status == AssignmentStatus.ACCEPTED


# ============================================================================
# K. Invalid status transitions are rejected
# ============================================================================
@pytest.mark.parametrize(
    "initial_transition,invalid_target,expected_code",
    [
        (None, "IN_PROGRESS", 403),             # PENDING -> IN_PROGRESS (volunteer has no assignment)
        (None, "RESOLVED", 403),                # PENDING -> RESOLVED (volunteer has no assignment)
        ("ASSIGNED", "RESOLVED", 400),          # ASSIGNED -> RESOLVED (must go through IN_PROGRESS)
        ("IN_PROGRESS", "PENDING", 400),        # IN_PROGRESS -> PENDING (backward transition not allowed)
        ("RESOLVED", "IN_PROGRESS", 400),       # RESOLVED -> IN_PROGRESS (cannot reopen resolved)
        ("RESOLVED", "RESOLVED", 400),          # RESOLVED -> RESOLVED (already in terminal state)
        ("CANCELLED", "IN_PROGRESS", 400),      # CANCELLED -> IN_PROGRESS (cannot transition cancelled)
    ],
)
def test_invalid_status_transitions_rejected(
    client: TestClient,
    db_session,
    initial_transition,
    invalid_target,
    expected_code,
):
    """Test K: Disallowed status transitions return expected error and leave DB state unchanged."""
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, volunteer_headers = create_user_with_role(client, "VOLUNTEER")

    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    if initial_transition == "ASSIGNED":
        client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
    elif initial_transition == "IN_PROGRESS":
        client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
        client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "IN_PROGRESS"},
            headers=volunteer_headers,
        )
    elif initial_transition == "RESOLVED":
        client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
        client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "IN_PROGRESS"},
            headers=volunteer_headers,
        )
        client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "RESOLVED"},
            headers=volunteer_headers,
        )
    elif initial_transition == "CANCELLED":
        # Volunteer accepts then incident is cancelled
        client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
        db_inc = db_session.query(Incident).filter(Incident.id == uuid.UUID(incident_id)).first()
        db_inc.status = IncidentStatus.CANCELLED
        db_session.commit()

    # Try invalid transition
    res = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": invalid_target},
        headers=volunteer_headers,
    )
    assert res.status_code == expected_code

    # Verify database state remains unchanged
    expected_status = initial_transition if initial_transition else "PENDING"
    db_session.expire_all()
    db_incident = db_session.query(Incident).filter(Incident.id == uuid.UUID(incident_id)).first()
    assert db_incident.status.value == expected_status


# ============================================================================
# L. Non-volunteer cannot access volunteer-only endpoints
# ============================================================================
def test_non_volunteer_access_forbidden(client: TestClient):
    """Test L: Citizen user cannot access accept, status update, or assigned/me endpoints."""
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    incident = create_pending_incident(client, citizen_headers)
    incident_id = incident["id"]

    # 1. Citizen cannot accept
    res_accept = client.post(
        f"/api/v1/incidents/{incident_id}/accept",
        headers=citizen_headers,
    )
    assert res_accept.status_code == 403
    assert "Operation not permitted for role 'CITIZEN'" in res_accept.json()["detail"]

    # 2. Citizen cannot update status
    res_status = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=citizen_headers,
    )
    assert res_status.status_code == 403
    assert "Operation not permitted for role 'CITIZEN'" in res_status.json()["detail"]

    # 3. Citizen cannot access /incidents/assigned/me
    res_assigned = client.get(
        "/api/v1/incidents/assigned/me",
        headers=citizen_headers,
    )
    assert res_assigned.status_code == 403
    assert "Operation not permitted for role 'CITIZEN'" in res_assigned.json()["detail"]


# ============================================================================
# Unauthenticated requests rejected with 401
# ============================================================================
def test_unauthenticated_requests_rejected(client: TestClient):
    """Test unauthenticated calls to volunteer endpoints return 401."""
    fake_id = str(uuid.uuid4())

    res1 = client.post(f"/api/v1/incidents/{fake_id}/accept")
    assert res1.status_code == 401

    res2 = client.patch(f"/api/v1/incidents/{fake_id}/status", json={"status": "IN_PROGRESS"})
    assert res2.status_code == 401

    res3 = client.get("/api/v1/incidents/assigned/me")
    assert res3.status_code == 401


# ============================================================================
# Non-existent incident returns 404
# ============================================================================
def test_nonexistent_incident_returns_404(client: TestClient):
    """Test operations on non-existent incident return 404."""
    _, volunteer_headers = create_user_with_role(client, "VOLUNTEER")
    fake_id = str(uuid.uuid4())

    res1 = client.post(f"/api/v1/incidents/{fake_id}/accept", headers=volunteer_headers)
    assert res1.status_code == 404
    assert res1.json()["detail"] == "Incident not found"

    res2 = client.patch(
        f"/api/v1/incidents/{fake_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=volunteer_headers,
    )
    assert res2.status_code == 404
    assert res2.json()["detail"] == "Incident not found"


# ============================================================================
# Volunteer can retrieve their assigned incidents list
# ============================================================================
def test_get_my_assigned_incidents(client: TestClient):
    """Test GET /incidents/assigned/me returns only incidents assigned to the caller."""
    _, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, volunteer1_headers = create_user_with_role(client, "VOLUNTEER")
    _, volunteer2_headers = create_user_with_role(client, "VOLUNTEER")

    incident1 = create_pending_incident(client, citizen_headers)
    incident2 = create_pending_incident(client, citizen_headers)

    # Volunteer 1 accepts incident1
    client.post(f"/api/v1/incidents/{incident1['id']}/accept", headers=volunteer1_headers)

    # Volunteer 2 accepts incident2
    client.post(f"/api/v1/incidents/{incident2['id']}/accept", headers=volunteer2_headers)

    # Check Volunteer 1's list
    res1 = client.get("/api/v1/incidents/assigned/me", headers=volunteer1_headers)
    assert res1.status_code == 200
    ids1 = [item["id"] for item in res1.json()]
    assert incident1["id"] in ids1
    assert incident2["id"] not in ids1

    # Check Volunteer 2's list
    res2 = client.get("/api/v1/incidents/assigned/me", headers=volunteer2_headers)
    assert res2.status_code == 200
    ids2 = [item["id"] for item in res2.json()]
    assert incident2["id"] in ids2
    assert incident1["id"] not in ids2

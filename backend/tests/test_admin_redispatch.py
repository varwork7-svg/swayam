"""Tests for admin volunteer re-dispatch and audit telemetry."""
import uuid
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.audit_log import AdminAuditLog
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType, UserRole
from app.models.incident import Incident
from app.models.user import User
from app.models.volunteer import Volunteer


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


def make_test_user(db, role: UserRole) -> tuple[User, dict]:
    """Create a user in database and return (user, auth_headers)."""
    hex_s = uuid.uuid4().hex[:8]
    user = User(
        id=uuid.uuid4(),
        email=f"{role.value.lower()}_{hex_s}@redispatchtest.org",
        full_name=f"Test {role.value.capitalize()} {hex_s}",
        phone_number=f"+917{uuid.uuid4().int % 1000000000:09d}",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(subject=user.id, role=user.role.value)
    headers = {"Authorization": f"Bearer {token}"}
    return user, headers


def test_admin_redispatch_excludes_previously_contacted(client: TestClient):
    """Verify that re-dispatching finds new volunteers without duplicating previously contacted volunteers."""
    db = SessionLocal()
    admin_user, admin_headers = make_test_user(db, UserRole.ADMIN)

    # Isolated test coordinate in Hyderabad (17.3850, 78.4867)
    base_lat = 17.3850
    base_lon = 78.4867

    # Create 4 volunteers at increasing distances
    volunteers = []
    users = []
    for i in range(1, 5):
        hex_s = uuid.uuid4().hex[:8]
        u = User(
            id=uuid.uuid4(),
            email=f"vol_{hex_s}@hyderabadtest.org",
            full_name=f"Volunteer {hex_s}",
            phone_number=f"+918{uuid.uuid4().int % 1000000000:09d}",
            role=UserRole.VOLUNTEER,
            is_active=True,
        )
        db.add(u)
        db.flush()
        users.append(u)

        v = Volunteer(
            id=uuid.uuid4(),
            user_id=u.id,
            is_available=True,
            current_latitude=Decimal(str(base_lat + (i * 0.01))),
            current_longitude=Decimal(str(base_lon)),
        )
        db.add(v)
        volunteers.append(v)

    # Create an initial incident needing 2 volunteers
    incident = Incident(
        id=uuid.uuid4(),
        title="Admin Redispatch Test Incident",
        description="Testing re-dispatch logic",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.HIGH,
        operational_priority=IncidentSeverity.HIGH,
        status=IncidentStatus.PENDING,
        latitude=Decimal(str(base_lat)),
        longitude=Decimal(str(base_lon)),
        estimated_volunteers_needed=2,
        dispatched_volunteers_count=2,
        volunteer_matching_status="SUCCESS",
        # Pre-populate initial match with the first 2 volunteers
        volunteer_matching_metadata={
            "target_count": 2,
            "matched_count": 2,
            "anonymized_candidates": [
                {"volunteer_id": str(volunteers[0].id), "distance_km": 1.11, "rank": 1},
                {"volunteer_id": str(volunteers[1].id), "distance_km": 2.22, "rank": 2},
            ],
        },
    )
    db.add(incident)
    db.commit()

    try:
        # Trigger re-dispatch via Admin API asking for 2 more volunteers
        redispatch_payload = {
            "additional_count": 2,
            "reason": "Escalation: Fire spreading to adjacent warehouse",
        }
        res = client.post(
            f"/api/v1/admin/incidents/{incident.id}/redispatch-volunteers",
            json=redispatch_payload,
            headers=admin_headers,
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["incident_id"] == str(incident.id)
        assert data["newly_dispatched_count"] == 2
        assert data["total_dispatched_count"] == 4
        assert data["matching_status"] == "SUCCESS"

        # Check metadata history
        history = data["metadata"].get("redispatch_history", [])
        assert len(history) == 1
        assert history[0]["reason"] == "Escalation: Fire spreading to adjacent warehouse"
        assert history[0]["matched_count"] == 2

        # Verify the 2 newly contacted volunteers are volunteers[2] and volunteers[3] (NOT 0 and 1)
        newly_contacted_vids = [c["volunteer_id"] for c in history[0]["candidates"]]
        assert str(volunteers[2].id) in newly_contacted_vids
        assert str(volunteers[3].id) in newly_contacted_vids
        assert str(volunteers[0].id) not in newly_contacted_vids
        assert str(volunteers[1].id) not in newly_contacted_vids

        # Verify AdminAuditLog entry was persisted
        db.expire_all()
        audit_log = (
            db.query(AdminAuditLog)
            .filter(
                AdminAuditLog.target_id == incident.id,
                AdminAuditLog.action == "REDISPATCH_VOLUNTEERS",
            )
            .first()
        )
        assert audit_log is not None
        assert audit_log.admin_id == admin_user.id
        assert audit_log.reason == "Escalation: Fire spreading to adjacent warehouse"
    finally:
        db.query(AdminAuditLog).filter(AdminAuditLog.target_id == incident.id).delete(synchronize_session=False)
        db.delete(incident)
        for v in volunteers:
            db.delete(v)
        for u in users:
            db.delete(u)
        db.delete(admin_user)
        db.commit()
        db.close()


def test_admin_redispatch_authorization_and_validation(client: TestClient):
    """Verify non-admin is forbidden and terminal incidents reject re-dispatch."""
    db = SessionLocal()
    citizen_user, citizen_headers = make_test_user(db, UserRole.CITIZEN)
    admin_user, admin_headers = make_test_user(db, UserRole.ADMIN)

    fake_id = uuid.uuid4()
    # 1. Non-admin forbidden
    forbid_res = client.post(
        f"/api/v1/admin/incidents/{fake_id}/redispatch-volunteers",
        json={"additional_count": 2},
        headers=citizen_headers,
    )
    assert forbid_res.status_code == 403

    # 2. Non-existent incident returns 404 for admin
    not_found_res = client.post(
        f"/api/v1/admin/incidents/{fake_id}/redispatch-volunteers",
        json={"additional_count": 2},
        headers=admin_headers,
    )
    assert not_found_res.status_code == 404

    # 3. Terminal incident returns 409
    resolved_inc = Incident(
        id=uuid.uuid4(),
        title="Resolved Incident",
        status=IncidentStatus.RESOLVED,
        severity=IncidentSeverity.LOW,
        operational_priority=IncidentSeverity.LOW,
        latitude=Decimal("17.3850"),
        longitude=Decimal("78.4867"),
    )
    db.add(resolved_inc)
    db.commit()

    try:
        conflict_res = client.post(
            f"/api/v1/admin/incidents/{resolved_inc.id}/redispatch-volunteers",
            json={"additional_count": 1},
            headers=admin_headers,
        )
        assert conflict_res.status_code == 409
    finally:
        db.delete(resolved_inc)
        db.delete(citizen_user)
        db.delete(admin_user)
        db.commit()
        db.close()

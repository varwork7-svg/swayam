from __future__ import annotations

import uuid
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.device_token import DeviceToken
from app.models.enums import DevicePlatform, NotificationType, UserRole
from app.models.incident import Incident
from app.models.notification import Notification
from app.models.user import User
from app.models.volunteer import Volunteer
from app.services.push_service import (
    MockPushProvider,
    PushErrorType,
    dispatch_push_to_users_task,
    set_push_provider,
)


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Database session fixture."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def push_setup():
    """Set up and tear down mock push provider for tests."""
    mock_provider = MockPushProvider()
    set_push_provider(mock_provider)
    yield mock_provider
    set_push_provider(None)


def create_user_with_token(client: TestClient, role: str = "CITIZEN", token_str: str | None = None) -> tuple[dict, dict, str]:
    """Helper to create a user, register a device token, and return (user_data, headers, token_str)."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"
    reg_role = role if role in ("CITIZEN", "VOLUNTEER") else "CITIZEN"

    reg_payload = {
        "full_name": f"{role.capitalize()} {uuid.uuid4().hex[:4]}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": reg_role,
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()

    if role == "ADMIN":
        with SessionLocal() as db:
            db_user = db.query(User).filter(User.id == uuid.UUID(user_data["id"])).first()
            if db_user:
                db_user.role = UserRole.ADMIN
                db.commit()
                user_data["role"] = "ADMIN"
    elif role == "VOLUNTEER":
        with SessionLocal() as db:
            vol = db.query(Volunteer).filter(Volunteer.user_id == uuid.UUID(user_data["id"])).first()
            if not vol:
                vol = Volunteer(user_id=uuid.UUID(user_data["id"]), is_available=True, current_latitude=19.0760, current_longitude=72.8777)
                db.add(vol)
            else:
                vol.is_available = True
                vol.current_latitude = 19.0760
                vol.current_longitude = 72.8777
            db.commit()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    tok = token_str or f"fcm_token_{uuid.uuid4().hex}"
    dev_res = client.post(
        "/api/v1/notifications/devices",
        json={"token": tok, "platform": "ANDROID"},
        headers=headers,
    )
    assert dev_res.status_code == 200

    return user_data, headers, tok


# ============================================================================
# 1. Incident creation schedules a push for the reporter after commit
# ============================================================================
def test_workflow_incident_creation_dispatches_push(client: TestClient, db_session, push_setup):
    user_data, headers, user_token = create_user_with_token(client, "CITIZEN")
    push_setup.clear()

    payload = {
        "title": "Warehouse Fire",
        "incident_type": "FIRE",
        "latitude": 19.0760,
        "longitude": 72.8777,
    }

    with patch.object(settings, "PUSH_ENABLED", True):
        res = client.post("/api/v1/incidents", json=payload, headers=headers)

    assert res.status_code == 201
    incident_id = res.json()["id"]

    sent = push_setup.get_sent_messages()
    reporter_messages = [
        (tokens, msg) for tokens, msg in sent
        if msg.data.get("incident_id") == incident_id and msg.title == "Incident Reported"
    ]
    assert len(reporter_messages) == 1
    tokens, msg = reporter_messages[0]
    assert tokens == [user_token]
    assert msg.title == "Incident Reported"
    assert "Warehouse Fire" in msg.body
    assert msg.data["event_type"] == "INCIDENT_CREATED"
    assert msg.data["incident_id"] == incident_id

    # Verify Level 1 notification is also created
    notif = (
        db_session.query(Notification)
        .filter(Notification.incident_id == uuid.UUID(incident_id))
        .first()
    )
    assert notif is not None
    assert notif.notification_type == NotificationType.INCIDENT_CREATED


# ============================================================================
# 2. Incident acceptance targets reporter and volunteer without duplicates
# ============================================================================
def test_workflow_incident_acceptance_dispatches_push(client: TestClient, push_setup):
    citizen_data, citizen_headers, citizen_token = create_user_with_token(client, "CITIZEN")
    vol_data, vol_headers, vol_token = create_user_with_token(client, "VOLUNTEER")

    res_create = client.post(
        "/api/v1/incidents",
        json={"title": "Road Accident", "incident_type": "ROAD_ACCIDENT", "latitude": 12.9716, "longitude": 77.5946},
        headers=citizen_headers,
    )
    incident_id = res_create.json()["id"]
    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", True):
        res_accept = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=vol_headers)

    assert res_accept.status_code == 200

    sent = push_setup.get_sent_messages()
    assert len(sent) == 1
    tokens, msg = sent[0]
    assert tokens == [citizen_token]
    assert msg.title == "Volunteer Assigned"
    assert "Road Accident" in msg.body
    assert msg.data["event_type"] == "INCIDENT_ASSIGNED"
    assert msg.data["incident_id"] == incident_id


# ============================================================================
# 3. Status changes target reporter and relevant assigned volunteers
# ============================================================================
def test_workflow_status_change_dispatches_push(client: TestClient, push_setup):
    citizen_data, citizen_headers, citizen_token = create_user_with_token(client, "CITIZEN")
    vol_data, vol_headers, vol_token = create_user_with_token(client, "VOLUNTEER")

    res_create = client.post(
        "/api/v1/incidents",
        json={"title": "Flash Flood", "incident_type": "FLOOD", "latitude": 28.7041, "longitude": 77.1025},
        headers=citizen_headers,
    )
    incident_id = res_create.json()["id"]
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=vol_headers)
    push_setup.clear()

    # Transition ASSIGNED -> IN_PROGRESS
    with patch.object(settings, "PUSH_ENABLED", True):
        res_stat = client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "IN_PROGRESS"},
            headers=vol_headers,
        )

    assert res_stat.status_code == 200

    sent = push_setup.get_sent_messages()
    assert len(sent) == 1
    tokens, msg = sent[0]
    assert set(tokens) == {citizen_token, vol_token}
    assert msg.title == "Incident Status Updated"
    assert "IN_PROGRESS" in msg.body
    assert msg.data["event_type"] == "INCIDENT_STATUS_UPDATED"
    assert msg.data["status"] == "IN_PROGRESS"


# ============================================================================
# 4. Admin status updates use correct recipients
# ============================================================================
def test_workflow_admin_status_update_dispatches_push(client: TestClient, push_setup):
    citizen_data, citizen_headers, citizen_token = create_user_with_token(client, "CITIZEN")
    vol_data, vol_headers, vol_token = create_user_with_token(client, "VOLUNTEER")
    admin_data, admin_headers, _ = create_user_with_token(client, "ADMIN")

    res_create = client.post(
        "/api/v1/incidents",
        json={"title": "Admin Rescue", "incident_type": "OTHER", "latitude": 13.0827, "longitude": 80.2707},
        headers=citizen_headers,
    )
    incident_id = res_create.json()["id"]
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=vol_headers)
    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", True):
        res_admin = client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "RESOLVED"},
            headers=admin_headers,
        )

    assert res_admin.status_code == 200

    sent = push_setup.get_sent_messages()
    assert len(sent) == 1
    tokens, msg = sent[0]
    assert set(tokens) == {citizen_token, vol_token}
    assert msg.data["status"] == "RESOLVED"


# ============================================================================
# 5. No-op updates and rejected operations schedule no push
# ============================================================================
def test_workflow_noop_and_rejected_operations_schedule_no_push(client: TestClient, push_setup):
    citizen_data, citizen_headers, _ = create_user_with_token(client, "CITIZEN")
    vol_data, vol_headers, _ = create_user_with_token(client, "VOLUNTEER")
    admin_data, admin_headers, _ = create_user_with_token(client, "ADMIN")

    res_create = client.post(
        "/api/v1/incidents",
        json={"title": "No-op Test", "incident_type": "FIRE", "latitude": 26.9124, "longitude": 75.7873},
        headers=citizen_headers,
    )
    incident_id = res_create.json()["id"]
    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", True):
        # 1. No-op update: PENDING -> PENDING
        res_noop = client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "PENDING"},
            headers=admin_headers,
        )
        assert res_noop.status_code == 200
        assert len(push_setup.get_sent_messages()) == 0

        # 2. Rejected invalid transition from volunteer
        client.post(f"/api/v1/incidents/{incident_id}/accept", headers=vol_headers)
        push_setup.clear()

        res_invalid = client.patch(
            f"/api/v1/incidents/{incident_id}/status",
            json={"status": "RESOLVED"},  # Invalid: ASSIGNED cannot jump directly to RESOLVED
            headers=vol_headers,
        )
        assert res_invalid.status_code == 400
        assert len(push_setup.get_sent_messages()) == 0


# ============================================================================
# 6. No registered tokens results in safe no-op
# ============================================================================
def test_workflow_no_registered_tokens_safe_noop(client: TestClient, push_setup):
    # Register user WITHOUT device token
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
    reg_res = client.post("/api/v1/auth/register", json={
        "full_name": "No Token User",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": "Password123!",
        "role": "CITIZEN",
    })
    user_id = uuid.UUID(reg_res.json()["id"])
    login_res = client.post("/api/v1/auth/login", json={"identifier": unique_phone, "password": "Password123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", True):
        # 1. Direct task invocation with user lacking device token
        res_task = dispatch_push_to_users_task(
            user_ids=[user_id],
            title="Direct Notification",
            body="No token registered",
            data={"test": "none"},
        )
        assert res_task.success is True
        assert res_task.targeted_count == 0
        assert res_task.sent_count == 0

        # 2. Incident creation does not dispatch a confirmation push to this tokenless reporter
        res = client.post(
            "/api/v1/incidents",
            json={"title": "No Token Report", "incident_type": "OTHER", "latitude": 20.0, "longitude": 73.0},
            headers=headers,
        )

    assert res.status_code == 201
    incident_id = res.json()["id"]
    reporter_messages = [
        m for m in push_setup.get_sent_messages()
        if m[1].data.get("incident_id") == incident_id and m[1].title == "Incident Reported"
    ]
    assert len(reporter_messages) == 0


# ============================================================================
# 7. PUSH_ENABLED=False prevents delivery
# ============================================================================
def test_workflow_push_disabled_by_default_prevents_delivery(client: TestClient, push_setup):
    _, headers, _ = create_user_with_token(client, "CITIZEN")
    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", False):
        assert settings.PUSH_ENABLED is False

        res = client.post(
            "/api/v1/incidents",
            json={"title": "Disabled Push Report", "incident_type": "OTHER", "latitude": 20.0, "longitude": 73.0},
            headers=headers,
        )
        assert res.status_code == 201
        assert len(push_setup.get_sent_messages()) == 0


# ============================================================================
# 8. Provider failure does not affect committed workflow result
# ============================================================================
def test_workflow_provider_failure_does_not_affect_workflow(client: TestClient, db_session):
    _, headers, _ = create_user_with_token(client, "CITIZEN")

    failing_provider = MockPushProvider(
        simulate_failure=True,
        simulated_error_type=PushErrorType.TEMPORARY_FAILURE,
        simulated_error_message="Upstream push provider outage",
    )
    set_push_provider(failing_provider)

    with patch.object(settings, "PUSH_ENABLED", True):
        res = client.post(
            "/api/v1/incidents",
            json={"title": "Resilient Report", "incident_type": "FIRE", "latitude": 15.0, "longitude": 75.0},
            headers=headers,
        )

    # API response succeeds completely with 201 Created
    assert res.status_code == 201
    incident_id = uuid.UUID(res.json()["id"])

    # Incident data committed in DB
    db_incident = db_session.query(Incident).filter(Incident.id == incident_id).first()
    assert db_incident is not None

    # Level 1 notification committed in DB
    db_notif = db_session.query(Notification).filter(Notification.incident_id == incident_id).first()
    assert db_notif is not None


# ============================================================================
# 9. Invalid-token cleanup deletes only explicitly invalid tokens
# ============================================================================
def test_workflow_invalid_token_cleanup_deletes_only_invalid_tokens(client: TestClient, db_session):
    user_a_data, _, bad_token = create_user_with_token(client, "CITIZEN", token_str=f"bad_tok_{uuid.uuid4().hex}")
    user_b_data, _, good_token = create_user_with_token(client, "CITIZEN", token_str=f"good_tok_{uuid.uuid4().hex}")
    user_a_id = uuid.UUID(user_a_data["id"])
    user_b_id = uuid.UUID(user_b_data["id"])

    # Configure provider to report bad_token as invalid
    cleanup_provider = MockPushProvider(simulated_invalid_tokens={bad_token})
    set_push_provider(cleanup_provider)

    with patch.object(settings, "PUSH_ENABLED", True):
        res = dispatch_push_to_users_task(
            user_ids=[user_a_id, user_b_id],
            title="Clean Up Alert",
            body="Checking token cleanup",
            data={"test": "1"},
        )

    assert res.success is False
    assert bad_token in res.invalid_tokens

    # Verify bad_token was purged from database
    db_session.expire_all()
    assert db_session.query(DeviceToken).filter(DeviceToken.token == bad_token).first() is None

    # Verify good_token remains in database
    assert db_session.query(DeviceToken).filter(DeviceToken.token == good_token).first() is not None


# ============================================================================
# 10. Temporary network failure does not delete tokens
# ============================================================================
def test_workflow_temporary_failure_does_not_delete_tokens(client: TestClient, db_session):
    user_data, _, token_str = create_user_with_token(client, "CITIZEN")
    user_id = uuid.UUID(user_data["id"])

    failing_provider = MockPushProvider(
        simulate_failure=True,
        simulated_error_type=PushErrorType.TEMPORARY_FAILURE,
    )
    set_push_provider(failing_provider)

    with patch.object(settings, "PUSH_ENABLED", True):
        res = dispatch_push_to_users_task(
            user_ids=[user_id],
            title="Transient",
            body="Retry later",
            data={},
        )

    assert res.success is False
    assert res.error_type == PushErrorType.TEMPORARY_FAILURE

    # Verify token is NOT deleted
    db_session.expire_all()
    assert db_session.query(DeviceToken).filter(DeviceToken.token == token_str).first() is not None


# ============================================================================
# 11. SOS Alert dispatches push to reporter and available volunteers
# ============================================================================
def test_workflow_sos_dispatches_push_to_reporter_and_volunteers(client: TestClient, db_session, push_setup):
    citizen_data, citizen_headers, citizen_token = create_user_with_token(client, "CITIZEN")
    vol_data, vol_headers, vol_token = create_user_with_token(client, "VOLUNTEER")
    # Position volunteer at Delhi location
    with SessionLocal() as db:
        v = db.query(Volunteer).filter(Volunteer.user_id == uuid.UUID(vol_data["id"])).first()
        v.current_latitude = 28.6139
        v.current_longitude = 77.2090
        db.commit()
    push_setup.clear()

    sos_payload = {
        "latitude": 28.6139,
        "longitude": 77.2090,
    }

    with patch.object(settings, "PUSH_ENABLED", True):
        res = client.post("/api/v1/incidents/sos", json=sos_payload, headers=citizen_headers)

    assert res.status_code == 201
    sos_id = res.json()["id"]

    # Verify push messages: reporter confirmation + volunteer broadcast
    sent = push_setup.get_sent_messages()
    assert len(sent) == 2

    # First message: Reporter confirmation
    reporter_tokens, reporter_msg = sent[0]
    assert reporter_tokens == [citizen_token]
    assert reporter_msg.title == "SOS Alert Sent"
    assert reporter_msg.body == "Your SOS alert has been created. Emergency notifications are being dispatched."
    assert reporter_msg.data["event_type"] == "SOS_ALERT"
    assert reporter_msg.data["incident_id"] == sos_id

    # Second message: Volunteer emergency broadcast
    vol_tokens, vol_msg = sent[1]
    assert vol_token in vol_tokens
    assert vol_msg.title == "EMERGENCY SOS ALERT"
    assert vol_msg.data["event_type"] == "SOS_ALERT"
    assert vol_msg.data["incident_id"] == sos_id


# ============================================================================
# 12. New incident broadcasts to available volunteers and filters out unavailable
# ============================================================================
def test_workflow_incident_broadcasts_only_to_available_volunteers(client: TestClient, db_session, push_setup):
    citizen_data, citizen_headers, citizen_token = create_user_with_token(client, "CITIZEN")
    vol_avail_data, _, vol_avail_token = create_user_with_token(client, "VOLUNTEER")
    vol_unavail_data, _, vol_unavail_token = create_user_with_token(client, "VOLUNTEER")

    # Set vol_unavail to is_available=False and assign unique coordinates to both volunteers
    avail_vol = db_session.query(Volunteer).filter(Volunteer.user_id == uuid.UUID(vol_avail_data["id"])).first()
    assert avail_vol is not None
    avail_vol.current_latitude = 26.9124
    avail_vol.current_longitude = 75.7873

    unavail_vol = db_session.query(Volunteer).filter(Volunteer.user_id == uuid.UUID(vol_unavail_data["id"])).first()
    assert unavail_vol is not None
    unavail_vol.is_available = False
    unavail_vol.current_latitude = 26.9124
    unavail_vol.current_longitude = 75.7873
    db_session.commit()

    push_setup.clear()

    incident_payload = {
        "title": "Apartment Fire",
        "incident_type": "FIRE",
        "latitude": 26.9124,
        "longitude": 75.7873,
    }

    with patch.object(settings, "PUSH_ENABLED", True):
        res = client.post("/api/v1/incidents", json=incident_payload, headers=citizen_headers)

    assert res.status_code == 201
    incident_id = res.json()["id"]

    sent = push_setup.get_sent_messages()
    assert len(sent) == 2

    # Message 1: Reporter
    assert sent[0][0] == [citizen_token]
    assert sent[0][1].data["event_type"] == "INCIDENT_CREATED"

    # Message 2: Broadcast to volunteers
    broadcast_tokens, broadcast_msg = sent[1]
    assert vol_avail_token in broadcast_tokens
    assert vol_unavail_token not in broadcast_tokens
    assert broadcast_msg.title == "New Emergency Incident"
    assert broadcast_msg.data["event_type"] == "INCIDENT_CREATED"


# ============================================================================
# 13. Inactive user device tokens are safely excluded from push dispatch
# ============================================================================
def test_workflow_inactive_user_tokens_are_not_targeted(client: TestClient, db_session, push_setup):
    user_data, _, token = create_user_with_token(client, "CITIZEN")
    user_id = uuid.UUID(user_data["id"])

    # Mark user as inactive in DB
    user = db_session.query(User).filter(User.id == user_id).first()
    assert user is not None
    user.is_active = False
    db_session.commit()

    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", True):
        res = dispatch_push_to_users_task(
            user_ids=[user_id],
            title="Notification for inactive user",
            body="Should not receive",
            data={"event_type": "TEST"},
        )

    # Dispatched zero tokens because user is inactive
    assert res.targeted_count == 0
    assert len(push_setup.get_sent_messages()) == 0


# ============================================================================
# 14. Duplicate user IDs and tokens are deduplicated safely
# ============================================================================
def test_workflow_duplicate_dispatch_deduplication(client: TestClient, db_session, push_setup):
    user_data, _, token = create_user_with_token(client, "CITIZEN")
    user_id = uuid.UUID(user_data["id"])

    push_setup.clear()

    with patch.object(settings, "PUSH_ENABLED", True):
        # Pass identical user_id multiple times
        res = dispatch_push_to_users_task(
            user_ids=[user_id, user_id, user_id],
            title="Deduplication Test",
            body="Only one message per device",
            data={"test": "dedup"},
        )

    assert res.success is True
    assert res.targeted_count == 1
    assert res.sent_count == 1
    assert len(push_setup.get_sent_messages()) == 1
    assert push_setup.get_sent_messages()[0][0] == [token]


# ============================================================================
# 15. Push provider failure on SOS does not roll back saved SOS incident
# ============================================================================
def test_workflow_sos_provider_failure_does_not_affect_sos_commit(client: TestClient, db_session):
    citizen_data, citizen_headers, _ = create_user_with_token(client, "CITIZEN")

    failing_provider = MockPushProvider(
        simulate_failure=True,
        simulated_error_type=PushErrorType.TEMPORARY_FAILURE,
        simulated_error_message="Push gateway unavailable",
    )
    set_push_provider(failing_provider)

    sos_payload = {
        "latitude": 22.5726,
        "longitude": 88.3639,
    }

    with patch.object(settings, "PUSH_ENABLED", True):
        res = client.post("/api/v1/incidents/sos", json=sos_payload, headers=citizen_headers)

    # Database commit succeeded; API returns 201 Created
    assert res.status_code == 201
    sos_id = uuid.UUID(res.json()["id"])

    # Verify SOS incident and Level 1 in-database notification exist in DB
    db_incident = db_session.query(Incident).filter(Incident.id == sos_id).first()
    assert db_incident is not None
    assert db_incident.title == "SOS Alert"

    db_notif = db_session.query(Notification).filter(Notification.incident_id == sos_id).first()
    assert db_notif is not None
    assert db_notif.notification_type == NotificationType.SOS_ALERT

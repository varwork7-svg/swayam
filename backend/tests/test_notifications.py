from __future__ import annotations

import uuid
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType, NotificationType, UserRole
from app.models.incident import Incident
from app.models.notification import Notification
from app.schemas.notification import NotificationResponse
from app.services.notification_service import (
    create_notification,
    get_unread_count,
    get_user_notifications,
    mark_all_notifications_as_read,
    mark_notification_as_read,
)


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Database session fixture for managing records in tests."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_test_user(client: TestClient) -> tuple[dict, dict]:
    """Helper to register and login a citizen user, returning (user_data, auth_headers)."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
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


def create_user_with_role(client: TestClient, role: str) -> tuple[dict, dict]:
    """Helper to register and login a user with the specified role."""
    unique_phone = f"+9197{uuid.uuid4().hex[:8]}"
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
    assert reg_res.status_code == 201, f"Failed to register user: {reg_res.text}"
    user_data = reg_res.json()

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
    assert login_res.status_code == 200, f"Failed to login: {login_res.text}"
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers



def create_test_incident(db, reporter_id: uuid.UUID) -> Incident:
    """Helper to persist a test incident directly."""
    incident = Incident(
        title="Test Incident",
        description="Test incident for notification testing",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.HIGH,
        status=IncidentStatus.PENDING,
        latitude=Decimal("23.0225"),
        longitude=Decimal("72.5714"),
        reporter_id=reporter_id,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


# ============================================================================
# TEST 1: create_notification creates notification with expected fields
# ============================================================================
def test_create_notification_creates_expected_fields(client: TestClient, db_session):
    """TEST 1: create_notification creates a notification with expected attributes.

    Verifies user_id, incident_id, notification_type, title, message, is_read=False,
    and auto-populated ID and created_at.
    """
    user_data, _ = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])
    incident = create_test_incident(db_session, user_id)

    notification = create_notification(
        db_session,
        user_id=user_id,
        incident_id=incident.id,
        notification_type=NotificationType.INCIDENT_CREATED,
        title="Incident Created",
        message="Your incident report has been registered successfully.",
    )

    assert notification is not None
    assert notification.id is not None
    assert notification.user_id == user_id
    assert notification.incident_id == incident.id
    assert notification.notification_type == NotificationType.INCIDENT_CREATED
    assert notification.title == "Incident Created"
    assert notification.message == "Your incident report has been registered successfully."
    assert notification.is_read is False
    assert notification.created_at is not None

    # Persist and clean up
    db_session.commit()


# ============================================================================
# TEST 2: create_notification does NOT commit the transaction itself
# ============================================================================
def test_create_notification_does_not_commit(client: TestClient, db_session):
    """TEST 2: create_notification flushes but does NOT commit the transaction.

    Verifies that calling db.rollback() discards the notification from the database,
    proving that create_notification left transaction control to the caller.
    """
    user_data, _ = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    notification = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_ASSIGNED,
        title="Uncommitted Notification",
        message="This should be discarded by rollback.",
    )
    notif_id = notification.id
    assert notif_id is not None

    # Rollback without committing
    db_session.rollback()

    # Query in a fresh session to confirm the row was not committed
    fresh_session = SessionLocal()
    try:
        found = fresh_session.query(Notification).filter(Notification.id == notif_id).first()
        assert found is None, "Notification must not be committed by create_notification"
    finally:
        fresh_session.close()


# ============================================================================
# TEST 3: Existing SOS notification behavior passes after refactoring
# ============================================================================
def test_sos_notification_refactored_behavior(client: TestClient, db_session):
    """TEST 3: Existing SOS endpoint creates Notification via the refactored service.

    Verifies NotificationType.SOS_ALERT, title, message, recipient user_id,
    and is_read=False are preserved identically.
    """
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    sos_res = client.post(
        "/api/v1/incidents/sos",
        json={"latitude": 19.0760, "longitude": 72.8777},
        headers=headers,
    )
    assert sos_res.status_code == 201
    sos_data = sos_res.json()
    incident_id = uuid.UUID(sos_data["id"])

    # Verify notification created in database
    notification = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.user_id == user_id,
        )
        .first()
    )
    assert notification is not None
    assert notification.notification_type == NotificationType.SOS_ALERT
    assert notification.title == "SOS Alert Sent"
    assert "SOS alert has been created" in notification.message
    assert notification.is_read is False


# ============================================================================
# Helpers: get_user_notifications & get_unread_count
# ============================================================================
def test_notification_query_and_read_helpers(client: TestClient, db_session):
    """Test helper functions: get_user_notifications, get_unread_count, mark_read."""
    user_data, _ = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    # Create 3 notifications
    n1 = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_CREATED,
        title="Notice 1",
        message="Message 1",
    )
    n2 = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_ASSIGNED,
        title="Notice 2",
        message="Message 2",
    )
    n3 = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_STATUS_UPDATED,
        title="Notice 3",
        message="Message 3",
    )
    db_session.commit()

    # Verify unread count is 3
    assert get_unread_count(db_session, user_id=user_id) == 3

    # Verify user notifications list returns all 3
    items = get_user_notifications(db_session, user_id=user_id)
    assert len(items) == 3

    # Mark single notification as read
    updated = mark_notification_as_read(db_session, notification_id=n1.id, user_id=user_id)
    assert updated is not None
    assert updated.is_read is True
    db_session.commit()

    assert get_unread_count(db_session, user_id=user_id) == 2

    # Query unread only
    unread_items = get_user_notifications(db_session, user_id=user_id, unread_only=True)
    assert len(unread_items) == 2
    assert n1.id not in [x.id for x in unread_items]

    # Mark all remaining as read
    count = mark_all_notifications_as_read(db_session, user_id=user_id)
    assert count == 2
    db_session.commit()

    assert get_unread_count(db_session, user_id=user_id) == 0


# ============================================================================
# Schema: NotificationResponse serialization
# ============================================================================
def test_notification_response_schema(client: TestClient, db_session):
    """Test NotificationResponse schema validates and serializes correctly."""
    user_data, _ = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    notification = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_CREATED,
        title="Schema Test",
        message="Schema validation check",
    )
    db_session.commit()

    response_data = NotificationResponse.model_validate(notification)
    assert response_data.id == notification.id
    assert response_data.incident_id is None
    assert response_data.notification_type == NotificationType.INCIDENT_CREATED
    assert response_data.title == "Schema Test"
    assert response_data.message == "Schema validation check"
    assert response_data.is_read is False
    assert response_data.created_at == notification.created_at


# ============================================================================
# ENDPOINT TESTS (Iteration 2)
# ============================================================================

def test_list_notifications_authenticated(client: TestClient, db_session):
    """Test GET /api/v1/notifications returns authenticated user's notifications newest first."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    # Create 2 notifications
    n1 = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_CREATED,
        title="Notice 1",
        message="Message 1",
    )
    n2 = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_ASSIGNED,
        title="Notice 2",
        message="Message 2",
    )
    db_session.commit()

    response = client.get("/api/v1/notifications", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 2

    # Check newest first (n2 before n1)
    assert data[0]["id"] == str(n2.id)
    assert data[0]["title"] == "Notice 2"
    assert data[0]["notification_type"] == "INCIDENT_ASSIGNED"
    assert data[0]["is_read"] is False

    assert data[1]["id"] == str(n1.id)
    assert data[1]["title"] == "Notice 1"
    assert data[1]["notification_type"] == "INCIDENT_CREATED"
    assert data[1]["is_read"] is False


def test_list_notifications_pagination_and_unread_filter(client: TestClient, db_session):
    """Test pagination (limit, offset) and unread_only filtering on GET /api/v1/notifications."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    # Create 3 notifications
    for i in range(3):
        create_notification(
            db_session,
            user_id=user_id,
            notification_type=NotificationType.INCIDENT_CREATED,
            title=f"Notification {i}",
            message=f"Body {i}",
        )
    db_session.commit()

    # Mark the first one created as read
    all_notifs = get_user_notifications(db_session, user_id=user_id)
    mark_notification_as_read(db_session, notification_id=all_notifs[-1].id, user_id=user_id)
    db_session.commit()

    # Limit = 1
    res_limit = client.get("/api/v1/notifications?limit=1", headers=headers)
    assert res_limit.status_code == 200
    assert len(res_limit.json()) == 1

    # Limit = 1, Offset = 1
    res_offset = client.get("/api/v1/notifications?limit=1&offset=1", headers=headers)
    assert res_offset.status_code == 200
    assert len(res_offset.json()) == 1
    assert res_offset.json()[0]["id"] != res_limit.json()[0]["id"]

    # Filter unread_only = True
    res_unread = client.get("/api/v1/notifications?unread_only=true", headers=headers)
    assert res_unread.status_code == 200
    unread_data = res_unread.json()
    assert len(unread_data) == 2
    for item in unread_data:
        assert item["is_read"] is False

    # Validation: limit out of bounds (le=100, ge=1)
    res_invalid_limit = client.get("/api/v1/notifications?limit=0", headers=headers)
    assert res_invalid_limit.status_code == 422

    res_limit_high = client.get("/api/v1/notifications?limit=101", headers=headers)
    assert res_limit_high.status_code == 422

    # Validation: offset out of bounds (ge=0)
    res_invalid_offset = client.get("/api/v1/notifications?offset=-1", headers=headers)
    assert res_invalid_offset.status_code == 422


def test_get_unread_notification_count_endpoint(client: TestClient, db_session):
    """Test GET /api/v1/notifications/unread-count returns accurate count for caller."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    # Initially 0
    res_empty = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert res_empty.status_code == 200
    assert res_empty.json() == {"unread_count": 0}

    # Add 3 notifications
    for i in range(3):
        create_notification(
            db_session,
            user_id=user_id,
            notification_type=NotificationType.INCIDENT_CREATED,
            title=f"Count Notice {i}",
            message=f"Body {i}",
        )
    db_session.commit()

    res_count = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert res_count.status_code == 200
    assert res_count.json() == {"unread_count": 3}


def test_mark_single_notification_as_read_endpoint(client: TestClient, db_session):
    """Test PATCH /api/v1/notifications/{notification_id}/read marks notification as read."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    notif = create_notification(
        db_session,
        user_id=user_id,
        notification_type=NotificationType.INCIDENT_ASSIGNED,
        title="Mark Read Test",
        message="Testing mark as read",
    )
    db_session.commit()

    res = client.patch(f"/api/v1/notifications/{notif.id}/read", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == str(notif.id)
    assert data["is_read"] is True

    # Verify persisted in database
    db_session.expire_all()
    reloaded = db_session.query(Notification).filter(Notification.id == notif.id).first()
    assert reloaded.is_read is True

    # Idempotent: marking again still returns 200
    res_again = client.patch(f"/api/v1/notifications/{notif.id}/read", headers=headers)
    assert res_again.status_code == 200
    assert res_again.json()["is_read"] is True


def test_mark_all_notifications_as_read_endpoint(client: TestClient, db_session):
    """Test PATCH /api/v1/notifications/read-all marks all unread notifications as read."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    # Create 3 unread
    for i in range(3):
        create_notification(
            db_session,
            user_id=user_id,
            notification_type=NotificationType.INCIDENT_CREATED,
            title=f"All Read {i}",
            message=f"Body {i}",
        )
    db_session.commit()

    res = client.patch("/api/v1/notifications/read-all", headers=headers)
    assert res.status_code == 200
    assert res.json() == {"updated_count": 3}

    # Verify unread count is now 0
    res_count = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert res_count.json() == {"unread_count": 0}

    # Calling again returns updated_count = 0
    res_repeat = client.patch("/api/v1/notifications/read-all", headers=headers)
    assert res_repeat.status_code == 200
    assert res_repeat.json() == {"updated_count": 0}


def test_notifications_unauthenticated_rejected(client: TestClient):
    """Test all notification endpoints reject unauthenticated requests with 401."""
    fake_uuid = str(uuid.uuid4())

    res1 = client.get("/api/v1/notifications")
    assert res1.status_code == 401

    res2 = client.get("/api/v1/notifications/unread-count")
    assert res2.status_code == 401

    res3 = client.patch("/api/v1/notifications/read-all")
    assert res3.status_code == 401

    res4 = client.patch(f"/api/v1/notifications/{fake_uuid}/read")
    assert res4.status_code == 401


def test_user_isolation_cannot_access_other_users_notifications(client: TestClient, db_session):
    """Test that users cannot view, count, or mark another user's notifications."""
    user_a_data, headers_a = create_test_user(client)
    user_b_data, headers_b = create_test_user(client)
    user_b_id = uuid.UUID(user_b_data["id"])

    # Create notification strictly for User B
    notif_b = create_notification(
        db_session,
        user_id=user_b_id,
        notification_type=NotificationType.INCIDENT_CREATED,
        title="User B Secret Notification",
        message="Confidential emergency notice",
    )
    db_session.commit()

    # User A lists notifications -> does NOT see User B's notification
    res_list_a = client.get("/api/v1/notifications", headers=headers_a)
    assert res_list_a.status_code == 200
    a_ids = [item["id"] for item in res_list_a.json()]
    assert str(notif_b.id) not in a_ids

    # User A checks unread count -> 0 (does not include User B's)
    res_count_a = client.get("/api/v1/notifications/unread-count", headers=headers_a)
    assert res_count_a.status_code == 200
    assert res_count_a.json() == {"unread_count": 0}

    # User A attempts to mark User B's notification as read -> 404 Not Found
    res_mark_a = client.patch(f"/api/v1/notifications/{notif_b.id}/read", headers=headers_a)
    assert res_mark_a.status_code == 404
    assert res_mark_a.json()["detail"] == "Notification not found"

    # Verify User B's notification is still unread in DB
    db_session.expire_all()
    check_notif = db_session.query(Notification).filter(Notification.id == notif_b.id).first()
    assert check_notif.is_read is False

    # User A calls read-all -> marks 0, User B's notification remains unread
    res_read_all_a = client.patch("/api/v1/notifications/read-all", headers=headers_a)
    assert res_read_all_a.status_code == 200
    assert res_read_all_a.json() == {"updated_count": 0}

    db_session.expire_all()
    check_notif2 = db_session.query(Notification).filter(Notification.id == notif_b.id).first()
    assert check_notif2.is_read is False


def test_mark_notification_missing_id_returns_404(client: TestClient):
    """Test PATCH /api/v1/notifications/{notification_id}/read with non-existent UUID returns 404."""
    _, headers = create_test_user(client)
    random_id = str(uuid.uuid4())

    res = client.patch(f"/api/v1/notifications/{random_id}/read", headers=headers)
    assert res.status_code == 404
    assert res.json()["detail"] == "Notification not found"


def test_invalid_uuid_returns_422(client: TestClient):
    """Test invalid UUID in path parameter returns 422 Unprocessable Entity."""
    _, headers = create_test_user(client)

    res = client.patch("/api/v1/notifications/not-a-valid-uuid/read", headers=headers)
    assert res.status_code == 422


# ============================================================================
# WORKFLOW INTEGRATION TESTS (Iteration 11.4)
# ============================================================================

def test_workflow_incident_creation_creates_notification(client: TestClient, db_session):
    """1. Creating an incident creates exactly one INCIDENT_CREATED notification for its reporter."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    payload = {
        "title": "Fire Emergency",
        "description": "Building fire reported",
        "incident_type": "FIRE",
        "severity": "HIGH",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "address": "456 City Center",
    }
    res = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert res.status_code == 201
    incident_id = uuid.UUID(res.json()["id"])

    notifs = (
        db_session.query(Notification)
        .filter(Notification.incident_id == incident_id)
        .all()
    )
    assert len(notifs) == 1
    n = notifs[0]
    assert n.user_id == user_id
    assert n.notification_type == NotificationType.INCIDENT_CREATED
    assert n.title == "Incident Reported"
    assert "Fire Emergency" in n.message
    assert n.is_read is False


def test_workflow_incident_acceptance_creates_notifications(client: TestClient, db_session):
    """2. Accepting an incident creates INCIDENT_ASSIGNED notifications for reporter and volunteer."""
    citizen_data, citizen_headers = create_user_with_role(client, "CITIZEN")
    volunteer_data, volunteer_headers = create_user_with_role(client, "VOLUNTEER")
    citizen_id = uuid.UUID(citizen_data["id"])
    volunteer_id = uuid.UUID(volunteer_data["id"])

    payload = {
        "title": "Road Accident",
        "incident_type": "ROAD_ACCIDENT",
        "latitude": 19.0760,
        "longitude": 72.8777,
    }
    create_res = client.post("/api/v1/incidents", json=payload, headers=citizen_headers)
    assert create_res.status_code == 201
    incident_id = uuid.UUID(create_res.json()["id"])

    accept_res = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)
    assert accept_res.status_code == 200

    assign_notifs = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_ASSIGNED,
        )
        .all()
    )
    assert len(assign_notifs) == 2

    reporter_notif = next((n for n in assign_notifs if n.user_id == citizen_id), None)
    volunteer_notif = next((n for n in assign_notifs if n.user_id == volunteer_id), None)

    assert reporter_notif is not None
    assert reporter_notif.title == "Volunteer Assigned"
    assert "Road Accident" in reporter_notif.message
    assert reporter_notif.is_read is False

    assert volunteer_notif is not None
    assert volunteer_notif.title == "Incident Assignment Accepted"
    assert "Road Accident" in volunteer_notif.message
    assert volunteer_notif.is_read is False


def test_workflow_rejected_or_duplicate_acceptance_creates_no_extra_notifications(client: TestClient, db_session):
    """3. A rejected or duplicate acceptance creates no additional notifications."""
    citizen_data, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, volunteer1_headers = create_user_with_role(client, "VOLUNTEER")
    _, volunteer2_headers = create_user_with_role(client, "VOLUNTEER")

    create_res = client.post(
        "/api/v1/incidents",
        json={"title": "Flooding", "incident_type": "FLOOD", "latitude": 12.9716, "longitude": 77.5946},
        headers=citizen_headers,
    )
    assert create_res.status_code == 201
    incident_id = uuid.UUID(create_res.json()["id"])

    res1 = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer1_headers)
    assert res1.status_code == 200

    initial_assigned_count = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_ASSIGNED,
        )
        .count()
    )
    assert initial_assigned_count == 2

    res_dup = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer1_headers)
    assert res_dup.status_code == 409

    res_other = client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer2_headers)
    assert res_other.status_code == 409

    post_count = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_ASSIGNED,
        )
        .count()
    )
    assert post_count == 2


def test_workflow_volunteer_status_transitions_create_notifications(client: TestClient, db_session):
    """4. A valid volunteer status transition creates INCIDENT_STATUS_UPDATED notifications for reporter & volunteer."""
    citizen_data, citizen_headers = create_user_with_role(client, "CITIZEN")
    volunteer_data, volunteer_headers = create_user_with_role(client, "VOLUNTEER")
    citizen_id = uuid.UUID(citizen_data["id"])
    volunteer_id = uuid.UUID(volunteer_data["id"])

    create_res = client.post(
        "/api/v1/incidents",
        json={"title": "Collapse", "incident_type": "BUILDING_COLLAPSE", "latitude": 28.7041, "longitude": 77.1025},
        headers=citizen_headers,
    )
    incident_id = uuid.UUID(create_res.json()["id"])
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)

    # Transition 1: ASSIGNED -> IN_PROGRESS
    res_in_prog = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=volunteer_headers,
    )
    assert res_in_prog.status_code == 200

    notifs_prog = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_STATUS_UPDATED,
        )
        .all()
    )
    assert len(notifs_prog) == 2
    user_ids_prog = {n.user_id for n in notifs_prog}
    assert citizen_id in user_ids_prog
    assert volunteer_id in user_ids_prog
    for n in notifs_prog:
        assert "IN_PROGRESS" in n.message
        assert n.is_read is False

    # Transition 2: IN_PROGRESS -> RESOLVED
    res_resolved = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "RESOLVED"},
        headers=volunteer_headers,
    )
    assert res_resolved.status_code == 200

    notifs_resolved = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_STATUS_UPDATED,
        )
        .all()
    )
    assert len(notifs_resolved) == 4


def test_workflow_admin_status_update_creates_notifications(client: TestClient, db_session):
    """5. An admin status update notifies the reporter and relevant assigned volunteer(s)."""
    citizen_data, citizen_headers = create_user_with_role(client, "CITIZEN")
    volunteer_data, volunteer_headers = create_user_with_role(client, "VOLUNTEER")
    _, admin_headers = create_user_with_role(client, "ADMIN")
    citizen_id = uuid.UUID(citizen_data["id"])
    volunteer_id = uuid.UUID(volunteer_data["id"])

    create_res = client.post(
        "/api/v1/incidents",
        json={"title": "Admin Test Incident", "incident_type": "OTHER", "latitude": 13.0827, "longitude": 80.2707},
        headers=citizen_headers,
    )
    incident_id = uuid.UUID(create_res.json()["id"])
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer_headers)

    res_admin = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "RESOLVED"},
        headers=admin_headers,
    )
    assert res_admin.status_code == 200

    notifs = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_STATUS_UPDATED,
        )
        .all()
    )
    assert len(notifs) == 2
    notified_users = {n.user_id for n in notifs}
    assert citizen_id in notified_users
    assert volunteer_id in notified_users
    for n in notifs:
        assert "RESOLVED" in n.message


def test_workflow_rejected_status_transition_creates_no_notifications(client: TestClient, db_session):
    """6. A rejected status transition creates no notifications."""
    citizen_data, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, volunteer1_headers = create_user_with_role(client, "VOLUNTEER")
    _, volunteer2_headers = create_user_with_role(client, "VOLUNTEER")

    create_res = client.post(
        "/api/v1/incidents",
        json={"title": "Reject Test", "incident_type": "FIRE", "latitude": 22.5726, "longitude": 88.3639},
        headers=citizen_headers,
    )
    incident_id = uuid.UUID(create_res.json()["id"])
    client.post(f"/api/v1/incidents/{incident_id}/accept", headers=volunteer1_headers)

    res_invalid = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "RESOLVED"},
        headers=volunteer1_headers,
    )
    assert res_invalid.status_code == 400

    res_unauth = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=volunteer2_headers,
    )
    assert res_unauth.status_code == 403

    count = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_STATUS_UPDATED,
        )
        .count()
    )
    assert count == 0


def test_workflow_noop_status_update_creates_no_notifications(client: TestClient, db_session):
    """7. A no-op status update creates no duplicate notification."""
    citizen_data, citizen_headers = create_user_with_role(client, "CITIZEN")
    _, admin_headers = create_user_with_role(client, "ADMIN")

    create_res = client.post(
        "/api/v1/incidents",
        json={"title": "No-op Test", "incident_type": "OTHER", "latitude": 26.9124, "longitude": 75.7873},
        headers=citizen_headers,
    )
    incident_id = uuid.UUID(create_res.json()["id"])

    res_noop = client.patch(
        f"/api/v1/incidents/{incident_id}/status",
        json={"status": "PENDING"},
        headers=admin_headers,
    )
    assert res_noop.status_code == 200

    count = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.notification_type == NotificationType.INCIDENT_STATUS_UPDATED,
        )
        .count()
    )
    assert count == 0


def test_workflow_existing_sos_notification_unchanged(client: TestClient, db_session):
    """8. Existing SOS notification behavior remains unchanged."""
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    res = client.post(
        "/api/v1/incidents/sos",
        json={"latitude": 17.3850, "longitude": 78.4867},
        headers=headers,
    )
    assert res.status_code == 201
    incident_id = uuid.UUID(res.json()["id"])

    notifs = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == incident_id,
            Notification.user_id == user_id,
            Notification.notification_type == NotificationType.SOS_ALERT,
        )
        .all()
    )
    assert len(notifs) == 1
    assert notifs[0].title == "SOS Alert Sent"
    assert "SOS alert has been created" in notifs[0].message
    assert notifs[0].is_read is False



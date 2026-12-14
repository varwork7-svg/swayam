from __future__ import annotations

import random
import uuid
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.enums import NotificationType, UserRole
from app.models.incident import Incident
from app.models.notification import Notification
from app.models.user import EmergencyContact, User
from app.models.volunteer import Volunteer
from app.services.push_service import (
    MockPushProvider,
    get_emergency_contact_user_ids,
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


def create_user_with_token(client: TestClient, role: str = "CITIZEN", custom_phone: str | None = None) -> tuple[dict, dict, str]:
    """Helper to create a user, register a device token, and return (user_data, headers, token_str)."""
    import random
    unique_phone = custom_phone or f"+9198{random.randint(10000000, 99999999)}"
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

    if role == "VOLUNTEER":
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

    tok = f"fcm_token_{uuid.uuid4().hex}"
    dev_res = client.post(
        "/api/v1/notifications/devices",
        json={"token": tok, "platform": "ANDROID"},
        headers=headers,
    )
    assert dev_res.status_code == 200

    return user_data, headers, tok


def test_get_emergency_contact_user_ids_helper(db_session):
    """Test get_emergency_contact_user_ids helper phone matching, normalization, and filters."""
    reporter_id = uuid.uuid4()
    contact1_user_id = uuid.uuid4()
    contact2_user_id = uuid.uuid4()
    inactive_user_id = uuid.uuid4()

    import random

    # Generate unique test 10-digit numeric mobile numbers
    base = random.randint(100000, 899999)
    nat1 = f"98{base}01"
    nat2 = f"98{base}02"
    nat3 = f"98{base}03"
    nat4 = f"98{base}04"

    # Create target users
    # Target 1: registered with 10 digits
    user1 = User(
        id=contact1_user_id,
        full_name="Target One",
        phone_number=nat1,
        role=UserRole.CITIZEN,
        is_active=True,
    )
    # Target 2: registered with +91 prefix
    user2 = User(
        id=contact2_user_id,
        full_name="Target Two",
        phone_number=f"+91{nat2}",
        role=UserRole.CITIZEN,
        is_active=True,
    )
    # Target 3: inactive user
    user3 = User(
        id=inactive_user_id,
        full_name="Target Inactive",
        phone_number=f"+91{nat3}",
        role=UserRole.CITIZEN,
        is_active=False,
    )
    # Reporter user themselves
    reporter_user = User(
        id=reporter_id,
        full_name="Reporter User",
        phone_number=f"+91{nat4}",
        role=UserRole.CITIZEN,
        is_active=True,
    )
    db_session.add_all([user1, user2, user3, reporter_user])
    db_session.commit()

    # Now add emergency contacts for reporter
    # Contact 1: Saved with +91, should match user1 (who has 10 digits)
    c1 = EmergencyContact(
        user_id=reporter_id,
        name="Contact 1",
        phone_number=f"+91{nat1}",
        relationship="Friend",
    )
    # Contact 2: Saved with 10 digits, should match user2 (who has +91)
    c2 = EmergencyContact(
        user_id=reporter_id,
        name="Contact 2",
        phone_number=nat2,
        relationship="Parent",
    )
    # Contact 3: Inactive user phone
    c3 = EmergencyContact(
        user_id=reporter_id,
        name="Contact Inactive",
        phone_number=f"+91{nat3}",
        relationship="Colleague",
    )
    # Contact 4: Self phone (reporter's own phone)
    c4 = EmergencyContact(
        user_id=reporter_id,
        name="Self",
        phone_number=f"+91{nat4}",
        relationship="Self",
    )
    # Contact 5: Duplicate of contact 1
    c5 = EmergencyContact(
        user_id=reporter_id,
        name="Contact 1 Duplicate",
        phone_number=nat1,
        relationship="Friend",
    )
    # Contact 6: Invalid/unregistered phone
    c6 = EmergencyContact(
        user_id=reporter_id,
        name="Unregistered",
        phone_number="12345",
        relationship="Unknown",
    )
    db_session.add_all([c1, c2, c3, c4, c5, c6])
    db_session.commit()

    matched_ids = get_emergency_contact_user_ids(db_session, reporter_id)

    # Should match only contact1_user_id and contact2_user_id
    assert set(matched_ids) == {contact1_user_id, contact2_user_id}
    # Reporter must be excluded
    assert reporter_id not in matched_ids
    # Inactive user must be excluded
    assert inactive_user_id not in matched_ids
    # Deduplication verified
    assert len(matched_ids) == 2


def test_sos_dispatches_push_and_notifications_to_emergency_contacts(client: TestClient, db_session, push_setup):
    """Test full flow: Citizen triggers SOS, emergency contacts and available volunteers receive isolated alerts."""
    # 1. Create reporter citizen
    reporter_data, reporter_headers, reporter_token = create_user_with_token(client, "CITIZEN")
    reporter_id = uuid.UUID(reporter_data["id"])

    # 2. Create Emergency Contact 1 (Citizen)
    c1_phone = f"+9198{random.randint(10000000, 99999999)}"
    c1_data, c1_headers, c1_token = create_user_with_token(client, "CITIZEN", custom_phone=c1_phone)

    # 3. Create Emergency Contact 2 who is ALSO an active available volunteer
    c2_phone = f"+9198{random.randint(10000000, 99999999)}"
    c2_data, c2_headers, c2_token = create_user_with_token(client, "VOLUNTEER", custom_phone=c2_phone)

    # 4. Create an independent available volunteer who is NOT an emergency contact
    vol_data, vol_headers, vol_token = create_user_with_token(client, "VOLUNTEER")

    # 5. Add c1 and c2 as emergency contacts of reporter
    client.post(
        "/api/v1/contacts",
        json={"name": "Emergency Contact One", "phone_number": c1_phone, "relationship": "Sister"},
        headers=reporter_headers,
    )
    client.post(
        "/api/v1/contacts",
        json={"name": "Emergency Contact Two", "phone_number": c2_phone, "relationship": "Brother"},
        headers=reporter_headers,
    )

    push_setup.clear()

    # 6. Trigger SOS
    with patch.object(settings, "PUSH_ENABLED", True):
        res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 19.0760, "longitude": 72.8777},
            headers=reporter_headers,
        )

    assert res.status_code == 201
    incident_id = res.json()["id"]

    # 7. Check push notifications dispatched
    sent = push_setup.get_sent_messages()
    assert len(sent) == 3

    # (a) Reporter confirmation push
    tokens_reporter, msg_reporter = sent[0]
    assert tokens_reporter == [reporter_token]
    assert msg_reporter.title == "SOS Alert Sent"
    assert msg_reporter.body == "Your SOS alert has been created. Emergency notifications are being dispatched."
    assert msg_reporter.data["event_type"] == "SOS_ALERT"
    assert msg_reporter.data["incident_id"] == incident_id

    # (b) Emergency contacts push
    tokens_contacts, msg_contacts = sent[1]
    assert set(tokens_contacts) == {c1_token, c2_token}
    assert "is in danger!" in msg_contacts.title
    assert "Tap to view details and assist." in msg_contacts.body
    assert msg_contacts.data["event_type"] == "SOS_ALERT"
    assert msg_contacts.data["incident_id"] == incident_id

    # (c) Available volunteer broadcast (c2 is excluded since they are already an emergency contact)
    tokens_vol, msg_vol = sent[2]
    assert vol_token in tokens_vol
    assert c2_token not in tokens_vol
    assert msg_vol.title == "EMERGENCY SOS ALERT"
    assert msg_vol.data["event_type"] == "SOS_ALERT"
    assert msg_vol.data["incident_id"] == incident_id

    # 8. Check in-app database notifications
    c1_notifs = (
        db_session.query(Notification)
        .filter(
            Notification.incident_id == uuid.UUID(incident_id),
            Notification.user_id == uuid.UUID(c1_data["id"]),
        )
        .all()
    )
    assert len(c1_notifs) == 1
    assert "needs help!" in c1_notifs[0].title
    assert c1_notifs[0].notification_type == NotificationType.SOS_ALERT

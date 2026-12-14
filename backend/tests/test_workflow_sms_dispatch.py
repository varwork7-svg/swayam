from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.enums import IncidentSeverity, IncidentStatus, NotificationType
from app.models.incident import Incident
from app.models.notification import Notification
from app.models.user import EmergencyContact, User
from app.services.push_service import MockPushProvider, set_push_provider
from app.services.sms_service import (
    MockSMSProvider,
    build_sos_sms_message,
    dispatch_sos_sms_task,
    get_sms_provider,
    set_sms_provider,
)


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Database session fixture for querying records directly."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def setup_mock_sms_and_push():
    """Ensure mock SMS and push providers are set up and cleared before each test."""
    mock_sms = MockSMSProvider()
    set_sms_provider(mock_sms)

    mock_push = MockPushProvider()
    set_push_provider(mock_push)

    yield mock_sms, mock_push

    set_sms_provider(None)
    set_push_provider(None)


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


def add_emergency_contact(
    client: TestClient,
    headers: dict,
    *,
    name: str = "Family Contact",
    phone_number: str = "+919876543210",
    relationship: str = "Sister",
) -> dict:
    """Helper to add an emergency contact via the API."""
    res = client.post(
        "/api/v1/contacts",
        json={
            "name": name,
            "phone_number": phone_number,
            "relationship": relationship,
        },
        headers=headers,
    )
    assert res.status_code == 201
    return res.json()


# ---------------------------------------------------------------------------
# 1. SMS Disabled by Default
# ---------------------------------------------------------------------------
def test_workflow_sos_sms_disabled_by_default_schedules_no_messages(
    client: TestClient, setup_mock_sms_and_push
):
    """When SMS_ENABLED is False (the default), triggering SOS creates the incident
    without sending SMS messages to emergency contacts."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)
    add_emergency_contact(client, headers, phone_number="+919876543210")

    with patch.object(settings, "SMS_ENABLED", False):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        assert len(mock_sms.get_sent_messages()) == 0


# ---------------------------------------------------------------------------
# 2. Successful SOS SMS to Single Contact
# ---------------------------------------------------------------------------
def test_workflow_sos_dispatches_sms_to_single_emergency_contact(
    client: TestClient, setup_mock_sms_and_push
):
    """Triggering SOS dispatches an emergency SMS alert to the reporter's emergency contact."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)
    add_emergency_contact(
        client,
        headers,
        name="Emergency Parent",
        phone_number="9876543210",  # standard 10-digit number
        relationship="Parent",
    )

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        data = sos_res.json()
        assert data["id"] is not None

        sent = mock_sms.get_sent_messages()
        assert len(sent) == 1
        to_phone, body = sent[0]
        assert to_phone == "+919876543210"
        assert "EMERGENCY ALERT!" in body
        assert user_data["full_name"] in body
        assert "https://maps.google.com/?q=23.02250,72.57140" in body
        assert "SWAYAM" in body


# ---------------------------------------------------------------------------
# 3. Multiple Emergency Contacts All Receive SMS
# ---------------------------------------------------------------------------
def test_workflow_sos_dispatches_sms_to_multiple_emergency_contacts(
    client: TestClient, setup_mock_sms_and_push
):
    """All registered emergency contacts receive the SOS SMS alert."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)
    add_emergency_contact(client, headers, name="Contact 1", phone_number="+919811111111")
    add_emergency_contact(client, headers, name="Contact 2", phone_number="09822222222")
    add_emergency_contact(client, headers, name="Contact 3", phone_number="+91-98333-33333")

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 28.6139, "longitude": 77.2090},
            headers=headers,
        )
        assert sos_res.status_code == 201

        sent = mock_sms.get_sent_messages()
        assert len(sent) == 3
        recipient_phones = {to_phone for to_phone, _ in sent}
        assert recipient_phones == {
            "+919811111111",
            "+919822222222",
            "+919833333333",
        }


# ---------------------------------------------------------------------------
# 4. User with Zero Emergency Contacts Safely Handled
# ---------------------------------------------------------------------------
def test_workflow_sos_no_emergency_contacts_safe_noop(
    client: TestClient, setup_mock_sms_and_push
):
    """When reporter has no emergency contacts, SOS creation succeeds cleanly."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        assert len(mock_sms.get_sent_messages()) == 0


# ---------------------------------------------------------------------------
# 5. Invalid Number Handled Safely and Skipped
# ---------------------------------------------------------------------------
def test_workflow_sos_invalid_contact_number_skipped_valid_contact_delivered(
    client: TestClient, setup_mock_sms_and_push, db_session
):
    """Invalid emergency contact phone numbers are skipped while valid contacts still receive SMS."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)

    # Insert one valid contact via API
    add_emergency_contact(client, headers, name="Valid Contact", phone_number="+919876543210")

    # Insert one contact with an invalid number directly in DB to simulate legacy/corrupted data
    invalid_contact = EmergencyContact(
        user_id=uuid.UUID(user_data["id"]),
        name="Invalid Contact",
        phone_number="12345",  # Invalid number
        relationship="Friend",
    )
    db_session.add(invalid_contact)
    db_session.commit()

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201

        sent = mock_sms.get_sent_messages()
        assert len(sent) == 1
        assert sent[0][0] == "+919876543210"


# ---------------------------------------------------------------------------
# 6. Duplicate Contact Numbers Deduplicated
# ---------------------------------------------------------------------------
def test_workflow_sos_duplicate_contact_numbers_deduplicated(
    client: TestClient, setup_mock_sms_and_push
):
    """When multiple contact records have equivalent normalized phone numbers, only one SMS is sent."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)

    add_emergency_contact(client, headers, name="Home Phone", phone_number="9876543210")
    add_emergency_contact(client, headers, name="Dad Mobile", phone_number="+91 98765 43210")

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201

        sent = mock_sms.get_sent_messages()
        assert len(sent) == 1
        assert sent[0][0] == "+919876543210"


# ---------------------------------------------------------------------------
# 7. Location Formatting: Coordinates, Address, and Missing Coordinates
# ---------------------------------------------------------------------------
def test_build_sos_sms_message_formatting():
    """Unit test for message formatting with various location combinations."""
    # With coordinates and reporter name
    msg1 = build_sos_sms_message(
        reporter_name="Aarav Sharma",
        latitude=Decimal("23.0225"),
        longitude=Decimal("72.5714"),
    )
    assert "Aarav Sharma has triggered an emergency SOS alert" in msg1
    assert "Location: (23.02250, 72.57140)" in msg1
    assert "Maps: https://maps.google.com/?q=23.02250,72.57140" in msg1

    # With address and coordinates
    msg2 = build_sos_sms_message(
        reporter_name="Priya Patel",
        latitude=12.9716,
        longitude=77.5946,
        address="MG Road, Bengaluru",
    )
    assert "Location: MG Road, Bengaluru" in msg2
    assert "Maps: https://maps.google.com/?q=12.97160,77.59460" in msg2

    # Without coordinates (missing coordinates)
    msg3 = build_sos_sms_message(
        reporter_name="Rahul Verma",
        latitude=None,
        longitude=None,
        address="Connaught Place, New Delhi",
    )
    assert "Location: Connaught Place, New Delhi" in msg3
    assert "Maps:" not in msg3

    # Without coordinates and without address
    msg4 = build_sos_sms_message(
        reporter_name=None,
        latitude=None,
        longitude=None,
        address=None,
    )
    assert "An emergency SOS alert has been triggered via SWAYAM." in msg4
    assert "Location:" not in msg4
    assert "Maps:" not in msg4

    # Invalid out-of-range coordinates
    msg5 = build_sos_sms_message(
        reporter_name="Tester",
        latitude=100.0,  # Invalid latitude > 90
        longitude=72.0,
    )
    assert "Maps:" not in msg5


# ---------------------------------------------------------------------------
# 8. Provider Failure Does Not Roll Back Incident
# ---------------------------------------------------------------------------
def test_workflow_sos_provider_failure_does_not_affect_incident_persistence(
    client: TestClient, db_session
):
    """Even if the SMS provider encounters a fatal delivery error, the incident remains
    committed in the database."""
    failing_provider = MockSMSProvider(simulate_failure=True)
    set_sms_provider(failing_provider)

    user_data, headers = create_test_user(client)
    add_emergency_contact(client, headers, phone_number="+919876543210")

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        incident_id = uuid.UUID(sos_res.json()["id"])

        # Verify incident is in database and committed
        incident = db_session.query(Incident).filter(Incident.id == incident_id).first()
        assert incident is not None
        assert incident.status == IncidentStatus.PENDING
        assert incident.severity == IncidentSeverity.CRITICAL


# ---------------------------------------------------------------------------
# 9. Independent Failure Isolation Between Contacts
# ---------------------------------------------------------------------------
def test_workflow_sos_independent_recipient_failure_isolation(
    client: TestClient
):
    """A simulated provider failure for one recipient phone does not prevent delivery
    to another eligible emergency contact."""
    user_data, headers = create_test_user(client)
    add_emergency_contact(client, headers, name="Rejected Contact", phone_number="+919811111111")
    add_emergency_contact(client, headers, name="Healthy Contact", phone_number="+919822222222")

    selective_provider = MockSMSProvider(
        simulated_invalid_phones={"+919811111111"}
    )
    set_sms_provider(selective_provider)

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201

        # Inspect recorded dispatch records
        records = selective_provider.sent_records
        assert len(records) == 2

        results_by_phone = {r.to_phone: r.result.success for r in records}
        assert results_by_phone["+919811111111"] is False
        assert results_by_phone["+919822222222"] is True


# ---------------------------------------------------------------------------
# 10. Multi-Channel Preservation: In-App, Push, and SMS Concurrently Dispatched
# ---------------------------------------------------------------------------
def test_workflow_sos_preserves_push_and_database_notifications(
    client: TestClient, db_session
):
    """Triggering SOS simultaneously creates Level 1 in-app notification, dispatches
    Level 2 push notifications, and delivers Level 3 emergency contact SMS alerts."""
    mock_sms = MockSMSProvider()
    mock_push = MockPushProvider()
    set_sms_provider(mock_sms)
    set_push_provider(mock_push)

    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])

    # Register push device token
    dev_res = client.post(
        "/api/v1/notifications/devices",
        json={"token": "fcm_test_token_sos_multi", "platform": "ANDROID"},
        headers=headers,
    )
    assert dev_res.status_code == 200

    # Register emergency contact
    add_emergency_contact(client, headers, phone_number="+919876543210")

    with patch.object(settings, "SMS_ENABLED", True), patch.object(settings, "PUSH_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        incident_id = uuid.UUID(sos_res.json()["id"])

        # 1. Level 1 Database Notification check
        notif = (
            db_session.query(Notification)
            .filter(
                Notification.user_id == user_id,
                Notification.incident_id == incident_id,
                Notification.notification_type == NotificationType.SOS_ALERT,
            )
            .first()
        )
        assert notif is not None
        assert notif.title == "SOS Alert Sent"

        # 2. Level 2 Push Notification check
        push_sent = mock_push.sent_records
        assert len(push_sent) >= 1
        reporter_push = [r for r in push_sent if "fcm_test_token_sos_multi" in r.tokens]
        assert len(reporter_push) == 1
        assert reporter_push[0].message.data.get("event_type") == "SOS_ALERT"

        # 3. Level 3 SMS Notification check
        sms_sent = mock_sms.get_sent_messages()
        assert len(sms_sent) == 1
        assert sms_sent[0][0] == "+919876543210"
        assert "EMERGENCY ALERT!" in sms_sent[0][1]

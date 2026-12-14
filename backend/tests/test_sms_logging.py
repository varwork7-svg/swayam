from __future__ import annotations

import uuid
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.enums import SMSDeliveryStatus
from app.models.incident import Incident
from app.models.sms_log import SMSLog
from app.models.user import EmergencyContact
from app.services.push_service import MockPushProvider, set_push_provider
from app.services.sms_service import (
    MockSMSProvider,
    SMSErrorType,
    log_sms_delivery,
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
# 1. Successful Delivery Persists SMSLog
# ---------------------------------------------------------------------------
def test_sms_logging_successful_delivery_persists_log(
    client: TestClient, db_session
):
    """Triggering SOS persists an SMSLog with status SENT and masked phone."""
    user_data, headers = create_test_user(client)
    contact_data = add_emergency_contact(client, headers, phone_number="+919876543210")

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        incident_id = uuid.UUID(sos_res.json()["id"])
        user_id = uuid.UUID(user_data["id"])
        contact_id = uuid.UUID(contact_data["id"])

        # Query SMS log from database
        log_entry = (
            db_session.query(SMSLog)
            .filter(SMSLog.incident_id == incident_id)
            .first()
        )
        assert log_entry is not None
        assert log_entry.user_id == user_id
        assert log_entry.contact_id == contact_id
        assert log_entry.status == SMSDeliveryStatus.SENT
        assert log_entry.provider == "mock"
        assert log_entry.provider_message_id is not None
        assert log_entry.provider_message_id.startswith("mock_sms_")
        # Ensure recipient phone is strictly masked, not raw unmasked PII
        assert log_entry.recipient_phone_masked == "+919...3210"
        assert log_entry.error_type is None
        assert log_entry.error_message is None
        assert log_entry.created_at is not None
        assert log_entry.updated_at is not None


# ---------------------------------------------------------------------------
# 2. Failed Delivery Persists Error Details
# ---------------------------------------------------------------------------
def test_sms_logging_failed_delivery_persists_error_details(
    client: TestClient, db_session
):
    """Simulated delivery failure persists an SMSLog with status FAILED and sanitized error category."""
    failing_provider = MockSMSProvider(
        simulate_failure=True,
        simulated_error_type=SMSErrorType.TEMPORARY_FAILURE,
        simulated_error_message="Gateway timeout from telecom carrier",
    )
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

        log_entry = (
            db_session.query(SMSLog)
            .filter(SMSLog.incident_id == incident_id)
            .first()
        )
        assert log_entry is not None
        assert log_entry.status == SMSDeliveryStatus.FAILED
        assert log_entry.error_type == SMSErrorType.TEMPORARY_FAILURE.value
        assert "Gateway timeout" in log_entry.error_message
        assert log_entry.provider_message_id is None


# ---------------------------------------------------------------------------
# 3. Missing Incident Reference Permitted
# ---------------------------------------------------------------------------
def test_sms_logging_missing_incident_reference_permitted(db_session):
    """An SMS log entry can be created without an incident reference (incident_id is nullable)."""
    log_entry = log_sms_delivery(
        db_session,
        incident_id=None,
        user_id=None,
        contact_id=None,
        recipient_phone="+919876543210",
        provider="mock",
        status=SMSDeliveryStatus.SENT,
        provider_message_id="mock_msg_direct_123",
    )
    assert log_entry is not None
    assert log_entry.incident_id is None
    assert log_entry.user_id is None
    assert log_entry.contact_id is None
    assert log_entry.recipient_phone_masked == "+919...3210"
    assert log_entry.status == SMSDeliveryStatus.SENT


# ---------------------------------------------------------------------------
# 4. Incident Deletion Sets Incident ID to Null
# ---------------------------------------------------------------------------
def test_sms_logging_incident_deletion_sets_incident_id_null(
    client: TestClient, db_session
):
    """When an incident is deleted, ForeignKey SET NULL cascade retains the SMSLog with incident_id=None."""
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

        log_entry = (
            db_session.query(SMSLog)
            .filter(SMSLog.incident_id == incident_id)
            .first()
        )
        assert log_entry is not None
        log_id = log_entry.id

        # Delete incident
        incident = db_session.query(Incident).filter(Incident.id == incident_id).first()
        db_session.delete(incident)
        db_session.commit()

        # Verify log entry still exists with incident_id set to None
        db_session.expire_all()
        refreshed_log = db_session.query(SMSLog).filter(SMSLog.id == log_id).first()
        assert refreshed_log is not None
        assert refreshed_log.incident_id is None


# ---------------------------------------------------------------------------
# 5. Contact Deletion Sets Contact ID to Null
# ---------------------------------------------------------------------------
def test_sms_logging_contact_deletion_sets_contact_id_null(
    client: TestClient, db_session
):
    """When an emergency contact is deleted, ForeignKey SET NULL retains the SMSLog with contact_id=None."""
    user_data, headers = create_test_user(client)
    contact_data = add_emergency_contact(client, headers, phone_number="+919876543210")
    contact_id = uuid.UUID(contact_data["id"])

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        incident_id = uuid.UUID(sos_res.json()["id"])

        log_entry = (
            db_session.query(SMSLog)
            .filter(SMSLog.incident_id == incident_id)
            .first()
        )
        assert log_entry is not None
        log_id = log_entry.id
        assert log_entry.contact_id == contact_id

        # Delete emergency contact
        del_res = client.delete(f"/api/v1/contacts/{contact_id}", headers=headers)
        assert del_res.status_code == 204

        # Verify log entry still exists with contact_id set to None
        db_session.expire_all()
        refreshed_log = db_session.query(SMSLog).filter(SMSLog.id == log_id).first()
        assert refreshed_log is not None
        assert refreshed_log.contact_id is None


# ---------------------------------------------------------------------------
# 6. Logging Failure Resilience
# ---------------------------------------------------------------------------
def test_sms_logging_failure_does_not_abort_sos_incident(
    client: TestClient, db_session, setup_mock_sms_and_push
):
    """If database logging raises an exception, the incident creation and delivery succeed."""
    mock_sms, _ = setup_mock_sms_and_push
    user_data, headers = create_test_user(client)
    add_emergency_contact(client, headers, phone_number="+919876543210")

    with patch("app.services.sms_service.log_sms_delivery", side_effect=RuntimeError("DB Disk Full")):
        with patch.object(settings, "SMS_ENABLED", True):
            sos_res = client.post(
                "/api/v1/incidents/sos",
                json={"latitude": 23.0225, "longitude": 72.5714},
                headers=headers,
            )
            assert sos_res.status_code == 201
            incident_id = uuid.UUID(sos_res.json()["id"])

            # Verify incident was safely committed
            incident = db_session.query(Incident).filter(Incident.id == incident_id).first()
            assert incident is not None

            # Verify SMS delivery still took place
            assert len(mock_sms.get_sent_messages()) == 1


# ---------------------------------------------------------------------------
# 7. Multiple Contacts Each Generate an Independent Log
# ---------------------------------------------------------------------------
def test_sms_logging_multiple_contacts_logs_each_attempt(
    client: TestClient, db_session
):
    """Multiple emergency contacts produce distinct audit logs with their respective contact references."""
    user_data, headers = create_test_user(client)
    c1 = add_emergency_contact(client, headers, name="Contact 1", phone_number="+919811111111")
    c2 = add_emergency_contact(client, headers, name="Contact 2", phone_number="+919822222222")

    with patch.object(settings, "SMS_ENABLED", True):
        sos_res = client.post(
            "/api/v1/incidents/sos",
            json={"latitude": 23.0225, "longitude": 72.5714},
            headers=headers,
        )
        assert sos_res.status_code == 201
        incident_id = uuid.UUID(sos_res.json()["id"])

        logs = (
            db_session.query(SMSLog)
            .filter(SMSLog.incident_id == incident_id)
            .all()
        )
        assert len(logs) == 2
        logged_phones = {entry.recipient_phone_masked for entry in logs}
        assert logged_phones == {"+919...1111", "+919...2222"}
        logged_contact_ids = {entry.contact_id for entry in logs}
        assert logged_contact_ids == {uuid.UUID(c1["id"]), uuid.UUID(c2["id"])}

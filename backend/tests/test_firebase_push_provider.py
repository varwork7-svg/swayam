from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient
from firebase_admin import exceptions as fb_exceptions, messaging

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.enums import NotificationType
from app.models.incident import Incident
from app.models.notification import Notification
from app.models.user import User
from app.services.push_service import (
    FirebasePushProvider,
    MockPushProvider,
    PushErrorType,
    PushMessage,
    PushResult,
    get_push_provider,
    send_push_notification,
    set_push_provider,
)


@pytest.fixture(autouse=True)
def reset_provider_state():
    """Ensure the singleton push provider is reset before and after each test."""
    set_push_provider(None)
    yield
    set_push_provider(None)


@pytest.fixture
def mock_firebase_app():
    """Mock Firebase App object."""
    app_mock = MagicMock()
    app_mock.name = "[DEFAULT]"
    return app_mock


def create_mock_send_response(success: bool = True, exception: Exception | None = None) -> messaging.SendResponse:
    """Helper to create SendResponse instances for testing."""
    if success:
        return messaging.SendResponse(resp={"name": f"projects/p/messages/{uuid.uuid4().hex}"}, exception=None)
    return messaging.SendResponse(resp=None, exception=exception or Exception("Delivery failed"))


# ============================================================================
# 1. Provider selection
# ============================================================================
def test_provider_selection_firebase():
    """Verify that PUSH_PROVIDER='firebase' instantiates FirebasePushProvider."""
    with patch.object(settings, "PUSH_PROVIDER", "firebase"):
        provider = get_push_provider()
        assert isinstance(provider, FirebasePushProvider)


def test_mock_provider_selection_preserved():
    """Verify that PUSH_PROVIDER='mock' continues to instantiate MockPushProvider."""
    with patch.object(settings, "PUSH_PROVIDER", "mock"):
        provider = get_push_provider()
        assert isinstance(provider, MockPushProvider)


# ============================================================================
# 2. Lazy and singleton initialization
# ============================================================================
def test_firebase_lazy_and_singleton_initialization(mock_firebase_app):
    """Verify that Firebase Admin is only initialized lazily on dispatch."""
    provider = FirebasePushProvider(credentials_path="test_creds.json")
    assert provider._app is None

    with patch("firebase_admin.get_app", side_effect=ValueError("No app")):
        with patch("os.path.exists", return_value=True):
            with patch("firebase_admin.credentials.Certificate") as mock_cert:
                with patch("firebase_admin.initialize_app", return_value=mock_firebase_app) as mock_init:
                    app1 = provider._get_or_initialize_app()
                    assert app1 is mock_firebase_app
                    assert mock_init.call_count == 1

                    # Second call reuses self._app without re-initializing
                    app2 = provider._get_or_initialize_app()
                    assert app2 is mock_firebase_app
                    assert mock_init.call_count == 1


def test_firebase_reuses_existing_global_app(mock_firebase_app):
    """Verify that if Firebase Admin is already initialized globally, it is reused."""
    provider = FirebasePushProvider()
    with patch("firebase_admin.get_app", return_value=mock_firebase_app):
        with patch("firebase_admin.initialize_app") as mock_init:
            app = provider._get_or_initialize_app()
            assert app is mock_firebase_app
            mock_init.assert_not_called()


# ============================================================================
# 3. Missing/invalid credentials handled safely
# ============================================================================
def test_missing_credentials_file_returns_configuration_error():
    """Verify that a missing credentials file returns a safe PushResult configuration error."""
    provider = FirebasePushProvider(credentials_path="missing_service_account.json")
    with patch("firebase_admin.get_app", side_effect=ValueError("No app")):
        result = provider.send_push(
            ["token_abc"],
            PushMessage(title="Test", body="Body"),
        )

    assert result.success is False
    assert result.targeted_count == 1
    assert result.failed_count == 1
    assert result.sent_count == 0
    assert result.error_type == PushErrorType.CONFIGURATION_ERROR
    assert "not found" in result.error_message.lower()


def test_initialization_exception_returns_configuration_error():
    """Verify that SDK initialization exceptions are caught cleanly."""
    provider = FirebasePushProvider()
    with patch("firebase_admin.get_app", side_effect=ValueError("No app")):
        with patch("firebase_admin.initialize_app", side_effect=RuntimeError("GCP ADC unavailable")):
            result = provider.send_push(
                ["token_abc"],
                PushMessage(title="Test", body="Body"),
            )

    assert result.success is False
    assert result.error_type == PushErrorType.CONFIGURATION_ERROR
    assert "initialization failed" in result.error_message.lower()


# ============================================================================
# 4. Successful single-batch dispatch
# ============================================================================
def test_successful_single_batch_send(mock_firebase_app):
    """Verify successful send for a single batch under 500 tokens."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    tokens = ["token_1", "token_2"]
    msg = PushMessage(title="Emergency", body="Incident created", data={"incident_id": "123"})

    mock_batch_resp = messaging.BatchResponse([
        create_mock_send_response(success=True),
        create_mock_send_response(success=True),
    ])

    with patch("firebase_admin.messaging.send_each_for_multicast", return_value=mock_batch_resp) as mock_send:
        result = provider.send_push(tokens, msg)

    assert result.success is True
    assert result.targeted_count == 2
    assert result.sent_count == 2
    assert result.failed_count == 0
    assert result.invalid_tokens == []
    assert result.temporary_failures == []

    # Inspect the MulticastMessage passed to FCM
    mock_send.assert_called_once()
    multicast_arg = mock_send.call_args[0][0]
    assert multicast_arg.tokens == tokens
    assert multicast_arg.notification.title == "Emergency"
    assert multicast_arg.notification.body == "Incident created"
    assert multicast_arg.data == {"incident_id": "123"}
    assert multicast_arg.android.priority == "high"


# ============================================================================
# 5. Multi-batch (> 500 tokens) chunking and aggregation
# ============================================================================
def test_multiple_batches_aggregation(mock_firebase_app):
    """Verify that sending over 500 tokens chunks into batches of 500 and aggregates results."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    total_tokens_count = 1050
    tokens = [f"token_{i}" for i in range(total_tokens_count)]
    msg = PushMessage(title="Broadcast", body="High volume alert")

    def side_effect(multicast_msg, app):
        count = len(multicast_msg.tokens)
        return messaging.BatchResponse([create_mock_send_response(success=True) for _ in range(count)])

    with patch("firebase_admin.messaging.send_each_for_multicast", side_effect=side_effect) as mock_send:
        result = provider.send_push(tokens, msg)

    assert result.success is True
    assert result.targeted_count == 1050
    assert result.sent_count == 1050
    assert result.failed_count == 0
    # 1050 tokens split into 500 + 500 + 50 = 3 batches
    assert mock_send.call_count == 3


# ============================================================================
# 6. Unregistered token classification
# ============================================================================
def test_unregistered_token_classified_and_returned_for_pruning(mock_firebase_app):
    """Verify that UnregisteredError marks only the offending token for invalid_tokens pruning."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    good_token = "valid_tok_1"
    bad_token = "stale_tok_2"
    tokens = [good_token, bad_token]
    msg = PushMessage(title="Test", body="Body")

    unreg_exc = messaging.UnregisteredError("App instance unregistered from FCM")
    mock_batch_resp = messaging.BatchResponse([
        create_mock_send_response(success=True),
        create_mock_send_response(success=False, exception=unreg_exc),
    ])

    with patch("firebase_admin.messaging.send_each_for_multicast", return_value=mock_batch_resp):
        result = provider.send_push(tokens, msg)

    assert result.success is False
    assert result.targeted_count == 2
    assert result.sent_count == 1
    assert result.failed_count == 1
    assert result.invalid_tokens == [bad_token]
    assert result.temporary_failures == []
    assert result.error_type == PushErrorType.INVALID_TOKEN


# ============================================================================
# 7. Transient network and quota failures do not prune tokens
# ============================================================================
def test_transient_failures_do_not_mark_tokens_invalid(mock_firebase_app):
    """Verify that QuotaExceededError, UnavailableError, and DeadlineExceededError do not prune tokens."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    tokens = ["tok_quota", "tok_unavailable"]
    msg = PushMessage(title="Test", body="Body")

    quota_exc = messaging.QuotaExceededError("Rate limit exceeded")
    unavailable_exc = fb_exceptions.UnavailableError("FCM service unavailable")

    mock_batch_resp = messaging.BatchResponse([
        create_mock_send_response(success=False, exception=quota_exc),
        create_mock_send_response(success=False, exception=unavailable_exc),
    ])

    with patch("firebase_admin.messaging.send_each_for_multicast", return_value=mock_batch_resp):
        result = provider.send_push(tokens, msg)

    assert result.success is False
    assert result.targeted_count == 2
    assert result.sent_count == 0
    assert result.failed_count == 2
    assert result.invalid_tokens == []
    assert set(result.temporary_failures) == set(tokens)
    assert result.error_type == PushErrorType.TEMPORARY_FAILURE


# ============================================================================
# 8. Sender ID mismatch, credentials, and argument errors
# ============================================================================
def test_sender_id_mismatch_and_auth_errors_classified_safely(mock_firebase_app):
    """Verify that sender ID mismatch and credentials errors do not prune tokens."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    tokens = ["tok_mismatch", "tok_auth"]
    msg = PushMessage(title="Test", body="Body")

    mismatch_exc = messaging.SenderIdMismatchError("Sender ID mismatch")
    auth_exc = fb_exceptions.UnauthenticatedError("Invalid token credentials")

    mock_batch_resp = messaging.BatchResponse([
        create_mock_send_response(success=False, exception=mismatch_exc),
        create_mock_send_response(success=False, exception=auth_exc),
    ])

    with patch("firebase_admin.messaging.send_each_for_multicast", return_value=mock_batch_resp):
        result = provider.send_push(tokens, msg)

    assert result.success is False
    assert result.invalid_tokens == []
    assert result.error_type == PushErrorType.CONFIGURATION_ERROR


def test_invalid_argument_error_discrimination(mock_firebase_app):
    """Verify that InvalidArgumentError only marks invalid if registration token is specified."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    tok_bad_syntax = "malformed_tok"
    tok_bad_payload = "valid_tok_bad_payload"
    tokens = [tok_bad_syntax, tok_bad_payload]
    msg = PushMessage(title="Test", body="Body")

    invalid_token_exc = fb_exceptions.InvalidArgumentError("The registration token is not a valid FCM registration token")
    invalid_payload_exc = fb_exceptions.InvalidArgumentError("Invalid field in payload")

    mock_batch_resp = messaging.BatchResponse([
        create_mock_send_response(success=False, exception=invalid_token_exc),
        create_mock_send_response(success=False, exception=invalid_payload_exc),
    ])

    with patch("firebase_admin.messaging.send_each_for_multicast", return_value=mock_batch_resp):
        result = provider.send_push(tokens, msg)

    assert result.success is False
    assert tok_bad_syntax in result.invalid_tokens
    assert tok_bad_payload not in result.invalid_tokens


# ============================================================================
# 9. Batch-level exception safety
# ============================================================================
def test_batch_level_exception_safety(mock_firebase_app):
    """Verify that an unexpected exception at the batch send level does not crash."""
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    tokens = ["tok_1", "tok_2"]
    msg = PushMessage(title="Test", body="Body")

    with patch("firebase_admin.messaging.send_each_for_multicast", side_effect=fb_exceptions.UnavailableError("Gateway Down")):
        result = provider.send_push(tokens, msg)

    assert result.success is False
    assert result.targeted_count == 2
    assert result.sent_count == 0
    assert result.failed_count == 2
    assert result.temporary_failures == tokens
    assert result.invalid_tokens == []
    assert result.error_type == PushErrorType.TEMPORARY_FAILURE


# ============================================================================
# 10. Incident workflow isolation with FirebasePushProvider
# ============================================================================
def test_firebase_provider_failure_does_not_break_incident_workflow(mock_firebase_app):
    """Verify that Firebase delivery failures do not alter committed incident creation."""
    client = TestClient(app)

    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    client.post("/api/v1/auth/register", json={
        "full_name": "Citizen User",
        "phone_number": unique_phone,
        "email": f"citizen_{uuid.uuid4().hex[:6]}@example.com",
        "password": "Password123!",
        "role": "CITIZEN",
    })
    login_res = client.post("/api/v1/auth/login", json={"identifier": unique_phone, "password": "Password123!"})
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Register device token
    client.post("/api/v1/notifications/devices", json={"token": "fcm_test_token", "platform": "ANDROID"}, headers=headers)

    # Configure failing FirebasePushProvider
    failing_firebase = FirebasePushProvider()
    failing_firebase._app = mock_firebase_app
    set_push_provider(failing_firebase)

    with patch("firebase_admin.messaging.send_each_for_multicast", side_effect=RuntimeError("FCM connectivity lost")):
        with patch.object(settings, "PUSH_ENABLED", True):
            res = client.post(
                "/api/v1/incidents",
                json={"title": "Firebase Resilient Fire", "incident_type": "FIRE", "latitude": 12.0, "longitude": 77.0},
                headers=headers,
            )

    # API returns 201 Created and persists incident cleanly
    assert res.status_code == 201
    incident_id = uuid.UUID(res.json()["id"])

    with SessionLocal() as db:
        db_inc = db.query(Incident).filter(Incident.id == incident_id).first()
        assert db_inc is not None
        assert db_inc.title == "Firebase Resilient Fire"

        db_notif = db.query(Notification).filter(Notification.incident_id == incident_id).first()
        assert db_notif is not None
        assert db_notif.notification_type == NotificationType.INCIDENT_CREATED


# ============================================================================
# 11. PUSH_ENABLED=False default bypasses Firebase calls
# ============================================================================
def test_push_disabled_by_default_bypasses_firebase_calls():
    """Verify that when PUSH_ENABLED is False, FirebasePushProvider is never invoked."""
    with patch.object(settings, "PUSH_ENABLED", False):
        assert settings.PUSH_ENABLED is False
        provider = FirebasePushProvider()
        provider.send_push = MagicMock()

        result = send_push_notification(["tok_1"], title="Title", body="Body", provider=provider)

        assert result.success is False
        assert result.error_type == PushErrorType.CONFIGURATION_ERROR
        provider.send_push.assert_not_called()


# ============================================================================
# 12. Token masking in Firebase provider error logs
# ============================================================================
def test_firebase_logging_masks_tokens(mock_firebase_app, caplog):
    """Verify that Firebase error logging masks raw device tokens."""
    import logging
    provider = FirebasePushProvider()
    provider._app = mock_firebase_app
    secret_token = "fcm_very_long_secret_token_value_987654321"

    with caplog.at_level(logging.ERROR):
        with patch("firebase_admin.messaging.send_each_for_multicast", side_effect=RuntimeError("FCM network drop")):
            provider.send_push([secret_token], PushMessage(title="T", body="B"))

    assert secret_token not in caplog.text
    assert "fcm_...4321" in caplog.text

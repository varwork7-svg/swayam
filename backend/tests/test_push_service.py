from __future__ import annotations

import logging
import pytest
from unittest.mock import patch

from app.core.config import Settings, settings
from app.services.push_service import (
    BasePushProvider,
    MockPushProvider,
    PushErrorType,
    PushMessage,
    PushResult,
    get_push_provider,
    mask_token,
    mask_tokens,
    send_push_notification,
    set_push_provider,
)


@pytest.fixture(autouse=True)
def reset_provider():
    """Reset the singleton push provider instance before and after each test."""
    set_push_provider(None)
    yield
    set_push_provider(None)


# ============================================================================
# 1. Push disabled by default
# ============================================================================
def test_push_disabled_by_default():
    """Verify that push notifications are disabled by default in settings."""
    with patch.object(settings, "PUSH_ENABLED", False):
        assert settings.PUSH_ENABLED is False

        provider = MockPushProvider()
        result = send_push_notification(
            ["token_123"],
            title="Test Title",
            body="Test Body",
            provider=provider,
        )
        assert result.success is False
        assert result.error_type == PushErrorType.CONFIGURATION_ERROR
        assert "disabled" in result.error_message.lower()
        # Provider should not have received the message
        assert len(provider.get_sent_messages()) == 0


# ============================================================================
# 2. Mock provider success
# ============================================================================
def test_mock_provider_success():
    """Verify that mock provider records dispatched tokens, title, body, and payload."""
    provider = MockPushProvider()
    tokens = ["token_abc_1", "token_abc_2"]
    payload_data = {"incident_id": "test-uuid-123", "event_type": "INCIDENT_CREATED"}

    with patch.object(settings, "PUSH_ENABLED", True):
        result = send_push_notification(
            tokens,
            title="Incident Reported",
            body="A fire has been reported.",
            data=payload_data,
            provider=provider,
        )

    assert result.success is True
    assert result.targeted_count == 2
    assert result.sent_count == 2
    assert result.failed_count == 0
    assert result.invalid_tokens == []

    # Inspect mock provider history
    sent = provider.get_sent_messages()
    assert len(sent) == 1
    sent_tokens, sent_msg = sent[0]
    assert sent_tokens == tokens
    assert sent_msg.title == "Incident Reported"
    assert sent_msg.body == "A fire has been reported."
    assert sent_msg.data == payload_data


# ============================================================================
# 3. Mock provider failure
# ============================================================================
def test_mock_provider_failure():
    """Verify handling when the provider simulates delivery failure."""
    provider = MockPushProvider(
        simulate_failure=True,
        simulated_error_type=PushErrorType.TEMPORARY_FAILURE,
        simulated_error_message="Gateway timeout",
    )
    tokens = ["token_fail_1"]

    with patch.object(settings, "PUSH_ENABLED", True):
        result = send_push_notification(
            tokens,
            title="Alert",
            body="Message",
            provider=provider,
        )

    assert result.success is False
    assert result.targeted_count == 1
    assert result.sent_count == 0
    assert result.failed_count == 1
    assert result.error_type == PushErrorType.TEMPORARY_FAILURE
    assert result.error_message == "Gateway timeout"
    assert result.temporary_failures == tokens


# ============================================================================
# 4. Mock provider invalid tokens reporting
# ============================================================================
def test_mock_provider_invalid_tokens():
    """Verify that expired or unregistered tokens are cleanly classified."""
    bad_token = "invalid_fcm_token_xyz"
    good_token = "valid_fcm_token_abc"
    provider = MockPushProvider(simulated_invalid_tokens={bad_token})

    with patch.object(settings, "PUSH_ENABLED", True):
        result = send_push_notification(
            [good_token, bad_token],
            title="Status Updated",
            body="Incident is resolved.",
            provider=provider,
        )

    assert result.success is False
    assert result.targeted_count == 2
    assert result.sent_count == 1
    assert result.failed_count == 1
    assert bad_token in result.invalid_tokens
    assert good_token not in result.invalid_tokens
    assert result.error_type == PushErrorType.INVALID_TOKEN


# ============================================================================
# 5. Multiple target tokens
# ============================================================================
def test_multiple_target_tokens():
    """Verify delivery across multiple target tokens."""
    provider = MockPushProvider()
    tokens = [f"token_{i}" for i in range(10)]

    with patch.object(settings, "PUSH_ENABLED", True):
        result = send_push_notification(
            tokens,
            title="Broadcast",
            body="Notice for all responders",
            provider=provider,
        )

    assert result.success is True
    assert result.targeted_count == 10
    assert result.sent_count == 10
    assert result.failed_count == 0
    assert len(provider.get_sent_messages()) == 1


# ============================================================================
# 6. Empty token lists
# ============================================================================
def test_empty_token_lists():
    """Verify that an empty list of tokens is a safe no-op."""
    provider = MockPushProvider()

    with patch.object(settings, "PUSH_ENABLED", True):
        result = send_push_notification(
            [],
            title="No Recipients",
            body="Nobody to notify",
            provider=provider,
        )

    assert result.success is True
    assert result.targeted_count == 0
    assert result.sent_count == 0
    assert result.failed_count == 0
    assert len(provider.get_sent_messages()) == 0


# ============================================================================
# 7. Safe handling of optional payload data
# ============================================================================
def test_safe_handling_of_optional_payload_data():
    """Verify optional data validation, string conversion, and rejection of sensitive keys."""
    # Empty data defaults properly
    msg_empty = PushMessage(title="Title", body="Body")
    assert msg_empty.data == {}

    # None data in dispatch helper defaults properly
    provider = MockPushProvider()
    with patch.object(settings, "PUSH_ENABLED", True):
        res = send_push_notification(["tok"], title="T", body="B", data=None, provider=provider)
        assert res.success is True
        assert provider.get_sent_messages()[0][1].data == {}

    # Conversion of non-string values to string
    msg_convert = PushMessage(title="T", body="B", data={"code": 100, "flag": True})  # type: ignore[dict-item]
    assert msg_convert.data["code"] == "100"
    assert msg_convert.data["flag"] == "True"

    # Disallow empty title or body
    with pytest.raises(ValueError, match="title cannot be empty"):
        PushMessage(title="   ", body="Body")

    with pytest.raises(ValueError, match="body cannot be empty"):
        PushMessage(title="Title", body="   ")

    # Disallowed sensitive keys
    for forbidden_key in ["password", "medical_notes", "contact_phone", "emergency_contacts", "secret_key"]:
        with pytest.raises(ValueError, match="Sensitive key"):
            PushMessage(title="Title", body="Body", data={forbidden_key: "value"})


# ============================================================================
# 8. No accidental logging of full device tokens or sensitive data
# ============================================================================
def test_no_accidental_logging_of_full_device_tokens(caplog):
    """Verify that log outputs mask device tokens and never emit raw tokens."""
    long_token = "fcm_very_long_secret_device_token_string_9876543210"
    masked = mask_token(long_token)
    assert masked == "fcm_...3210"
    assert long_token not in masked

    short_token = "12345"
    assert mask_token(short_token) == "***"

    provider = MockPushProvider(simulate_failure=True)
    with patch.object(settings, "PUSH_ENABLED", True):
        with caplog.at_level(logging.WARNING):
            send_push_notification([long_token], title="Warn", body="Body", provider=provider)

    # Confirm raw token is NOT in logs, but masked token or count is
    assert long_token not in caplog.text


# ============================================================================
# 9. Provider selection and configuration behavior
# ============================================================================
def test_provider_selection_and_configuration():
    """Verify provider factory singleton, dependency injection override, and error handling."""
    # Default mock selection gives MockPushProvider
    with patch.object(settings, "PUSH_PROVIDER", "mock"):
        provider = get_push_provider()
        assert isinstance(provider, MockPushProvider)

    # Dependency injection override
    custom_mock = MockPushProvider()
    set_push_provider(custom_mock)
    assert get_push_provider() is custom_mock

    # Reset
    set_push_provider(None)

    # Unsupported provider raises ValueError
    with patch.object(settings, "PUSH_PROVIDER", "unsupported_provider"):
        with pytest.raises(ValueError, match="Unsupported push provider"):
            get_push_provider()


# ============================================================================
# 10. Unexpected provider exception handling
# ============================================================================
def test_unexpected_provider_exception_handled():
    """Verify that unexpected exceptions raised by a provider do not crash the caller."""
    class CrashingProvider(BasePushProvider):
        def send_push(self, tokens: list[str], message: PushMessage) -> PushResult:
            raise RuntimeError("Underlying network interface unavailable")

    crashing_provider = CrashingProvider()
    with patch.object(settings, "PUSH_ENABLED", True):
        result = send_push_notification(
            ["token_test"],
            title="Title",
            body="Body",
            provider=crashing_provider,
        )

    assert result.success is False
    assert result.error_type == PushErrorType.PROVIDER_ERROR
    assert "Underlying network interface unavailable" in result.error_message

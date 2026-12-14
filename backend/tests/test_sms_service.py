from __future__ import annotations

import logging
from unittest.mock import patch
import pytest

from app.core.config import settings
from app.services.sms_service import (
    BaseSMSProvider,
    MockSMSProvider,
    SMSErrorType,
    SMSMessage,
    SMSResult,
    get_sms_provider,
    is_valid_indian_phone_number,
    mask_phone_number,
    normalize_indian_phone_number,
    send_sms,
    set_sms_provider,
)


@pytest.fixture(autouse=True)
def reset_sms_provider():
    """Reset the singleton SMS provider instance before and after each test."""
    set_sms_provider(None)
    yield
    set_sms_provider(None)


# ============================================================================
# 1. SMS Disabled by Default
# ============================================================================
def test_sms_disabled_by_default():
    """Verify that SMS notifications are disabled by default in settings."""
    with patch.object(settings, "SMS_ENABLED", False):
        assert settings.SMS_ENABLED is False

        mock_provider = MockSMSProvider()
        result = send_sms(
            "+919876543210",
            "Emergency Alert: test alert",
            provider=mock_provider,
        )

        assert result.success is False
        assert result.error_type == SMSErrorType.CONFIGURATION_ERROR
        assert "disabled" in (result.error_message or "").lower()
        # Provider should have zero dispatched messages
        assert len(mock_provider.get_sent_messages()) == 0


# ============================================================================
# 2. Mock Provider Successful Send
# ============================================================================
def test_mock_sms_provider_success():
    """Verify mock provider records dispatched recipient and body."""
    mock_provider = MockSMSProvider()
    phone = "9876543210"
    body = "Emergency Alert! An incident has been reported at Main St."

    with patch.object(settings, "SMS_ENABLED", True):
        result = send_sms(phone, body, provider=mock_provider)

    assert result.success is True
    assert result.to_phone == "+919876543210"
    assert result.message_id is not None
    assert result.error_type is None
    assert result.error_message is None

    # Verify message recorded in provider history
    sent = mock_provider.get_sent_messages()
    assert len(sent) == 1
    recorded_phone, recorded_body = sent[0]
    assert recorded_phone == "+919876543210"
    assert recorded_body == body


# ============================================================================
# 3. Mock Provider Simulated Failure
# ============================================================================
def test_mock_sms_provider_simulated_failure():
    """Verify behavior when the provider simulates an upstream gateway failure."""
    mock_provider = MockSMSProvider(
        simulate_failure=True,
        simulated_error_type=SMSErrorType.TEMPORARY_FAILURE,
        simulated_error_message="SMS gateway rate limit exceeded",
    )

    with patch.object(settings, "SMS_ENABLED", True):
        result = send_sms("+919876543210", "Alert body", provider=mock_provider)

    assert result.success is False
    assert result.error_type == SMSErrorType.TEMPORARY_FAILURE
    assert result.error_message == "SMS gateway rate limit exceeded"
    assert len(mock_provider.sent_records) == 1


# ============================================================================
# 4. Mock Provider Simulated Invalid Phone Rejection
# ============================================================================
def test_mock_sms_provider_simulated_invalid_phone():
    """Verify behavior when the provider rejects an unroutable phone number."""
    rejected_phone = "+919999999999"
    mock_provider = MockSMSProvider(simulated_invalid_phones={rejected_phone})

    with patch.object(settings, "SMS_ENABLED", True):
        result = send_sms(rejected_phone, "Alert message", provider=mock_provider)

    assert result.success is False
    assert result.error_type == SMSErrorType.INVALID_PHONE
    assert "rejected" in (result.error_message or "").lower()
    assert len(mock_provider.sent_records) == 1


# ============================================================================
# 5. Mock Provider Bulk Dispatch
# ============================================================================
def test_mock_sms_provider_bulk_send():
    """Verify bulk SMS transmission across multiple recipients."""
    mock_provider = MockSMSProvider()
    messages = [
        SMSMessage(to_phone="+919876543210", body="Alert 1"),
        SMSMessage(to_phone="+919123456780", body="Alert 2"),
    ]

    results = mock_provider.send_bulk_sms(messages)

    assert len(results) == 2
    assert all(r.success for r in results)
    assert len(mock_provider.get_sent_messages()) == 2
    assert mock_provider.get_sent_messages()[0] == ("+919876543210", "Alert 1")
    assert mock_provider.get_sent_messages()[1] == ("+919123456780", "Alert 2")

    mock_provider.clear()
    assert len(mock_provider.get_sent_messages()) == 0


# ============================================================================
# 6. Phone Number Normalization - Valid Indian Formats
# ============================================================================
@pytest.mark.parametrize(
    ("raw_phone", "expected_normalized"),
    [
        ("9876543210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("+919876543210", "+919876543210"),
        ("  9876543210  ", "+919876543210"),
        ("+91 98765 43210", "+919876543210"),
        ("+91-98765-43210", "+919876543210"),
        ("098765-43210", "+919876543210"),
        ("+91.98765.43210", "+919876543210"),
        ("(+91) 9876543210", "+919876543210"),
        ("6123456789", "+916123456789"),
        ("7123456789", "+917123456789"),
        ("8123456789", "+918123456789"),
        ("9123456789", "+919123456789"),
    ],
)
def test_normalize_indian_phone_number_valid(raw_phone: str, expected_normalized: str):
    """Verify various valid input formats normalize to standard E.164 (+91XXXXXXXXXX)."""
    assert normalize_indian_phone_number(raw_phone) == expected_normalized
    assert is_valid_indian_phone_number(raw_phone) is True


# ============================================================================
# 7. Phone Number Normalization - Invalid Formats Rejected
# ============================================================================
@pytest.mark.parametrize(
    "invalid_phone",
    [
        "",
        "   ",
        "12345",
        "987654321",  # 9 digits
        "98765432101",  # 11 digits without prefix
        "+91987654321099",  # Too long
        "5876543210",  # Starts with 5 (invalid Indian mobile prefix)
        "1234567890",  # Starts with 1 (invalid)
        "0000000000",  # All zeros
        "+910000000000",
        "98765abcde",  # Letters
        "+91-9876-CALL",  # Letters
        "+14155552671",  # US country code (+1)
        "+447911123456",  # UK country code (+44)
        None,
    ],
)
def test_normalize_indian_phone_number_invalid(invalid_phone):
    """Verify invalid phone numbers raise ValueError and fail validation."""
    with pytest.raises(ValueError):
        normalize_indian_phone_number(invalid_phone)  # type: ignore[arg-type]
    assert is_valid_indian_phone_number(invalid_phone) is False  # type: ignore[arg-type]


# ============================================================================
# 8. SMSMessage Validation
# ============================================================================
def test_sms_message_validation():
    """Verify SMSMessage enforces non-empty body and validates recipient phone."""
    msg = SMSMessage(to_phone="9876543210", body="  Emergency alert!  ")
    assert msg.to_phone == "+919876543210"
    assert msg.body == "Emergency alert!"

    with pytest.raises(ValueError, match="SMS body cannot be empty"):
        SMSMessage(to_phone="9876543210", body="")

    with pytest.raises(ValueError, match="SMS body cannot be empty"):
        SMSMessage(to_phone="9876543210", body="   ")

    with pytest.raises(ValueError):
        SMSMessage(to_phone="invalid-phone", body="Emergency alert!")


# ============================================================================
# 9. Phone Number Masking Helper
# ============================================================================
def test_mask_phone_number():
    """Verify phone masking prevents PII exposure in diagnostic logs."""
    assert mask_phone_number("+919876543210") == "+919...3210"
    assert mask_phone_number("9876543210") == "9876...3210"
    assert mask_phone_number("12345") == "***"
    assert mask_phone_number("") == "***"


# ============================================================================
# 10. Provider Selection and Singleton Management
# ============================================================================
def test_sms_provider_selection_and_override():
    """Verify provider retrieval and test overrides."""
    with patch.object(settings, "SMS_PROVIDER", "mock"):
        provider = get_sms_provider()
        assert isinstance(provider, MockSMSProvider)

    # Test singleton override
    custom_mock = MockSMSProvider()
    set_sms_provider(custom_mock)
    assert get_sms_provider() is custom_mock

    set_sms_provider(None)
    with patch.object(settings, "SMS_PROVIDER", "unsupported_provider"):
        with pytest.raises(ValueError, match="Unsupported SMS provider"):
            get_sms_provider()


# ============================================================================
# 11. Dispatch with Invalid Phone Rejects Gracefully
# ============================================================================
def test_send_sms_with_invalid_phone_does_not_call_provider():
    """Verify dispatching with an invalid phone returns INVALID_PHONE without hitting provider."""
    mock_provider = MockSMSProvider()

    with patch.object(settings, "SMS_ENABLED", True):
        result = send_sms("123-bad-phone", "Alert body", provider=mock_provider)

    assert result.success is False
    assert result.error_type == SMSErrorType.INVALID_PHONE
    assert "invalid" in (result.error_message or "").lower()
    assert len(mock_provider.get_sent_messages()) == 0


# ============================================================================
# 12. Unexpected Provider Exception Handled Gracefully
# ============================================================================
def test_send_sms_unexpected_exception_handled():
    """Verify exceptions thrown by a provider are caught and mapped to PROVIDER_ERROR."""
    class CrashingProvider(BaseSMSProvider):
        def send_sms(self, message: SMSMessage) -> SMSResult:
            raise ConnectionResetError("Underlying network connection dropped")

        def send_bulk_sms(self, messages: list[SMSMessage]) -> list[SMSResult]:
            return []

    with patch.object(settings, "SMS_ENABLED", True):
        result = send_sms("+919876543210", "Alert body", provider=CrashingProvider())

    assert result.success is False
    assert result.error_type == SMSErrorType.PROVIDER_ERROR
    assert "ConnectionResetError" in (result.error_message or "") or "network" in (result.error_message or "")

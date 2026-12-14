from __future__ import annotations

import logging
import re
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

# Strips spaces, dashes, dots, and parentheses from user-provided phone inputs
_PHONE_FORMATTING_REGEX = re.compile(r"[\s\-\.\(\)]+")
# Matches valid 10-digit Indian mobile numbers starting with 6, 7, 8, or 9
_INDIAN_MOBILE_REGEX = re.compile(r"^[6-9]\d{9}$")


class SMSErrorType(str, Enum):
    """Classification of SMS delivery errors."""

    INVALID_PHONE = "INVALID_PHONE"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    TEMPORARY_FAILURE = "TEMPORARY_FAILURE"
    PROVIDER_ERROR = "PROVIDER_ERROR"


def mask_phone_number(phone: str) -> str:
    """Mask a phone number for diagnostic logging without exposing full PII.

    Example: +919876543210 -> +919...3210
    """
    if not phone or len(phone) <= 6:
        return "***"
    return f"{phone[:4]}...{phone[-4:]}"


def normalize_indian_phone_number(phone: str) -> str:
    """Normalize and validate an Indian phone number to E.164 format (+91XXXXXXXXXX).

    Valid forms accepted:
        - 10-digit standard mobile number: 9876543210 -> +919876543210
        - Number with leading 0: 09876543210 -> +919876543210
        - Number with 91 prefix: 919876543210 -> +919876543210
        - Number with +91 prefix: +919876543210 -> +919876543210
        - Any of the above containing common delimiters (spaces, hyphens, dots, parentheses)

    Raises:
        ValueError: If the number is empty, contains non-digit characters, is of invalid
                    length, does not start with an allowed Indian mobile prefix [6-9],
                    or has an unsupported international country code.
    """
    if not phone or not isinstance(phone, str) or not phone.strip():
        raise ValueError("Phone number cannot be empty or whitespace only")

    cleaned = _PHONE_FORMATTING_REGEX.sub("", phone.strip())

    if cleaned.startswith("+"):
        has_plus = True
        digits = cleaned[1:]
    else:
        has_plus = False
        digits = cleaned

    if not digits.isdigit():
        raise ValueError(f"Phone number contains invalid non-digit characters: {phone!r}")

    # Extract 10-digit national number based on prefix
    if has_plus:
        if not digits.startswith("91"):
            raise ValueError(
                f"Unsupported country code: {phone!r}. Only Indian mobile numbers (+91) are currently supported."
            )
        national_number = digits[2:]
    elif digits.startswith("91") and len(digits) == 12:
        national_number = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        national_number = digits[1:]
    elif len(digits) == 10:
        national_number = digits
    else:
        raise ValueError(
            f"Invalid phone number length for Indian mobile number: {phone!r} (expected 10 digits)"
        )

    # Validate against Indian National Numbering Plan mobile prefix [6-9]
    if not _INDIAN_MOBILE_REGEX.match(national_number):
        raise ValueError(
            f"Invalid Indian mobile number: {phone!r}. "
            "Must be a 10-digit number starting with 6, 7, 8, or 9."
        )

    return f"+91{national_number}"


def is_valid_indian_phone_number(phone: str) -> bool:
    """Check whether a phone number is a valid Indian mobile number."""
    try:
        normalize_indian_phone_number(phone)
        return True
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class SMSMessage:
    """Provider-independent SMS message payload."""

    to_phone: str
    body: str

    def __post_init__(self) -> None:
        if not self.body or not self.body.strip():
            raise ValueError("SMS body cannot be empty or whitespace only")

        # Validate and normalize recipient phone number to E.164
        normalized = normalize_indian_phone_number(self.to_phone)
        object.__setattr__(self, "to_phone", normalized)
        object.__setattr__(self, "body", self.body.strip())


@dataclass
class SMSResult:
    """Outcome of an SMS delivery operation."""

    success: bool
    to_phone: str
    message_id: str | None = None
    error_type: SMSErrorType | None = None
    error_message: str | None = None


class BaseSMSProvider(ABC):
    """Abstract interface for SMS delivery providers."""

    @abstractmethod
    def send_sms(self, message: SMSMessage) -> SMSResult:
        """Send a single SMS message."""
        pass

    @abstractmethod
    def send_bulk_sms(self, messages: list[SMSMessage]) -> list[SMSResult]:
        """Send multiple SMS messages."""
        pass


@dataclass
class MockSentSMS:
    """Inspection record captured by MockSMSProvider."""

    to_phone: str
    message: SMSMessage
    result: SMSResult


class MockSMSProvider(BaseSMSProvider):
    """Mock SMS provider for automated testing and local verification.

    Performs zero network requests and records all dispatch attempts for test assertions.
    """

    def __init__(
        self,
        *,
        simulate_failure: bool = False,
        simulated_error_type: SMSErrorType = SMSErrorType.TEMPORARY_FAILURE,
        simulated_error_message: str = "Simulated SMS delivery failure",
        simulated_invalid_phones: set[str] | None = None,
    ) -> None:
        self.simulate_failure = simulate_failure
        self.simulated_error_type = simulated_error_type
        self.simulated_error_message = simulated_error_message
        self.simulated_invalid_phones: set[str] = simulated_invalid_phones or set()
        self.sent_records: list[MockSentSMS] = []

    def send_sms(self, message: SMSMessage) -> SMSResult:
        """Mock SMS delivery recording recipient and message."""
        if self.simulate_failure:
            result = SMSResult(
                success=False,
                to_phone=message.to_phone,
                error_type=self.simulated_error_type,
                error_message=self.simulated_error_message,
            )
            self.sent_records.append(
                MockSentSMS(to_phone=message.to_phone, message=message, result=result)
            )
            return result

        if message.to_phone in self.simulated_invalid_phones:
            result = SMSResult(
                success=False,
                to_phone=message.to_phone,
                error_type=SMSErrorType.INVALID_PHONE,
                error_message=f"Phone number {mask_phone_number(message.to_phone)} rejected by telecom gateway",
            )
            self.sent_records.append(
                MockSentSMS(to_phone=message.to_phone, message=message, result=result)
            )
            return result

        msg_id = f"mock_sms_{uuid.uuid4().hex[:12]}"
        result = SMSResult(
            success=True,
            to_phone=message.to_phone,
            message_id=msg_id,
        )
        self.sent_records.append(
            MockSentSMS(to_phone=message.to_phone, message=message, result=result)
        )
        return result

    def send_bulk_sms(self, messages: list[SMSMessage]) -> list[SMSResult]:
        """Mock bulk SMS delivery recording each dispatch."""
        return [self.send_sms(msg) for msg in messages]

    def get_sent_messages(self) -> list[tuple[str, str]]:
        """Return list of (to_phone, body) tuples for convenient assertions."""
        return [(r.to_phone, r.message.body) for r in self.sent_records]

    def clear(self) -> None:
        """Clear recorded dispatch history."""
        self.sent_records.clear()


# Singleton provider instance with test override support
_sms_provider_instance: BaseSMSProvider | None = None


def get_sms_provider() -> BaseSMSProvider:
    """Retrieve the configured SMS provider instance based on application settings."""
    global _sms_provider_instance
    if _sms_provider_instance is not None:
        return _sms_provider_instance

    provider_name = getattr(settings, "SMS_PROVIDER", "mock").lower()
    if provider_name == "mock":
        _sms_provider_instance = MockSMSProvider()
        return _sms_provider_instance

    raise ValueError(
        f"Unsupported SMS provider '{provider_name}'. Only 'mock' is currently supported in this development phase."
    )


def set_sms_provider(provider: BaseSMSProvider | None) -> None:
    """Override or reset the singleton SMS provider instance for testing."""
    global _sms_provider_instance
    _sms_provider_instance = provider


def send_sms(
    to_phone: str,
    body: str,
    *,
    provider: BaseSMSProvider | None = None,
) -> SMSResult:
    """High-level SMS delivery dispatcher.

    Validates configuration, normalizes the phone number, checks the payload,
    masks the recipient in logs, and delegates to the active provider.
    """
    if not getattr(settings, "SMS_ENABLED", False):
        logger.info("SMS delivery skipped: SMS_ENABLED is False")
        return SMSResult(
            success=False,
            to_phone=to_phone,
            error_type=SMSErrorType.CONFIGURATION_ERROR,
            error_message="SMS notifications are disabled in application settings",
        )

    try:
        message = SMSMessage(to_phone=to_phone, body=body)
    except ValueError as exc:
        logger.warning(
            "SMS validation failed for %s: %s",
            mask_phone_number(to_phone),
            exc,
        )
        return SMSResult(
            success=False,
            to_phone=to_phone,
            error_type=SMSErrorType.INVALID_PHONE,
            error_message=str(exc),
        )

    active_provider = provider or get_sms_provider()
    try:
        result = active_provider.send_sms(message)
        if not result.success:
            logger.warning(
                "SMS delivery failure to %s: %s",
                mask_phone_number(result.to_phone),
                result.error_message,
            )
        else:
            logger.info(
                "SMS dispatched successfully to %s (id: %s)",
                mask_phone_number(result.to_phone),
                result.message_id,
            )
        return result
    except Exception as exc:
        logger.error(
            "Unexpected SMS provider error for %s: %s",
            mask_phone_number(to_phone),
            exc,
        )
        return SMSResult(
            success=False,
            to_phone=to_phone,
            error_type=SMSErrorType.PROVIDER_ERROR,
            error_message=str(exc),
        )


def build_sos_sms_message(
    *,
    reporter_name: str | None = None,
    latitude: Any | None = None,
    longitude: Any | None = None,
    address: str | None = None,
) -> str:
    """Construct a concise, clear SOS emergency SMS alert message.

    Includes reporter identity if available, address or coordinates if present,
    and a Google Maps location link when coordinates are valid.
    """
    lines = ["EMERGENCY ALERT!"]

    if reporter_name and reporter_name.strip():
        lines.append(f"{reporter_name.strip()} has triggered an emergency SOS alert via SWAYAM.")
    else:
        lines.append("An emergency SOS alert has been triggered via SWAYAM.")

    has_coords = False
    lat_val: float | None = None
    lng_val: float | None = None
    if latitude is not None and longitude is not None:
        try:
            lat_val = float(latitude)
            lng_val = float(longitude)
            if -90.0 <= lat_val <= 90.0 and -180.0 <= lng_val <= 180.0:
                has_coords = True
        except (ValueError, TypeError):
            has_coords = False

    if address and address.strip():
        lines.append(f"Location: {address.strip()}")
    elif has_coords and lat_val is not None and lng_val is not None:
        lines.append(f"Location: ({lat_val:.5f}, {lng_val:.5f})")

    if has_coords and lat_val is not None and lng_val is not None:
        lines.append(f"Maps: https://maps.google.com/?q={lat_val:.5f},{lng_val:.5f}")

    lines.append("Please check the SWAYAM app or contact them immediately.")
    return "\n".join(lines)


def log_sms_delivery(
    db: Any,
    *,
    recipient_phone: str,
    provider: str,
    status: SMSDeliveryStatus,
    incident_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    contact_id: uuid.UUID | None = None,
    provider_message_id: str | None = None,
    error_type: str | None = None,
    error_message: str | None = None,
) -> Any:
    """Safely persist an SMS delivery audit record without raw content or unmasked PII.

    Never raises uncaught database exceptions to caller.
    """
    from app.models.sms_log import SMSLog

    try:
        log_entry = SMSLog(
            incident_id=incident_id,
            user_id=user_id,
            contact_id=contact_id,
            recipient_phone_masked=mask_phone_number(recipient_phone),
            provider=provider[:50] if provider else "unknown",
            status=status,
            provider_message_id=provider_message_id[:255] if provider_message_id else None,
            error_type=error_type[:50] if error_type else None,
            error_message=error_message[:500] if error_message else None,
        )
        db.add(log_entry)
        db.commit()
        db.refresh(log_entry)
        return log_entry
    except Exception as exc:
        db.rollback()
        logger.warning(
            "Failed to persist SMS delivery log for %s: %s",
            mask_phone_number(recipient_phone),
            exc,
        )
        return None


def dispatch_sos_sms_task(
    incident_id: uuid.UUID,
    reporter_id: uuid.UUID,
    *,
    provider: BaseSMSProvider | None = None,
) -> list[SMSResult]:
    """Background task to retrieve emergency contacts for an SOS incident reporter
    and dispatch emergency SMS alerts using a task-owned database session.

    Handles:
    - Independent database session lifecycle (SessionLocal)
    - Validating reporter active status
    - Retrieving reporter's registered emergency contacts
    - Phone number normalization and deduplication
    - Formatting concise message with location and Google Maps link
    - Persistent delivery attempt audit logging (SMSLog)
    - Per-recipient delivery failure isolation
    - Strict PII masking in all logs
    """
    if not getattr(settings, "SMS_ENABLED", False) and provider is None:
        logger.info("SOS SMS dispatch skipped: SMS_ENABLED is False")
        return []

    from app.db.session import SessionLocal
    from app.models.enums import SMSDeliveryStatus
    from app.models.incident import Incident
    from app.models.user import EmergencyContact, User

    with SessionLocal() as task_db:
        incident = task_db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            logger.warning("SOS SMS dispatch skipped: Incident %s not found", incident_id)
            return []

        reporter = task_db.query(User).filter(User.id == reporter_id).first()
        if not reporter or not reporter.is_active:
            logger.warning("SOS SMS dispatch skipped: Reporter %s not found or inactive", reporter_id)
            return []

        contacts = (
            task_db.query(EmergencyContact)
            .filter(EmergencyContact.user_id == reporter_id)
            .order_by(EmergencyContact.created_at.asc())
            .all()
        )
        if not contacts:
            logger.info("SOS SMS dispatch skipped: No emergency contacts found for user %s", reporter_id)
            return []

        message_body = build_sos_sms_message(
            reporter_name=reporter.full_name,
            latitude=incident.latitude,
            longitude=incident.longitude,
            address=incident.address,
        )

        # Normalize phone numbers and deduplicate to prevent multiple messages to the same phone
        unique_recipients: dict[str, uuid.UUID | None] = {}
        for c in contacts:
            raw_phone = c.phone_number
            try:
                normalized = normalize_indian_phone_number(raw_phone)
                if normalized not in unique_recipients:
                    unique_recipients[normalized] = c.id
                else:
                    logger.debug(
                        "Skipping duplicate emergency contact phone %s for user %s",
                        mask_phone_number(normalized),
                        reporter_id,
                    )
            except ValueError as exc:
                logger.warning(
                    "Skipping emergency contact '%s' with invalid phone number %s: %s",
                    c.name,
                    mask_phone_number(raw_phone),
                    exc,
                )

        if not unique_recipients:
            logger.info("SOS SMS dispatch skipped: No valid emergency contact phone numbers for user %s", reporter_id)
            return []

        results: list[SMSResult] = []
        active_provider = provider or get_sms_provider()
        provider_name = getattr(settings, "SMS_PROVIDER", "mock")

        for phone, contact_id in unique_recipients.items():
            log_entry = None
            try:
                log_entry = log_sms_delivery(
                    task_db,
                    incident_id=incident.id,
                    user_id=reporter.id,
                    contact_id=contact_id,
                    recipient_phone=phone,
                    provider=provider_name,
                    status=SMSDeliveryStatus.ATTEMPTED,
                )
            except Exception as log_exc:
                logger.warning("SMS logging error for %s: %s", mask_phone_number(phone), log_exc)

            try:
                res = send_sms(to_phone=phone, body=message_body, provider=active_provider)
                results.append(res)
                if log_entry:
                    try:
                        if res.success:
                            log_entry.status = SMSDeliveryStatus.SENT
                            log_entry.provider_message_id = res.message_id
                        else:
                            log_entry.status = SMSDeliveryStatus.FAILED
                            log_entry.error_type = res.error_type.value if res.error_type else None
                            log_entry.error_message = res.error_message
                        task_db.commit()
                    except Exception as update_exc:
                        task_db.rollback()
                        logger.warning("Failed to update SMS delivery log: %s", update_exc)
            except Exception as exc:
                logger.error(
                    "Unexpected error dispatching SOS SMS to %s: %s",
                    mask_phone_number(phone),
                    exc,
                )
                err_res = SMSResult(
                    success=False,
                    to_phone=phone,
                    error_type=SMSErrorType.PROVIDER_ERROR,
                    error_message=str(exc),
                )
                results.append(err_res)
                if log_entry:
                    try:
                        log_entry.status = SMSDeliveryStatus.FAILED
                        log_entry.error_type = SMSErrorType.PROVIDER_ERROR.value
                        log_entry.error_message = str(exc)
                        task_db.commit()
                    except Exception as update_exc:
                        task_db.rollback()
                        logger.warning("Failed to update SMS delivery log: %s", update_exc)

        return results


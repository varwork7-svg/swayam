from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

# Keys strictly forbidden in push data payloads to protect user privacy
FORBIDDEN_DATA_KEYS: frozenset[str] = frozenset({
    "password",
    "secret",
    "token",
    "medical",
    "contact_phone",
    "emergency_contacts",
    "credentials",
})


class PushErrorType(str, Enum):
    """Classification of push notification delivery errors."""

    TEMPORARY_FAILURE = "TEMPORARY_FAILURE"
    INVALID_TOKEN = "INVALID_TOKEN"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    PROVIDER_ERROR = "PROVIDER_ERROR"


def mask_token(token: str) -> str:
    """Mask a device token for secure logging without exposing full tokens."""
    if not token or len(token) <= 8:
        return "***"
    return f"{token[:4]}...{token[-4:]}"


def mask_tokens(tokens: list[str]) -> list[str]:
    """Mask a list of device tokens for secure logging."""
    return [mask_token(t) for t in tokens]


@dataclass(frozen=True)
class PushMessage:
    """Provider-independent push notification message payload."""

    title: str
    body: str
    data: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.title or not self.title.strip():
            raise ValueError("Push message title cannot be empty")
        if not self.body or not self.body.strip():
            raise ValueError("Push message body cannot be empty")

        # Validate that data keys contain only strings and no forbidden sensitive fields
        sanitized_data: dict[str, str] = {}
        for k, v in self.data.items():
            key_lower = k.lower()
            if any(forbidden in key_lower for forbidden in FORBIDDEN_DATA_KEYS):
                raise ValueError(f"Sensitive key '{k}' is forbidden in push data payload")
            sanitized_data[str(k)] = str(v)
        # Re-assign sanitized data dict if needed (frozen dataclass bypass via object.__setattr__)
        object.__setattr__(self, "data", sanitized_data)


@dataclass
class PushResult:
    """Outcome of a push delivery operation across targeted tokens."""

    success: bool
    targeted_count: int = 0
    sent_count: int = 0
    failed_count: int = 0
    invalid_tokens: list[str] = field(default_factory=list)
    temporary_failures: list[str] = field(default_factory=list)
    error_type: PushErrorType | None = None
    error_message: str | None = None


class BasePushProvider(ABC):
    """Abstract interface for mobile push delivery providers."""

    @abstractmethod
    def send_push(self, tokens: list[str], message: PushMessage) -> PushResult:
        """Send a push message to one or more device tokens."""
        pass


@dataclass
class MockSentRecord:
    """Inspection record stored by MockPushProvider."""

    tokens: list[str]
    message: PushMessage
    result: PushResult


class MockPushProvider(BasePushProvider):
    """Mock push provider for automated testing and local verification.

    Performs zero network requests and records all dispatch attempts for test inspection.
    """

    def __init__(
        self,
        *,
        simulate_failure: bool = False,
        simulated_error_type: PushErrorType = PushErrorType.TEMPORARY_FAILURE,
        simulated_error_message: str = "Simulated delivery failure",
        simulated_invalid_tokens: set[str] | None = None,
    ) -> None:
        self.simulate_failure = simulate_failure
        self.simulated_error_type = simulated_error_type
        self.simulated_error_message = simulated_error_message
        self.simulated_invalid_tokens: set[str] = simulated_invalid_tokens or set()
        self.sent_records: list[MockSentRecord] = []

    def send_push(self, tokens: list[str], message: PushMessage) -> PushResult:
        """Mock push delivery recording tokens and message."""
        if not tokens:
            return PushResult(
                success=True,
                targeted_count=0,
                sent_count=0,
                failed_count=0,
            )

        if self.simulate_failure:
            result = PushResult(
                success=False,
                targeted_count=len(tokens),
                sent_count=0,
                failed_count=len(tokens),
                temporary_failures=list(tokens),
                error_type=self.simulated_error_type,
                error_message=self.simulated_error_message,
            )
            self.sent_records.append(MockSentRecord(tokens=list(tokens), message=message, result=result))
            return result

        invalid: list[str] = [t for t in tokens if t in self.simulated_invalid_tokens]
        sent: list[str] = [t for t in tokens if t not in self.simulated_invalid_tokens]

        is_success = len(invalid) == 0
        error_type = PushErrorType.INVALID_TOKEN if invalid else None
        error_msg = f"{len(invalid)} token(s) invalid or unregistered" if invalid else None

        result = PushResult(
            success=is_success,
            targeted_count=len(tokens),
            sent_count=len(sent),
            failed_count=len(invalid),
            invalid_tokens=invalid,
            error_type=error_type,
            error_message=error_msg,
        )
        self.sent_records.append(MockSentRecord(tokens=list(tokens), message=message, result=result))
        return result

    def get_sent_messages(self) -> list[tuple[list[str], PushMessage]]:
        """Return list of (tokens, message) tuples for assertions."""
        return [(r.tokens, r.message) for r in self.sent_records]

    def clear(self) -> None:
        """Clear recorded dispatch history."""
        self.sent_records.clear()


MAX_FCM_BATCH_SIZE: int = 500


class FirebasePushProvider(BasePushProvider):
    """Real Firebase Cloud Messaging (FCM) push notification provider.

    Uses the firebase-admin SDK to deliver messages via FCM v1 API.
    Supports single-batch and multi-batch multicast dispatch for any token volume,
    automatic per-token result translation, safe error classification, and isolation.
    """

    def __init__(self, *, credentials_path: str | None = None) -> None:
        self.credentials_path = credentials_path
        self._app: Any = None

    def _get_or_initialize_app(self) -> Any:
        """Lazily initialize or retrieve the Firebase Admin App instance."""
        import firebase_admin
        from firebase_admin import credentials

        if self._app is not None:
            return self._app

        try:
            self._app = firebase_admin.get_app()
            return self._app
        except ValueError:
            pass

        cred_path = self.credentials_path or getattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
        if cred_path:
            import os
            resolved_path = os.path.abspath(cred_path) if not os.path.isabs(cred_path) else cred_path
            if not os.path.exists(resolved_path):
                raise FileNotFoundError(f"Firebase credentials file not found: {cred_path}")
            cred = credentials.Certificate(resolved_path)
            self._app = firebase_admin.initialize_app(cred)
        else:
            self._app = firebase_admin.initialize_app()

        return self._app

    @staticmethod
    def _classify_token_error(exc: Exception | None) -> tuple[PushErrorType, bool, bool]:
        """Classify a per-token error from SendResponse.

        Returns: (error_type, is_invalid, is_temporary)
        """
        if exc is None:
            return (PushErrorType.PROVIDER_ERROR, False, True)

        from firebase_admin import exceptions as fb_exceptions, messaging

        if isinstance(exc, messaging.UnregisteredError):
            return (PushErrorType.INVALID_TOKEN, True, False)

        exc_str = str(exc).lower()
        error_code = getattr(exc, "code", "")

        if error_code == "UNREGISTERED" or "registration-token-not-registered" in exc_str:
            return (PushErrorType.INVALID_TOKEN, True, False)

        if isinstance(exc, fb_exceptions.InvalidArgumentError):
            if "registration token" in exc_str and any(term in exc_str for term in ("invalid", "not a valid", "malformed")):
                return (PushErrorType.INVALID_TOKEN, True, False)
            return (PushErrorType.CONFIGURATION_ERROR, False, False)

        if isinstance(exc, messaging.SenderIdMismatchError):
            return (PushErrorType.CONFIGURATION_ERROR, False, False)

        if isinstance(exc, (messaging.QuotaExceededError, fb_exceptions.ResourceExhaustedError)):
            return (PushErrorType.TEMPORARY_FAILURE, False, True)

        if isinstance(exc, (messaging.ThirdPartyAuthError, fb_exceptions.UnauthenticatedError, fb_exceptions.PermissionDeniedError)):
            return (PushErrorType.CONFIGURATION_ERROR, False, False)

        if isinstance(exc, (fb_exceptions.UnavailableError, fb_exceptions.DeadlineExceededError, fb_exceptions.InternalError)):
            return (PushErrorType.TEMPORARY_FAILURE, False, True)

        return (PushErrorType.PROVIDER_ERROR, False, True)

    @staticmethod
    def _classify_batch_error(exc: Exception) -> tuple[PushErrorType, bool]:
        """Classify an exception raised at the batch request level."""
        from firebase_admin import exceptions as fb_exceptions, messaging

        if isinstance(exc, (messaging.QuotaExceededError, fb_exceptions.ResourceExhaustedError, fb_exceptions.UnavailableError, fb_exceptions.DeadlineExceededError)):
            return (PushErrorType.TEMPORARY_FAILURE, True)
        if isinstance(exc, (fb_exceptions.UnauthenticatedError, fb_exceptions.PermissionDeniedError, fb_exceptions.InvalidArgumentError)):
            return (PushErrorType.CONFIGURATION_ERROR, False)
        return (PushErrorType.PROVIDER_ERROR, True)

    def send_push(self, tokens: list[str], message: PushMessage) -> PushResult:
        """Send push notifications using Firebase Cloud Messaging."""
        if not tokens:
            return PushResult(success=True, targeted_count=0, sent_count=0, failed_count=0)

        try:
            app = self._get_or_initialize_app()
        except FileNotFoundError as exc:
            logger.error("Firebase credentials file missing: %s", exc)
            return PushResult(
                success=False,
                targeted_count=len(tokens),
                sent_count=0,
                failed_count=len(tokens),
                error_type=PushErrorType.CONFIGURATION_ERROR,
                error_message=f"Firebase credentials not found: {exc}",
            )
        except Exception as exc:
            logger.error("Failed to initialize Firebase Admin SDK: %s", exc)
            return PushResult(
                success=False,
                targeted_count=len(tokens),
                sent_count=0,
                failed_count=len(tokens),
                error_type=PushErrorType.CONFIGURATION_ERROR,
                error_message=f"Firebase initialization failed: {exc}",
            )

        from firebase_admin import exceptions as fb_exceptions, messaging

        total_targeted = len(tokens)
        total_sent = 0
        total_failed = 0
        invalid_tokens: list[str] = []
        temporary_failures: list[str] = []
        last_error_type: PushErrorType | None = None
        last_error_message: str | None = None

        # Split into batches of up to MAX_FCM_BATCH_SIZE (500)
        batches = [tokens[i : i + MAX_FCM_BATCH_SIZE] for i in range(0, len(tokens), MAX_FCM_BATCH_SIZE)]

        for batch_tokens in batches:
            multicast_msg = messaging.MulticastMessage(
                tokens=batch_tokens,
                notification=messaging.Notification(
                    title=message.title,
                    body=message.body,
                ),
                data=message.data,
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        channel_id="emergency_alerts",
                        priority="high",
                        default_sound=True,
                    ),
                ),
            )

            try:
                batch_response: messaging.BatchResponse = messaging.send_each_for_multicast(
                    multicast_msg,
                    app=app,
                )
            except fb_exceptions.FirebaseError as exc:
                logger.error("FCM batch send error for %d tokens (%s): %s", len(batch_tokens), mask_tokens(batch_tokens[:3]), exc)
                batch_err_type, is_temp = self._classify_batch_error(exc)
                total_failed += len(batch_tokens)
                if is_temp:
                    temporary_failures.extend(batch_tokens)
                last_error_type = batch_err_type
                last_error_message = str(exc)
                continue
            except Exception as exc:
                logger.error("Unexpected FCM send error for %d tokens (%s): %s", len(batch_tokens), mask_tokens(batch_tokens[:3]), exc)
                total_failed += len(batch_tokens)
                temporary_failures.extend(batch_tokens)
                last_error_type = PushErrorType.PROVIDER_ERROR
                last_error_message = str(exc)
                continue

            for token, resp in zip(batch_tokens, batch_response.responses):
                if resp.success:
                    total_sent += 1
                else:
                    total_failed += 1
                    err_type, is_invalid, is_temp = self._classify_token_error(resp.exception)
                    if is_invalid:
                        invalid_tokens.append(token)
                    elif is_temp:
                        temporary_failures.append(token)
                    last_error_type = err_type
                    if resp.exception:
                        last_error_message = str(resp.exception)

        success = (total_failed == 0)
        overall_error_type = None if success else (
            PushErrorType.INVALID_TOKEN if invalid_tokens and not temporary_failures else
            (last_error_type or PushErrorType.PROVIDER_ERROR)
        )

        logger.info(
            "FCM multicast dispatch completed: %d sent, %d failed out of %d targeted token(s)",
            total_sent,
            total_failed,
            total_targeted,
        )

        return PushResult(
            success=success,
            targeted_count=total_targeted,
            sent_count=total_sent,
            failed_count=total_failed,
            invalid_tokens=invalid_tokens,
            temporary_failures=temporary_failures,
            error_type=overall_error_type,
            error_message=last_error_message if not success else None,
        )


# Singleton provider instance with test override support
_push_provider_instance: BasePushProvider | None = None


def get_push_provider() -> BasePushProvider:
    """Retrieve the configured push provider instance based on application settings."""
    global _push_provider_instance
    if _push_provider_instance is not None:
        return _push_provider_instance

    provider_name = getattr(settings, "PUSH_PROVIDER", "mock").lower()
    if provider_name == "mock":
        _push_provider_instance = MockPushProvider()
        return _push_provider_instance
    if provider_name == "firebase":
        _push_provider_instance = FirebasePushProvider()
        return _push_provider_instance

    raise ValueError(f"Unsupported push provider '{provider_name}'. Only 'mock' and 'firebase' are currently supported.")


def set_push_provider(provider: BasePushProvider | None) -> None:
    """Override or reset the singleton push provider instance for testing."""
    global _push_provider_instance
    _push_provider_instance = provider


def send_push_notification(
    tokens: list[str],
    *,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
    provider: BasePushProvider | None = None,
) -> PushResult:
    """High-level push delivery dispatcher.

    Validates configuration, constructs PushMessage, ensures sensitive data is excluded,
    masks tokens in log output, and delegates to the active provider.
    """
    if not getattr(settings, "PUSH_ENABLED", False):
        logger.info("Push delivery skipped: PUSH_ENABLED is False")
        return PushResult(
            success=False,
            targeted_count=len(tokens),
            sent_count=0,
            failed_count=len(tokens),
            error_type=PushErrorType.CONFIGURATION_ERROR,
            error_message="Push notifications are disabled in application settings",
        )

    if not tokens:
        return PushResult(
            success=True,
            targeted_count=0,
            sent_count=0,
            failed_count=0,
        )

    message = PushMessage(
        title=title,
        body=body,
        data=data or {},
    )

    active_provider = provider or get_push_provider()
    try:
        result = active_provider.send_push(tokens, message)
        if not result.success:
            logger.warning(
                "Push delivery warning for %d tokens (%s): %s",
                len(tokens),
                mask_tokens(tokens[:3]),
                result.error_message,
            )
        return result
    except Exception as exc:
        logger.error(
            "Unexpected push provider error for %d tokens: %s",
            len(tokens),
            exc,
        )
        return PushResult(
            success=False,
            targeted_count=len(tokens),
            sent_count=0,
            failed_count=len(tokens),
            error_type=PushErrorType.PROVIDER_ERROR,
            error_message=str(exc),
        )


def get_active_available_volunteer_user_ids(
    db: Any,
    *,
    exclude_user_id: uuid.UUID | None = None,
) -> list[uuid.UUID]:
    """Retrieve user IDs of active users who are available volunteer responders.

    Filters for:
    - User.is_active is True
    - User.role == UserRole.VOLUNTEER
    - Volunteer.is_available is True
    - Optional exclusion of a specific user ID (e.g. reporting user)
    """
    from app.models.enums import UserRole
    from app.models.user import User
    from app.models.volunteer import Volunteer

    query = (
        db.query(Volunteer.user_id)
        .join(User, Volunteer.user_id == User.id)
        .filter(
            Volunteer.is_available.is_(True),
            User.is_active.is_(True),
            User.role == UserRole.VOLUNTEER,
        )
    )
    if exclude_user_id is not None:
        query = query.filter(Volunteer.user_id != exclude_user_id)

    return [row[0] for row in query.all()]


def get_emergency_contact_user_ids(
    db: Any,
    reporter_id: uuid.UUID,
) -> list[uuid.UUID]:
    """Retrieve user IDs of active, registered SWAYAM users who are listed as
    emergency contacts for the given reporter.

    Requirements:
    - Queries the reporter's emergency contacts from the database.
    - Normalizes phone numbers using project normalization utilities and handles country codes safely.
    - Handles invalid or unparseable phone numbers gracefully without failing.
    - Matches only active, registered user accounts (User.is_active is True).
    - Excludes the reporter's own user ID.
    - Deduplicates matching user IDs.
    - Queries only the fields necessary for matching.
    """
    from app.models.user import EmergencyContact, User
    from app.services.sms_service import normalize_indian_phone_number

    contact_phones = (
        db.query(EmergencyContact.phone_number)
        .filter(EmergencyContact.user_id == reporter_id)
        .all()
    )
    if not contact_phones:
        return []

    candidate_phones: set[str] = set()
    for (raw_phone,) in contact_phones:
        if not raw_phone or not isinstance(raw_phone, str) or not raw_phone.strip():
            continue
        cleaned = raw_phone.strip()
        candidate_phones.add(cleaned)

        # Try normalizing with normalize_indian_phone_number
        try:
            normalized = normalize_indian_phone_number(cleaned)
            candidate_phones.add(normalized)
            if normalized.startswith("+91") and len(normalized) == 13:
                candidate_phones.add(normalized[3:])
                candidate_phones.add(f"0{normalized[3:]}")
        except ValueError:
            # Fallback for non-standard or international numbers
            digits_only = "".join(c for c in cleaned if c.isdigit() or c == "+")
            if digits_only:
                candidate_phones.add(digits_only)

    if not candidate_phones:
        return []

    matched_users = (
        db.query(User.id)
        .filter(
            User.phone_number.in_(list(candidate_phones)),
            User.is_active.is_(True),
            User.id != reporter_id,
        )
        .all()
    )

    return list(dict.fromkeys(row[0] for row in matched_users))


def dispatch_push_to_users_task(
    user_ids: list[uuid.UUID],
    *,
    title: str,
    body: str,
    data: dict[str, str],
) -> PushResult:
    """Background task to query tokens for the given users, dispatch push notifications,
    and prune any returned invalid tokens using a task-owned database session.

    Safely filters out inactive users and deduplicates device tokens.
    """
    unique_user_ids = list(dict.fromkeys(user_ids))
    if not unique_user_ids:
        return PushResult(success=True, targeted_count=0, sent_count=0, failed_count=0)

    # Use a fresh, task-owned database session isolated from the request session
    from app.db.session import SessionLocal
    from app.models.device_token import DeviceToken
    from app.models.user import User

    with SessionLocal() as task_db:
        records = (
            task_db.query(DeviceToken)
            .join(User, DeviceToken.user_id == User.id)
            .filter(
                DeviceToken.user_id.in_(unique_user_ids),
                User.is_active.is_(True),
            )
            .all()
        )
        tokens = list(dict.fromkeys(r.token for r in records))
        if not tokens:
            logger.info("Push dispatch skipped: No registered device tokens found for %d user(s)", len(unique_user_ids))
            return PushResult(success=True, targeted_count=0, sent_count=0, failed_count=0)

        result = send_push_notification(
            tokens,
            title=title,
            body=body,
            data=data,
        )

        # Cleanup explicitly invalid/unregistered tokens
        if result.invalid_tokens:
            try:
                task_db.query(DeviceToken).filter(
                    DeviceToken.token.in_(result.invalid_tokens)
                ).delete(synchronize_session=False)
                task_db.commit()
                logger.info("Purged %d invalid device token(s)", len(result.invalid_tokens))
            except Exception as cleanup_exc:
                task_db.rollback()
                logger.warning("Failed to purge invalid device tokens: %s", cleanup_exc)

        return result


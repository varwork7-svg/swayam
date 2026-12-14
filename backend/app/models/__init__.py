"""SQLAlchemy ORM models package.

All models are imported here to register with the canonical DeclarativeBase
and make them available for Alembic autodiscovery.
"""
from app.db.base import Base
from app.models.assignment import IncidentAssignment
from app.models.enums import (
    AssignmentStatus,
    DevicePlatform,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    MediaType,
    NotificationType,
    SMSDeliveryStatus,
    UserRole,
)
from app.models.audit_log import AdminAuditLog
from app.models.credential import UserCredential
from app.models.device_token import DeviceToken
from app.models.incident import Incident
from app.models.media import IncidentMedia
from app.models.notification import Notification
from app.models.sms_log import SMSLog
from app.models.user import EmergencyContact, User
from app.models.volunteer import Volunteer

__all__ = [
    "Base",
    "UserRole",
    "IncidentType",
    "IncidentSeverity",
    "IncidentStatus",
    "AssignmentStatus",
    "MediaType",
    "NotificationType",
    "DevicePlatform",
    "SMSDeliveryStatus",
    "User",
    "UserCredential",
    "EmergencyContact",
    "Volunteer",
    "Incident",
    "IncidentAssignment",
    "IncidentMedia",
    "Notification",
    "DeviceToken",
    "SMSLog",
    "AdminAuditLog",
]

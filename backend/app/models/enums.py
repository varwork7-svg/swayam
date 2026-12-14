from enum import Enum


class UserRole(str, Enum):
    """User role types within SWAYAM."""
    CITIZEN = "CITIZEN"
    VOLUNTEER = "VOLUNTEER"
    ADMIN = "ADMIN"


class IncidentType(str, Enum):
    """Types of emergency incidents."""
    FIRE = "FIRE"
    ROAD_ACCIDENT = "ROAD_ACCIDENT"
    FLOOD = "FLOOD"
    MEDICAL_EMERGENCY = "MEDICAL_EMERGENCY"
    CRIME = "CRIME"
    BUILDING_COLLAPSE = "BUILDING_COLLAPSE"
    OTHER = "OTHER"


class IncidentSeverity(str, Enum):
    """Severity / urgency levels of an incident."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class IncidentStatus(str, Enum):
    """Lifecycle status of an incident report."""
    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"


class AssignmentStatus(str, Enum):
    """Status of responder/volunteer assignment to an incident."""
    ASSIGNED = "ASSIGNED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class MediaType(str, Enum):
    """Types of media attachments uploaded for incident verification."""
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"


class NotificationType(str, Enum):
    """Event types that trigger system notifications."""
    INCIDENT_CREATED = "INCIDENT_CREATED"
    INCIDENT_ASSIGNED = "INCIDENT_ASSIGNED"
    INCIDENT_STATUS_UPDATED = "INCIDENT_STATUS_UPDATED"
    SOS_ALERT = "SOS_ALERT"


class DevicePlatform(str, Enum):
    """Client platforms supported for mobile push notifications."""
    ANDROID = "ANDROID"
    IOS = "IOS"


class SMSDeliveryStatus(str, Enum):
    """Lifecycle status of an SMS delivery attempt."""
    QUEUED = "QUEUED"
    ATTEMPTED = "ATTEMPTED"
    SENT = "SENT"
    FAILED = "FAILED"
    CONFIRMED = "CONFIRMED"



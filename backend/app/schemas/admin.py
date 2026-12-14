from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    AssignmentStatus,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    UserRole,
)
from app.schemas.contact import EmergencyContactResponse
from app.schemas.media import IncidentMediaResponse

T = TypeVar("T")


def mask_phone_number(phone: str | None) -> str:
    """Mask sensitive phone number for overview listings (e.g., +91 98*** **210)."""
    if not phone or len(phone) < 6:
        return "***"
    if len(phone) <= 8:
        return f"{phone[:2]}***{phone[-2:]}"
    return f"{phone[:5]}***{phone[-3:]}"


# ============================================================================
# Generic Pagination Wrapper
# ============================================================================
class AdminPagedResponse(BaseModel, Generic[T]):
    """Standardized paginated list response wrapper."""
    items: list[T]
    total: int = Field(..., ge=0, description="Total number of matching records")
    page: int = Field(..., ge=1, description="Current 1-based page number")
    page_size: int = Field(..., ge=1, le=100, description="Items per page")
    total_pages: int = Field(..., ge=0, description="Total number of pages")


# ============================================================================
# Audit Log Schemas
# ============================================================================
class AdminAuditLogItem(BaseModel):
    """Administrative action audit record."""
    id: uuid.UUID
    admin_id: uuid.UUID | None
    admin_name: str | None = None
    action: str
    target_type: str
    target_id: uuid.UUID
    details: str | None = None
    reason: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Incident Administration Schemas
# ============================================================================
class AdminIncidentAssignmentDetail(BaseModel):
    """Detailed assignment record for incident inspection."""
    id: uuid.UUID
    volunteer_id: uuid.UUID
    volunteer_name: str
    volunteer_phone: str
    status: AssignmentStatus
    notes: str | None = None
    assigned_at: datetime
    responded_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class AdminIncidentListItem(BaseModel):
    """Incident summary schema optimized for administrative table display."""
    id: uuid.UUID
    title: str | None = None
    description: str | None = None
    incident_type: IncidentType | None = None
    severity: IncidentSeverity
    operational_priority: IncidentSeverity = IncidentSeverity.MEDIUM
    ai_suggested_severity: IncidentSeverity | None = None
    is_severity_discrepancy: bool = False
    estimated_volunteers_needed: int | None = None
    dispatched_volunteers_count: int | None = None
    volunteer_matching_status: str | None = None
    status: IncidentStatus
    latitude: float
    longitude: float
    address: str | None = None
    reporter_id: uuid.UUID | None = None
    reporter_name: str | None = None
    reporter_phone_masked: str | None = None
    is_sos: bool = False
    media_count: int = 0
    assigned_volunteers_count: int = 0
    assigned_volunteer_names: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminIncidentDetail(BaseModel):
    """Comprehensive incident inspection schema including reporter, media, and timeline."""
    id: uuid.UUID
    title: str | None = None
    description: str | None = None
    incident_type: IncidentType | None = None
    severity: IncidentSeverity
    operational_priority: IncidentSeverity = IncidentSeverity.MEDIUM
    ai_suggested_severity: IncidentSeverity | None = None
    ai_severity_confidence: float | None = None
    ai_severity_reasoning: str | None = None
    ai_severity_factors: list[str] = Field(default_factory=list)
    ai_severity_status: str | None = None
    ai_severity_processed_at: datetime | None = None
    is_severity_discrepancy: bool = False
    estimated_volunteers_needed: int | None = None
    dispatched_volunteers_count: int | None = None
    volunteer_matching_status: str | None = None
    volunteer_matching_metadata: dict[str, Any] | None = None
    status: IncidentStatus
    latitude: float
    longitude: float
    address: str | None = None
    reporter_id: uuid.UUID | None = None
    reporter_name: str | None = None
    reporter_phone: str | None = None
    reporter_email: str | None = None
    is_sos: bool = False
    assignments: list[AdminIncidentAssignmentDetail] = Field(default_factory=list)
    media: list[IncidentMediaResponse] = Field(default_factory=list)
    notifications_count: int = 0
    audit_logs: list[AdminAuditLogItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminIncidentStatusUpdate(BaseModel):
    """Schema for administrator status override."""
    status: IncidentStatus = Field(..., description="Target incident status")
    reason: str | None = Field(default=None, max_length=500, description="Administrative justification or note")


class AdminIncidentPriorityOverride(BaseModel):
    """Schema for administrator operational priority override with mandatory audit reason."""
    operational_priority: IncidentSeverity = Field(
        ...,
        description="Target operational dispatch priority (LOW, MEDIUM, HIGH, CRITICAL)",
    )
    reason: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Mandatory administrative justification or reason for overriding priority",
    )


class AdminIncidentAssign(BaseModel):
    """Schema for manual administrator volunteer dispatch."""
    volunteer_id: uuid.UUID = Field(..., description="Target volunteer ID")
    notes: str | None = Field(default=None, max_length=500, description="Dispatcher dispatch instructions")
    reason: str | None = Field(default=None, max_length=500, description="Administrative assignment justification")


class AdminVolunteerRedispatchRequest(BaseModel):
    """Schema for administrator triggering volunteer re-dispatch."""
    additional_count: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Override or supplemental count of volunteers to match and alert",
    )
    reason: str | None = Field(
        default=None,
        max_length=500,
        description="Administrative justification for volunteer re-dispatch",
    )


class AdminVolunteerRedispatchResponse(BaseModel):
    """Outcome of volunteer re-dispatch execution."""
    incident_id: uuid.UUID
    newly_dispatched_count: int
    total_dispatched_count: int
    matching_status: str
    metadata: dict[str, Any] = Field(default_factory=dict)


# ============================================================================
# User Administration Schemas
# ============================================================================
class AdminUserListItem(BaseModel):
    """User roster item for administrative directory."""
    id: uuid.UUID
    full_name: str
    phone_number_masked: str
    email: str | None = None
    role: UserRole
    is_active: bool
    reported_incidents_count: int = 0
    emergency_contacts_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminUserDetail(BaseModel):
    """Detailed user profile inspection schema."""
    id: uuid.UUID
    full_name: str
    phone_number: str
    email: str | None = None
    role: UserRole
    is_active: bool
    emergency_contacts: list[EmergencyContactResponse] = Field(default_factory=list)
    reported_incidents_count: int = 0
    audit_logs: list[AdminAuditLogItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminUserStatusUpdate(BaseModel):
    """Schema for activating or deactivating a user account."""
    is_active: bool = Field(..., description="Target account active status")
    reason: str | None = Field(default=None, max_length=500, description="Reason for suspension or reactivation")


# ============================================================================
# Volunteer Administration Schemas
# ============================================================================
class AdminVolunteerListItem(BaseModel):
    """Volunteer responder profile item for fleet monitoring."""
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    phone_number_masked: str
    email: str | None = None
    is_available: bool
    is_user_active: bool
    current_latitude: float | None = None
    current_longitude: float | None = None
    active_assignments_count: int = 0
    completed_assignments_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminVolunteerDetail(BaseModel):
    """Comprehensive volunteer inspection schema including mission history."""
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    phone_number: str
    email: str | None = None
    is_available: bool
    is_user_active: bool
    current_latitude: float | None = None
    current_longitude: float | None = None
    active_assignments_count: int = 0
    completed_assignments_count: int = 0
    assignments: list[AdminIncidentAssignmentDetail] = Field(default_factory=list)
    audit_logs: list[AdminAuditLogItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminVolunteerAvailabilityUpdate(BaseModel):
    """Schema for overriding volunteer availability."""
    is_available: bool = Field(..., description="Target availability status")
    reason: str | None = Field(default=None, max_length=500, description="Administrative override reason")


# ============================================================================
# Statistics & Analytics Schemas
# ============================================================================
class AdminStatsOverview(BaseModel):
    """Top-level administration KPI counters."""
    total_incidents: int = Field(..., ge=0)
    active_emergencies: int = Field(..., ge=0)
    pending_incidents: int = Field(..., ge=0)
    assigned_incidents: int = Field(..., ge=0)
    in_progress_incidents: int = Field(..., ge=0)
    resolved_incidents: int = Field(..., ge=0)
    cancelled_incidents: int = Field(..., ge=0)
    sos_incidents: int = Field(..., ge=0)
    total_users: int = Field(..., ge=0)
    total_citizens: int = Field(..., ge=0)
    total_volunteers: int = Field(..., ge=0)
    available_volunteers: int = Field(..., ge=0)


class AdminDailyTrendItem(BaseModel):
    """Daily incident timeline data point."""
    date: str = Field(..., description="ISO Date string YYYY-MM-DD")
    total: int = Field(..., ge=0)
    resolved: int = Field(..., ge=0)
    sos: int = Field(..., ge=0)
    regular: int = Field(default=0, ge=0)
    day_label: str = Field(default="", description="Short label, e.g. '24 Oct'")


class AdminIncidentStats(BaseModel):
    """Analytical distributions and response latency metrics."""
    type_distribution: dict[str, int] = Field(default_factory=dict)
    severity_distribution: dict[str, int] = Field(default_factory=dict)
    status_distribution: dict[str, int] = Field(default_factory=dict)
    daily_trends: list[AdminDailyTrendItem] = Field(default_factory=list)
    avg_assignment_time_seconds: float = Field(default=0.0, ge=0.0)
    avg_resolution_time_seconds: float = Field(default=0.0, ge=0.0)
    period_label: str = Field(default="Last 30 Days", description="Label for active time window")
    month: int | None = None
    year: int | None = None
    total_incidents_period: int = Field(default=0, ge=0)
    total_sos_period: int = Field(default=0, ge=0)

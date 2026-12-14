from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType


class IncidentBase(BaseModel):
    """Base schema containing core incident attributes."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Short summary title of the emergency incident",
    )
    description: str | None = Field(
        default=None,
        description="Detailed description of the incident circumstances",
    )
    incident_type: IncidentType | None = Field(
        default=None,
        description="Category / classification of the incident",
    )
    severity: IncidentSeverity = Field(
        default=IncidentSeverity.MEDIUM,
        description="Urgency / severity level of the incident",
    )
    latitude: Decimal = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Latitude coordinate (-90 to 90)",
    )
    longitude: Decimal = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Longitude coordinate (-180 to 180)",
    )
    address: str | None = Field(
        default=None,
        description="Human-readable physical address or landmark",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("Incident title must not be empty or whitespace only")
        return v


class IncidentCreate(IncidentBase):
    """Schema for reporting / creating a new incident.

    The status is automatically set to PENDING by the backend upon creation.
    Reporter ID and timestamps are assigned server-side.
    """

    pass


class SOSCreate(BaseModel):
    """Schema for triggering an emergency SOS alert.

    Client provides only current geographic coordinates.
    All classification, severity, status, title, and ownership attributes
    are enforced server-side.
    """

    latitude: Decimal = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Current latitude coordinate (-90 to 90)",
    )
    longitude: Decimal = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Current longitude coordinate (-180 to 180)",
    )


class IncidentUpdate(BaseModel):
    """Schema for updating an existing incident.

    Supports partial updates. At least one field must be provided.
    Client cannot update id, reporter_id, created_at, or updated_at.
    """

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Updated incident summary title",
    )
    description: str | None = Field(
        default=None,
        description="Updated detailed description",
    )
    incident_type: IncidentType | None = Field(
        default=None,
        description="Updated incident category",
    )
    severity: IncidentSeverity | None = Field(
        default=None,
        description="Updated severity level",
    )
    status: IncidentStatus | None = Field(
        default=None,
        description="Updated lifecycle status",
    )
    latitude: Decimal | None = Field(
        default=None,
        ge=-90.0,
        le=90.0,
        description="Updated latitude coordinate (-90 to 90)",
    )
    longitude: Decimal | None = Field(
        default=None,
        ge=-180.0,
        le=180.0,
        description="Updated longitude coordinate (-180 to 180)",
    )
    address: str | None = Field(
        default=None,
        description="Updated address or location landmark",
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("Incident title must not be empty or whitespace only")
        return v

    @model_validator(mode="after")
    def check_at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update")
        return self


class IncidentResponse(IncidentBase):
    """Full incident response schema serialized from database entity."""

    id: uuid.UUID
    status: IncidentStatus
    operational_priority: IncidentSeverity = IncidentSeverity.MEDIUM
    reporter_id: uuid.UUID | None = None
    ai_suggested_severity: IncidentSeverity | None = None
    ai_severity_confidence: float | None = None
    ai_severity_reasoning: str | None = None
    ai_severity_factors: list[str] | None = None
    ai_severity_status: str | None = None
    ai_severity_processed_at: datetime | None = None
    is_severity_discrepancy: bool = False
    estimated_volunteers_needed: int | None = None
    dispatched_volunteers_count: int | None = None
    volunteer_matching_status: str | None = None
    volunteer_matching_metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class IncidentBriefResponse(BaseModel):
    """Compact incident response schema suitable for lists and maps."""

    id: uuid.UUID
    title: str | None = None
    incident_type: IncidentType | None = None
    severity: IncidentSeverity
    operational_priority: IncidentSeverity = IncidentSeverity.MEDIUM
    ai_suggested_severity: IncidentSeverity | None = None
    is_severity_discrepancy: bool = False
    estimated_volunteers_needed: int | None = None
    dispatched_volunteers_count: int | None = None
    volunteer_matching_status: str | None = None
    status: IncidentStatus
    latitude: Decimal
    longitude: Decimal
    address: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class IncidentStatusUpdate(BaseModel):
    """Schema for updating incident status by an assigned volunteer or admin."""

    status: IncidentStatus = Field(
        ...,
        description="Target lifecycle status (e.g. IN_PROGRESS, RESOLVED)",
    )


class IncidentSeverityPreviewRequest(BaseModel):
    """Schema for real-time pre-submission severity preview analysis."""

    title: str | None = Field(
        default=None,
        max_length=255,
        description="Draft incident title",
    )
    description: str | None = Field(
        default=None,
        description="Draft incident description",
    )
    incident_type: IncidentType | None = Field(
        default=None,
        description="Selected incident type",
    )
    image_category: str | None = Field(
        default=None,
        description="Visual classifier category output if an image was analyzed",
    )
    image_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence of visual classification",
    )


class IncidentSeverityPreviewResponse(BaseModel):
    """Schema returned by the severity preview analysis endpoint."""

    suggested_severity: IncidentSeverity = Field(
        ...,
        description="Recommended severity level",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence estimate",
    )
    status: str = Field(
        ...,
        description="Execution status (SUCCESS, FALLBACK, UNAVAILABLE, FAILED)",
    )
    reasoning: str = Field(
        ...,
        description="Diagnostic explanation for the recommendation",
    )
    risk_factors: list[str] = Field(
        default_factory=list,
        description="Extracted key risk factors",
    )
    analysis_source: str = Field(
        ...,
        description="Engine source (LOCAL_RULE_BASED, GEMINI_ONLINE, FALLBACK)",
    )
    is_critical_override: bool = Field(
        default=False,
        description="True if critical hazard safeguard was engaged",
    )


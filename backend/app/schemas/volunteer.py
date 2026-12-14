"""Pydantic schemas for volunteer self-service operations."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class VolunteerLocationUpdate(BaseModel):
    """Schema for volunteer mobile location sync."""

    latitude: Decimal = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Volunteer current latitude coordinate (-90 to 90)",
    )
    longitude: Decimal = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Volunteer current longitude coordinate (-180 to 180)",
    )


class VolunteerAvailabilityUpdate(BaseModel):
    """Schema for volunteer on-duty availability toggle."""

    is_available: bool = Field(
        ...,
        description="True if on-duty and ready to respond, False if off-duty",
    )


class VolunteerProfileResponse(BaseModel):
    """Schema representing the current volunteer's operational state."""

    id: uuid.UUID
    user_id: uuid.UUID
    is_available: bool
    current_latitude: float | None = None
    current_longitude: float | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class EmergencyContactBase(BaseModel):
    """Base emergency contact schema containing common attributes."""

    name: str = Field(
        ...,
        max_length=255,
        description="Full display name of the emergency contact",
    )
    phone_number: str = Field(
        ...,
        max_length=32,
        description="Primary emergency contact phone number",
    )
    relationship: str | None = Field(
        default=None,
        max_length=100,
        description="Optional relationship to the user (e.g., Parent, Spouse, Sibling, Friend)",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Contact name must not be empty or whitespace only")
        return v

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Phone number must not be empty or whitespace only")
        return v


class EmergencyContactCreate(EmergencyContactBase):
    """Schema for adding a new emergency contact."""

    pass


class EmergencyContactUpdate(BaseModel):
    """Schema for updating an existing emergency contact.

    Supports partial updates. At least one field must be provided.
    """

    name: str | None = Field(
        default=None,
        max_length=255,
        description="Updated contact display name",
    )
    phone_number: str | None = Field(
        default=None,
        max_length=32,
        description="Updated phone number",
    )
    relationship: str | None = Field(
        default=None,
        max_length=100,
        description="Updated relationship or null to clear",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            raise ValueError("Contact name cannot be null")
        if not v.strip():
            raise ValueError("Contact name must not be empty or whitespace only")
        return v

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str | None) -> str | None:
        if v is None:
            raise ValueError("Phone number cannot be null")
        if not v.strip():
            raise ValueError("Phone number must not be empty or whitespace only")
        return v

    @model_validator(mode="after")
    def check_at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update")
        return self


class EmergencyContactResponse(EmergencyContactBase):
    """Public emergency contact response schema serialized from database entity."""

    id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

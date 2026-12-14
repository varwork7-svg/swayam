from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.models.enums import DevicePlatform


class DeviceTokenRegisterRequest(BaseModel):
    """Request schema for registering or updating a device push token."""

    token: str = Field(
        ...,
        min_length=1,
        max_length=512,
        description="Push notification device token from client provider",
    )
    platform: DevicePlatform = Field(
        ...,
        description="Client device platform (ANDROID or IOS)",
    )

    @field_validator("token")
    @classmethod
    def validate_token(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Token cannot be empty or whitespace only")
        return stripped


class DeviceTokenRegisterResponse(BaseModel):
    """Response confirming successful registration of device token."""

    message: str = "Device token registered successfully"
    platform: DevicePlatform


class DeviceTokenDeregisterResponse(BaseModel):
    """Response confirming successful deregistration of device token."""

    message: str = "Device token deregistered successfully"

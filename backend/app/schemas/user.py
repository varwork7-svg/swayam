import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import UserRole

EMAIL_REGEX = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")


class UserBase(BaseModel):
    """Base user schema containing common profile attributes."""
    full_name: str = Field(..., min_length=2, max_length=255, description="Full display name")
    phone_number: str = Field(..., min_length=7, max_length=32, description="Primary contact phone number")
    email: str | None = Field(default=None, max_length=255, description="Optional email address")

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str | None) -> str | None:
        if v is not None:
            v = v.strip().lower()
            if not EMAIL_REGEX.match(v):
                raise ValueError("Invalid email format")
        return v


class UserCreate(UserBase):
    """Schema for public user registration."""
    password: str = Field(..., min_length=8, max_length=128, description="Plaintext password")
    role: UserRole = Field(default=UserRole.CITIZEN, description="Requested role (CITIZEN or VOLUNTEER)")

    @field_validator("role")
    @classmethod
    def validate_registration_role(cls, v: UserRole) -> UserRole:
        """Prevent self-registration as ADMIN."""
        if v == UserRole.ADMIN:
            raise ValueError("Administrator registration is not permitted via public registration")
        return v


class UserLogin(BaseModel):
    """Schema for user login credentials."""
    identifier: str = Field(..., description="User phone number or email address")
    password: str = Field(..., min_length=1, description="Account password")


class UserResponse(UserBase):
    """Public user profile response schema without sensitive credentials."""
    id: uuid.UUID
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

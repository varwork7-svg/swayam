from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, UUID, func
from sqlalchemy.orm import Mapped, mapped_column, relationship as orm_relationship

from app.db.base import Base
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.credential import UserCredential
    from app.models.device_token import DeviceToken
    from app.models.incident import Incident
    from app.models.media import IncidentMedia
    from app.models.notification import Notification
    from app.models.volunteer import Volunteer


class User(Base):
    """Core user account representing citizens, volunteers, and administrators."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    phone_number: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        nullable=False,
    )
    email: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True,
    )
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum"),
        nullable=False,
        default=UserRole.CITIZEN,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    credentials: Mapped[UserCredential | None] = orm_relationship(
        "UserCredential",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    emergency_contacts: Mapped[list[EmergencyContact]] = orm_relationship(
        "EmergencyContact",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    volunteer_profile: Mapped[Volunteer | None] = orm_relationship(
        "Volunteer",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    reported_incidents: Mapped[list[Incident]] = orm_relationship(
        "Incident",
        back_populates="reporter",
    )
    uploaded_media: Mapped[list[IncidentMedia]] = orm_relationship(
        "IncidentMedia",
        back_populates="uploader",
    )
    notifications: Mapped[list[Notification]] = orm_relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    device_tokens: Mapped[list[DeviceToken]] = orm_relationship(
        "DeviceToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )



class EmergencyContact(Base):
    """Emergency contacts associated with a user."""

    __tablename__ = "emergency_contacts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    phone_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )
    relationship: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user: Mapped[User] = orm_relationship(
        "User",
        back_populates="emergency_contacts",
    )

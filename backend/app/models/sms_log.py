from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, String, UUID, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import SMSDeliveryStatus

if TYPE_CHECKING:
    from app.models.incident import Incident
    from app.models.user import EmergencyContact, User


class SMSLog(Base):
    """Persistent audit log of SMS delivery attempts and provider statuses.

    Avoids storing sensitive raw message content or unmasked PII.
    """

    __tablename__ = "sms_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("emergency_contacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    recipient_phone_masked: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    status: Mapped[SMSDeliveryStatus] = mapped_column(
        Enum(SMSDeliveryStatus, name="sms_delivery_status_enum"),
        nullable=False,
        default=SMSDeliveryStatus.ATTEMPTED,
        index=True,
    )
    provider_message_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    error_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    error_message: Mapped[str | None] = mapped_column(
        String(500),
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
    incident: Mapped[Incident | None] = relationship(
        "Incident",
    )
    user: Mapped[User | None] = relationship(
        "User",
    )
    contact: Mapped[EmergencyContact | None] = relationship(
        "EmergencyContact",
    )

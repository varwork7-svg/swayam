from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, JSON, Numeric, String, Text, UUID, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType

if TYPE_CHECKING:
    from app.models.assignment import IncidentAssignment
    from app.models.media import IncidentMedia
    from app.models.notification import Notification
    from app.models.user import User


class Incident(Base):
    """Emergency incident report."""

    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    title: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    incident_type: Mapped[IncidentType | None] = mapped_column(
        Enum(IncidentType, name="incident_type_enum"),
        nullable=True,
        index=True,
    )
    severity: Mapped[IncidentSeverity] = mapped_column(
        Enum(IncidentSeverity, name="incident_severity_enum"),
        nullable=False,
        default=IncidentSeverity.MEDIUM,
        index=True,
    )
    operational_priority: Mapped[IncidentSeverity] = mapped_column(
        Enum(IncidentSeverity, name="incident_severity_enum"),
        nullable=False,
        default=IncidentSeverity.MEDIUM,
        index=True,
    )
    # AI Severity Advisory Fields (Advisory only: does not overwrite severity)
    ai_suggested_severity: Mapped[IncidentSeverity | None] = mapped_column(
        Enum(IncidentSeverity, name="incident_severity_enum"),
        nullable=True,
        index=True,
    )
    ai_severity_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    ai_severity_reasoning: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    ai_severity_factors: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    ai_severity_status: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    ai_severity_processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Phase 14: Volunteer matching and dispatch telemetry
    estimated_volunteers_needed: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    dispatched_volunteers_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    volunteer_matching_status: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    volunteer_matching_metadata: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    status: Mapped[IncidentStatus] = mapped_column(
        Enum(IncidentStatus, name="incident_status_enum"),
        nullable=False,
        default=IncidentStatus.PENDING,
        index=True,
    )
    latitude: Mapped[Decimal] = mapped_column(
        Numeric(10, 7),
        nullable=False,
    )
    longitude: Mapped[Decimal] = mapped_column(
        Numeric(10, 7),
        nullable=False,
    )
    address: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    reporter: Mapped[User | None] = relationship(
        "User",
        back_populates="reported_incidents",
    )
    assignments: Mapped[list[IncidentAssignment]] = relationship(
        "IncidentAssignment",
        back_populates="incident",
        cascade="all, delete-orphan",
    )
    media: Mapped[list[IncidentMedia]] = relationship(
        "IncidentMedia",
        back_populates="incident",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list[Notification]] = relationship(
        "Notification",
        back_populates="incident",
    )

    @property
    def is_severity_discrepancy(self) -> bool:
        """Indicates significant discrepancy between citizen-reported and AI-assessed severity."""
        if not self.ai_suggested_severity:
            return False
        return (
            self.severity in (IncidentSeverity.LOW, IncidentSeverity.MEDIUM)
            and self.ai_suggested_severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL)
        ) or (
            self.severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL)
            and self.ai_suggested_severity == IncidentSeverity.LOW
        )

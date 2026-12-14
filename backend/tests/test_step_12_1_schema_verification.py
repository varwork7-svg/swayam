from __future__ import annotations

import uuid
from datetime import datetime, timezone
import pytest
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.audit_log import AdminAuditLog
from app.models.enums import (
    AssignmentStatus,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    UserRole,
)
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogItem,
    AdminDailyTrendItem,
    AdminIncidentAssign,
    AdminIncidentAssignmentDetail,
    AdminIncidentDetail,
    AdminIncidentListItem,
    AdminIncidentStats,
    AdminIncidentStatusUpdate,
    AdminPagedResponse,
    AdminStatsOverview,
    AdminUserDetail,
    AdminUserListItem,
    AdminUserStatusUpdate,
    AdminVolunteerAvailabilityUpdate,
    AdminVolunteerDetail,
    AdminVolunteerListItem,
    mask_phone_number,
)


@pytest.fixture
def db():
    """Database session fixture."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_admin_audit_logs_table_exists(db: Session):
    """Verify that admin_audit_logs table exists in database with all expected columns."""
    inspector = inspect(db.get_bind())
    tables = inspector.get_table_names()
    assert "admin_audit_logs" in tables

    columns = {col["name"]: col for col in inspector.get_columns("admin_audit_logs")}
    expected_cols = [
        "id",
        "admin_id",
        "action",
        "target_type",
        "target_id",
        "details",
        "reason",
        "created_at",
    ]
    for col_name in expected_cols:
        assert col_name in columns, f"Column '{col_name}' missing in admin_audit_logs"


def test_admin_audit_log_crud_and_relationship(db: Session):
    """Verify AdminAuditLog ORM model can be persisted, queried, and linked to admin user."""
    # Create test admin user
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    admin_user = User(
        full_name="Audit Test Admin",
        phone_number=unique_phone,
        email=f"admin_{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(admin_user)
    db.flush()

    target_incident_id = uuid.uuid4()
    audit_entry = AdminAuditLog(
        admin_id=admin_user.id,
        action="INCIDENT_STATUS_OVERRIDE",
        target_type="INCIDENT",
        target_id=target_incident_id,
        details='{"old_status": "PENDING", "new_status": "RESOLVED"}',
        reason="Verified resolution on dispatch console",
    )
    db.add(audit_entry)
    db.commit()

    # Query back
    fetched = db.query(AdminAuditLog).filter(AdminAuditLog.id == audit_entry.id).first()
    assert fetched is not None
    assert fetched.admin_id == admin_user.id
    assert fetched.admin.full_name == "Audit Test Admin"
    assert fetched.action == "INCIDENT_STATUS_OVERRIDE"
    assert fetched.target_id == target_incident_id
    assert fetched.created_at is not None

    # Cleanup
    db.delete(audit_entry)
    db.delete(admin_user)
    db.commit()


def test_phone_number_masking():
    """Verify phone masking logic handles various string lengths securely."""
    assert mask_phone_number(None) == "***"
    assert mask_phone_number("") == "***"
    assert mask_phone_number("12345") == "***"
    assert mask_phone_number("+919876543210") == "+9198***210"
    assert mask_phone_number("12345678") == "12***78"


def test_admin_schemas_instantiation():
    """Verify all admin schemas instantiate, validate, and serialize properly."""
    item_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    # Incident list item
    inc_item = AdminIncidentListItem(
        id=item_id,
        title="Chemical Spill",
        description="Hazardous material spill",
        incident_type=IncidentType.OTHER,
        severity=IncidentSeverity.CRITICAL,
        status=IncidentStatus.PENDING,
        latitude=19.0760,
        longitude=72.8777,
        address="Bandra, Mumbai",
        reporter_id=uuid.uuid4(),
        reporter_name="Citizen Reporter",
        reporter_phone_masked="+9198***210",
        is_sos=True,
        media_count=2,
        assigned_volunteers_count=0,
        assigned_volunteer_names=[],
        created_at=now,
        updated_at=now,
    )
    assert inc_item.is_sos is True
    assert inc_item.severity == IncidentSeverity.CRITICAL

    # Paged response
    paged = AdminPagedResponse[AdminIncidentListItem](
        items=[inc_item],
        total=1,
        page=1,
        page_size=20,
        total_pages=1,
    )
    assert len(paged.items) == 1
    assert paged.total == 1

    # Overview stats
    stats = AdminStatsOverview(
        total_incidents=10,
        active_emergencies=3,
        pending_incidents=1,
        assigned_incidents=1,
        in_progress_incidents=1,
        resolved_incidents=6,
        cancelled_incidents=1,
        sos_incidents=2,
        total_users=50,
        total_citizens=40,
        total_volunteers=9,
        available_volunteers=5,
    )
    assert stats.total_incidents == 10
    assert stats.available_volunteers == 5

    # Incident stats & latency
    inc_stats = AdminIncidentStats(
        type_distribution={"FIRE": 4, "ROAD_ACCIDENT": 3},
        severity_distribution={"CRITICAL": 2, "HIGH": 3, "MEDIUM": 5},
        status_distribution={"RESOLVED": 6, "PENDING": 1},
        daily_trends=[AdminDailyTrendItem(date="2026-10-15", total=5, resolved=3, sos=1)],
        avg_assignment_time_seconds=145.5,
        avg_resolution_time_seconds=920.0,
    )
    assert inc_stats.avg_assignment_time_seconds == 145.5
    assert len(inc_stats.daily_trends) == 1

    # Mutations
    status_update = AdminIncidentStatusUpdate(status=IncidentStatus.RESOLVED, reason="False alarm")
    assert status_update.status == IncidentStatus.RESOLVED

    assign_update = AdminIncidentAssign(volunteer_id=uuid.uuid4(), notes="Immediate dispatch")
    assert assign_update.notes == "Immediate dispatch"

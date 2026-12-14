from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType, UserRole
from app.models.user import User
from app.schemas.admin import (
    AdminIncidentAssign,
    AdminIncidentDetail,
    AdminIncidentListItem,
    AdminIncidentPriorityOverride,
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
    AdminVolunteerRedispatchRequest,
    AdminVolunteerRedispatchResponse,
)
from app.services.admin_service import AdminService
from app.services.push_service import dispatch_push_to_users_task

router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


# ============================================================================
# Incidents Read-Only Endpoints
# ============================================================================
@router.get(
    "/incidents",
    response_model=AdminPagedResponse[AdminIncidentListItem],
    summary="List and filter all emergency incidents (Admin)",
)
def list_all_incidents(
    db: Annotated[Session, Depends(get_db)],
    status: Annotated[IncidentStatus | None, Query(description="Filter by lifecycle status")] = None,
    severity: Annotated[IncidentSeverity | None, Query(description="Filter by severity level")] = None,
    incident_type: Annotated[IncidentType | None, Query(description="Filter by incident category")] = None,
    search: Annotated[str | None, Query(description="Search title, description, address, or reporter")] = None,
    start_date: Annotated[datetime | None, Query(description="Filter by start date (inclusive)")] = None,
    end_date: Annotated[datetime | None, Query(description="Filter by end date (inclusive)")] = None,
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
) -> AdminPagedResponse[AdminIncidentListItem]:
    """Retrieve paginated incidents with multi-criteria filtering, phone masking, and responder info."""
    return AdminService.list_incidents(
        db,
        status=status,
        severity=severity,
        incident_type=incident_type,
        search=search,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/incidents/{incident_id}",
    response_model=AdminIncidentDetail,
    summary="Inspect incident details, assignment timeline, and media (Admin)",
)
def get_incident_inspection(
    incident_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
) -> AdminIncidentDetail:
    """Retrieve full incident details, media attachments, responder assignments, and audit logs."""
    detail = AdminService.get_incident_detail(db, incident_id=incident_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )
    return detail


# ============================================================================
# Users Read-Only Endpoints
# ============================================================================
@router.get(
    "/users",
    response_model=AdminPagedResponse[AdminUserListItem],
    summary="List all users with roles and status (Admin)",
)
def list_all_users(
    db: Annotated[Session, Depends(get_db)],
    role: Annotated[UserRole | None, Query(description="Filter by user role")] = None,
    is_active: Annotated[bool | None, Query(description="Filter by active/suspended status")] = None,
    search: Annotated[str | None, Query(description="Search name, phone, or email")] = None,
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
) -> AdminPagedResponse[AdminUserListItem]:
    """Retrieve paginated user directory with role filters, masked phones, and incident counts."""
    return AdminService.list_users(
        db,
        role=role,
        is_active=is_active,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/users/{user_id}",
    response_model=AdminUserDetail,
    summary="Inspect user profile, contacts, and audit history (Admin)",
)
def get_user_inspection(
    user_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserDetail:
    """Retrieve detailed user profile, unmasked contact info, emergency contacts, and audit history."""
    detail = AdminService.get_user_detail(db, user_id=user_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return detail


# ============================================================================
# Volunteer Read-Only Endpoints
# ============================================================================
@router.get(
    "/volunteers",
    response_model=AdminPagedResponse[AdminVolunteerListItem],
    summary="List all volunteers with availability and active status (Admin)",
)
def list_all_volunteers(
    db: Annotated[Session, Depends(get_db)],
    is_available: Annotated[bool | None, Query(description="Filter by availability status")] = None,
    search: Annotated[str | None, Query(description="Search volunteer name, phone, or email")] = None,
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
) -> AdminPagedResponse[AdminVolunteerListItem]:
    """Retrieve paginated volunteer roster with availability indicators, coordinates, and assignment counts."""
    return AdminService.list_volunteers(
        db,
        is_available=is_available,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/volunteers/{volunteer_id}",
    response_model=AdminVolunteerDetail,
    summary="Inspect volunteer responder profile, mission history, and audit trail (Admin)",
)
def get_volunteer_inspection(
    volunteer_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
) -> AdminVolunteerDetail:
    """Retrieve detailed volunteer responder profile, unmasked contact info, mission history, and audits."""
    detail = AdminService.get_volunteer_detail(db, volunteer_id=volunteer_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Volunteer profile not found",
        )
    return detail


# ============================================================================
# Analytics & KPI Aggregates Endpoints
# ============================================================================
@router.get(
    "/stats/overview",
    response_model=AdminStatsOverview,
    summary="Get high-level system summary KPI metrics (Admin)",
)
def get_dashboard_stats_overview(
    db: Annotated[Session, Depends(get_db)],
) -> AdminStatsOverview:
    """Retrieve top-level incident, user, and volunteer counts computed via database aggregations."""
    return AdminService.get_stats_overview(db)


@router.get(
    "/stats/incidents",
    response_model=AdminIncidentStats,
    summary="Get incident analytics distributions, daily trends, and response latency (Admin)",
)
def get_dashboard_incident_stats(
    db: Annotated[Session, Depends(get_db)],
    days: Annotated[int, Query(ge=1, le=365, description="Rolling time window in days")] = 30,
    month_offset: Annotated[int, Query(description="Relative month offset (0=current/rolling, -1=last month, etc.)")] = 0,
    month: Annotated[int | None, Query(ge=1, le=12, description="Target calendar month")] = None,
    year: Annotated[int | None, Query(ge=2020, le=2100, description="Target calendar year")] = None,
) -> AdminIncidentStats:
    """Retrieve category breakdowns, daily time-series trends with SOS breakdown, and latency metrics."""
    return AdminService.get_incident_stats(
        db,
        days=days,
        month_offset=month_offset,
        month=month,
        year=year,
    )


# ============================================================================
# Administrative Mutations & Audit Logging Endpoints
# ============================================================================
@router.patch(
    "/incidents/{incident_id}/status",
    response_model=AdminIncidentDetail,
    summary="Override incident status with audit logging (Admin)",
)
def override_incident_status(
    incident_id: uuid.UUID,
    status_in: AdminIncidentStatusUpdate,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminIncidentDetail:
    """Update incident status, reconcile active assignments, log audit action, and dispatch push alerts."""
    incident, volunteer_user_ids = AdminService.update_incident_status(
        db,
        incident_id=incident_id,
        status_in=status_in,
        admin_user=current_user,
    )

    # Schedule push alerts to involved volunteers & reporter
    push_recipients: list[uuid.UUID] = list(volunteer_user_ids)
    if incident.reporter_id:
        push_recipients.append(incident.reporter_id)
    push_recipients = list(dict.fromkeys(push_recipients))

    if push_recipients:
        background_tasks.add_task(
            dispatch_push_to_users_task,
            user_ids=push_recipients,
            title="Incident Status Updated",
            body=f"Incident '{incident.title or 'Emergency'}' status has been set to {status_in.status.value}.",
            data={
                "incident_id": str(incident.id),
                "event_type": "INCIDENT_STATUS_UPDATED",
                "status": status_in.status.value,
            },
        )

    detail = AdminService.get_incident_detail(db, incident_id=incident.id)
    assert detail is not None
    return detail


@router.patch(
    "/incidents/{incident_id}/priority",
    response_model=AdminIncidentDetail,
    summary="Override incident operational priority with audit log (Admin)",
)
def override_incident_priority(
    incident_id: uuid.UUID,
    priority_in: AdminIncidentPriorityOverride,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminIncidentDetail:
    """Override incident operational dispatch priority, recording actor, change, and justification.

    Preserves citizen-reported severity untouched; updates operational triage priority.
    """
    incident = AdminService.override_incident_priority(
        db,
        incident_id=incident_id,
        priority_in=priority_in,
        admin_user=current_user,
    )
    detail = AdminService.get_incident_detail(db, incident_id=incident.id)
    assert detail is not None
    return detail


@router.post(
    "/incidents/{incident_id}/assign",
    response_model=AdminIncidentDetail,
    summary="Manually dispatch volunteer to incident with audit log (Admin)",
)
def manually_assign_volunteer(
    incident_id: uuid.UUID,
    assign_in: AdminIncidentAssign,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminIncidentDetail:
    """Assign an available volunteer responder to an emergency incident with audit log and push dispatch."""
    incident, vol_user_id = AdminService.assign_volunteer(
        db,
        incident_id=incident_id,
        assign_in=assign_in,
        admin_user=current_user,
    )

    # Schedule push notification to assigned volunteer and reporter
    recipients = [vol_user_id]
    if incident.reporter_id:
        recipients.append(incident.reporter_id)

    background_tasks.add_task(
        dispatch_push_to_users_task,
        user_ids=list(dict.fromkeys(recipients)),
        title="Incident Assigned by Admin",
        body=f"You have been assigned to incident '{incident.title or 'Emergency'}'.",
        data={
            "incident_id": str(incident.id),
            "event_type": "INCIDENT_ASSIGNED",
        },
    )

    detail = AdminService.get_incident_detail(db, incident_id=incident.id)
    assert detail is not None
    return detail


@router.post(
    "/incidents/{incident_id}/redispatch-volunteers",
    response_model=AdminVolunteerRedispatchResponse,
    summary="Re-evaluate volunteer demand or dispatch additional nearest volunteers (Admin)",
)
def redispatch_volunteers(
    incident_id: uuid.UUID,
    redispatch_in: AdminVolunteerRedispatchRequest,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminVolunteerRedispatchResponse:
    """Re-evaluate volunteer demand or trigger additional nearest-N dispatch excluding previously alerted responders."""
    incident, new_vol_user_ids = AdminService.redispatch_volunteers(
        db,
        incident_id=incident_id,
        redispatch_in=redispatch_in,
        admin_user=current_user,
    )

    # Schedule push delivery for newly dispatched volunteers
    if new_vol_user_ids:
        incident_type_label = (
            incident.incident_type.value
            if incident.incident_type is not None
            else "emergency"
        )
        severity_str = (
            incident.severity.value
            if incident.severity is not None
            else "MEDIUM"
        )
        background_tasks.add_task(
            dispatch_push_to_users_task,
            user_ids=new_vol_user_ids,
            title="Emergency Incident Dispatch",
            body=f"Additional assistance requested for {incident_type_label} incident: '{incident.title or 'Emergency'}'.",
            data={
                "incident_id": str(incident.id),
                "event_type": "INCIDENT_CREATED",
                "severity": severity_str,
            },
        )

    return AdminVolunteerRedispatchResponse(
        incident_id=incident.id,
        newly_dispatched_count=len(new_vol_user_ids),
        total_dispatched_count=incident.dispatched_volunteers_count or len(new_vol_user_ids),
        matching_status=incident.volunteer_matching_status or "UNKNOWN",
        metadata=incident.volunteer_matching_metadata or {},
    )



@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserDetail,
    summary="Toggle user active status with lockout guard and audit log (Admin)",
)
def toggle_user_active_status(
    user_id: uuid.UUID,
    status_in: AdminUserStatusUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserDetail:
    """Activate or deactivate a user account with self-lockout prevention and audit log."""
    updated_user = AdminService.update_user_status(
        db,
        user_id=user_id,
        status_in=status_in,
        admin_user=current_user,
    )
    detail = AdminService.get_user_detail(db, user_id=updated_user.id)
    assert detail is not None
    return detail


@router.patch(
    "/volunteers/{volunteer_id}/availability",
    response_model=AdminVolunteerDetail,
    summary="Override volunteer availability status with audit log (Admin)",
)
def override_volunteer_availability(
    volunteer_id: uuid.UUID,
    status_in: AdminVolunteerAvailabilityUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminVolunteerDetail:
    """Override a volunteer responder's availability toggle with audit logging."""
    updated_vol = AdminService.update_volunteer_availability(
        db,
        volunteer_id=volunteer_id,
        status_in=status_in,
        admin_user=current_user,
    )
    detail = AdminService.get_volunteer_detail(db, volunteer_id=updated_vol.id)
    assert detail is not None
    return detail

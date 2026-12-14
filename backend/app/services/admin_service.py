import json
import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import Date, and_, case, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.assignment import IncidentAssignment
from app.models.audit_log import AdminAuditLog
from app.models.enums import (
    AssignmentStatus,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    NotificationType,
    UserRole,
)
from app.models.incident import Incident
from app.models.media import IncidentMedia
from app.models.notification import Notification
from app.models.user import EmergencyContact, User
from app.models.volunteer import Volunteer
from app.schemas.admin import (
    AdminAuditLogItem,
    AdminDailyTrendItem,
    AdminIncidentAssign,
    AdminIncidentAssignmentDetail,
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
    mask_phone_number,
)
from app.schemas.contact import EmergencyContactResponse
from app.schemas.media import IncidentMediaResponse
from app.services.notification_service import create_notification
from app.services.volunteer_matching_service import VolunteerMatchingService


def is_sos_incident(inc: Incident) -> bool:
    """Determine whether an incident is an emergency SOS alert."""
    if inc.title and "SOS" in inc.title.upper():
        return True
    if inc.severity == IncidentSeverity.CRITICAL and inc.incident_type == IncidentType.OTHER:
        return True
    return False


class AdminService:
    """Service layer executing administrative queries, aggregations, and audits."""

    # ========================================================================
    # Incidents Queries
    # ========================================================================
    @staticmethod
    def list_incidents(
        db: Session,
        *,
        status: IncidentStatus | None = None,
        severity: IncidentSeverity | None = None,
        incident_type: IncidentType | None = None,
        search: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminPagedResponse[AdminIncidentListItem]:
        """Query incidents with filtering, deterministic ordering, and server-side pagination."""
        query = db.query(Incident).options(
            joinedload(Incident.reporter),
            joinedload(Incident.assignments).joinedload(IncidentAssignment.volunteer).joinedload(Volunteer.user),
            joinedload(Incident.media),
        )

        if status is not None:
            query = query.filter(Incident.status == status)
        if severity is not None:
            query = query.filter(Incident.severity == severity)
        if incident_type is not None:
            query = query.filter(Incident.incident_type == incident_type)
        if start_date is not None:
            query = query.filter(Incident.created_at >= start_date)
        if end_date is not None:
            query = query.filter(Incident.created_at <= end_date)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.join(Incident.reporter, isouter=True).filter(
                or_(
                    Incident.title.ilike(term),
                    Incident.description.ilike(term),
                    Incident.address.ilike(term),
                    User.phone_number.ilike(term),
                    User.full_name.ilike(term),
                )
            )

        total = query.distinct().count()
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size

        records: Sequence[Incident] = (
            query.distinct()
            .order_by(Incident.created_at.desc(), Incident.id.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        items: list[AdminIncidentListItem] = []
        for inc in records:
            assigned_names: list[str] = []
            for a in inc.assignments:
                if a.volunteer and a.volunteer.user and a.status in (
                    AssignmentStatus.ASSIGNED,
                    AssignmentStatus.ACCEPTED,
                    AssignmentStatus.IN_PROGRESS,
                ):
                    assigned_names.append(a.volunteer.user.full_name)

            items.append(
                AdminIncidentListItem(
                    id=inc.id,
                    title=inc.title,
                    description=inc.description,
                    incident_type=inc.incident_type,
                    severity=inc.severity,
                    operational_priority=inc.operational_priority,
                    ai_suggested_severity=inc.ai_suggested_severity,
                    is_severity_discrepancy=inc.is_severity_discrepancy,
                    estimated_volunteers_needed=inc.estimated_volunteers_needed,
                    dispatched_volunteers_count=inc.dispatched_volunteers_count,
                    volunteer_matching_status=inc.volunteer_matching_status,
                    status=inc.status,
                    latitude=float(inc.latitude),
                    longitude=float(inc.longitude),
                    address=inc.address,
                    reporter_id=inc.reporter_id,
                    reporter_name=inc.reporter.full_name if inc.reporter else None,
                    reporter_phone_masked=mask_phone_number(inc.reporter.phone_number) if inc.reporter else None,
                    is_sos=is_sos_incident(inc),
                    media_count=len(inc.media),
                    assigned_volunteers_count=len(assigned_names),
                    assigned_volunteer_names=assigned_names,
                    created_at=inc.created_at,
                    updated_at=inc.updated_at,
                )
            )

        return AdminPagedResponse[AdminIncidentListItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def get_incident_detail(db: Session, *, incident_id: uuid.UUID) -> AdminIncidentDetail | None:
        """Retrieve full incident inspection details, assignment timeline, media, and audit trail."""
        inc = (
            db.query(Incident)
            .options(
                joinedload(Incident.reporter),
                joinedload(Incident.assignments).joinedload(IncidentAssignment.volunteer).joinedload(Volunteer.user),
                joinedload(Incident.media),
            )
            .filter(Incident.id == incident_id)
            .first()
        )
        if not inc:
            return None

        # Build detailed assignment timeline
        assignment_details: list[AdminIncidentAssignmentDetail] = []
        for a in inc.assignments:
            vol_name = a.volunteer.user.full_name if a.volunteer and a.volunteer.user else "Unknown Volunteer"
            vol_phone = a.volunteer.user.phone_number if a.volunteer and a.volunteer.user else "N/A"
            assignment_details.append(
                AdminIncidentAssignmentDetail(
                    id=a.id,
                    volunteer_id=a.volunteer_id,
                    volunteer_name=vol_name,
                    volunteer_phone=vol_phone,
                    status=a.status,
                    notes=a.notes,
                    assigned_at=a.assigned_at,
                    responded_at=a.responded_at,
                    completed_at=a.completed_at,
                )
            )

        # Count notifications
        notif_count = (
            db.query(Notification)
            .filter(Notification.incident_id == inc.id)
            .count()
        )

        # Fetch audit logs
        audit_records = (
            db.query(AdminAuditLog)
            .options(joinedload(AdminAuditLog.admin))
            .filter(
                AdminAuditLog.target_type == "INCIDENT",
                AdminAuditLog.target_id == inc.id,
            )
            .order_by(AdminAuditLog.created_at.desc())
            .all()
        )
        audit_items = [
            AdminAuditLogItem(
                id=log.id,
                admin_id=log.admin_id,
                admin_name=log.admin.full_name if log.admin else None,
                action=log.action,
                target_type=log.target_type,
                target_id=log.target_id,
                details=log.details,
                reason=log.reason,
                created_at=log.created_at,
            )
            for log in audit_records
        ]

        # Convert media
        media_items = [IncidentMediaResponse.model_validate(m) for m in inc.media]

        return AdminIncidentDetail(
            id=inc.id,
            title=inc.title,
            description=inc.description,
            incident_type=inc.incident_type,
            severity=inc.severity,
            operational_priority=inc.operational_priority,
            ai_suggested_severity=inc.ai_suggested_severity,
            ai_severity_confidence=inc.ai_severity_confidence,
            ai_severity_reasoning=inc.ai_severity_reasoning,
            ai_severity_factors=inc.ai_severity_factors or [],
            ai_severity_status=inc.ai_severity_status,
            ai_severity_processed_at=inc.ai_severity_processed_at,
            is_severity_discrepancy=inc.is_severity_discrepancy,
            estimated_volunteers_needed=inc.estimated_volunteers_needed,
            dispatched_volunteers_count=inc.dispatched_volunteers_count,
            volunteer_matching_status=inc.volunteer_matching_status,
            volunteer_matching_metadata=inc.volunteer_matching_metadata,
            status=inc.status,
            latitude=float(inc.latitude),
            longitude=float(inc.longitude),
            address=inc.address,
            reporter_id=inc.reporter_id,
            reporter_name=inc.reporter.full_name if inc.reporter else None,
            reporter_phone=inc.reporter.phone_number if inc.reporter else None,
            reporter_email=inc.reporter.email if inc.reporter else None,
            is_sos=is_sos_incident(inc),
            assignments=assignment_details,
            media=media_items,
            notifications_count=notif_count,
            audit_logs=audit_items,
            created_at=inc.created_at,
            updated_at=inc.updated_at,
        )

    # ========================================================================
    # Users Queries
    # ========================================================================
    @staticmethod
    def list_users(
        db: Session,
        *,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminPagedResponse[AdminUserListItem]:
        """Query user roster with filtering, counts, and pagination."""
        query = db.query(User)

        if role is not None:
            query = query.filter(User.role == role)
        if is_active is not None:
            query = query.filter(User.is_active == is_active)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    User.full_name.ilike(term),
                    User.phone_number.ilike(term),
                    User.email.ilike(term),
                )
            )

        total = query.count()
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size

        users: Sequence[User] = (
            query.order_by(User.created_at.desc(), User.id.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        user_ids = [u.id for u in users]
        # Aggregate counts in batch to avoid N+1 queries
        incident_counts: dict[uuid.UUID, int] = {}
        contact_counts: dict[uuid.UUID, int] = {}

        if user_ids:
            inc_res = (
                db.query(Incident.reporter_id, func.count(Incident.id))
                .filter(Incident.reporter_id.in_(user_ids))
                .group_by(Incident.reporter_id)
                .all()
            )
            incident_counts = {r[0]: r[1] for r in inc_res if r[0] is not None}

            cnt_res = (
                db.query(EmergencyContact.user_id, func.count(EmergencyContact.id))
                .filter(EmergencyContact.user_id.in_(user_ids))
                .group_by(EmergencyContact.user_id)
                .all()
            )
            contact_counts = {r[0]: r[1] for r in cnt_res if r[0] is not None}

        items: list[AdminUserListItem] = [
            AdminUserListItem(
                id=u.id,
                full_name=u.full_name,
                phone_number_masked=mask_phone_number(u.phone_number),
                email=u.email,
                role=u.role,
                is_active=u.is_active,
                reported_incidents_count=incident_counts.get(u.id, 0),
                emergency_contacts_count=contact_counts.get(u.id, 0),
                created_at=u.created_at,
                updated_at=u.updated_at,
            )
            for u in users
        ]

        return AdminPagedResponse[AdminUserListItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def get_user_detail(db: Session, *, user_id: uuid.UUID) -> AdminUserDetail | None:
        """Retrieve full user profile, emergency contacts, reported incident count, and audit history."""
        user = (
            db.query(User)
            .options(joinedload(User.emergency_contacts))
            .filter(User.id == user_id)
            .first()
        )
        if not user:
            return None

        rep_count = (
            db.query(Incident)
            .filter(Incident.reporter_id == user.id)
            .count()
        )

        audit_records = (
            db.query(AdminAuditLog)
            .options(joinedload(AdminAuditLog.admin))
            .filter(
                AdminAuditLog.target_type == "USER",
                AdminAuditLog.target_id == user.id,
            )
            .order_by(AdminAuditLog.created_at.desc())
            .all()
        )
        audit_items = [
            AdminAuditLogItem(
                id=log.id,
                admin_id=log.admin_id,
                admin_name=log.admin.full_name if log.admin else None,
                action=log.action,
                target_type=log.target_type,
                target_id=log.target_id,
                details=log.details,
                reason=log.reason,
                created_at=log.created_at,
            )
            for log in audit_records
        ]

        contacts = [EmergencyContactResponse.model_validate(c) for c in user.emergency_contacts]

        return AdminUserDetail(
            id=user.id,
            full_name=user.full_name,
            phone_number=user.phone_number,
            email=user.email,
            role=user.role,
            is_active=user.is_active,
            emergency_contacts=contacts,
            reported_incidents_count=rep_count,
            audit_logs=audit_items,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    # ========================================================================
    # Volunteer Queries
    # ========================================================================
    @staticmethod
    def list_volunteers(
        db: Session,
        *,
        is_available: bool | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminPagedResponse[AdminVolunteerListItem]:
        """Query volunteer roster with availability filters, active assignments, and pagination."""
        query = db.query(Volunteer).join(Volunteer.user)

        if is_available is not None:
            query = query.filter(Volunteer.is_available == is_available)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    User.full_name.ilike(term),
                    User.phone_number.ilike(term),
                    User.email.ilike(term),
                )
            )

        total = query.count()
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        offset = (page - 1) * page_size

        volunteers: Sequence[Volunteer] = (
            query.order_by(Volunteer.created_at.desc(), Volunteer.id.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        vol_ids = [v.id for v in volunteers]
        active_counts: dict[uuid.UUID, int] = {}
        completed_counts: dict[uuid.UUID, int] = {}

        if vol_ids:
            act_res = (
                db.query(IncidentAssignment.volunteer_id, func.count(IncidentAssignment.id))
                .filter(
                    IncidentAssignment.volunteer_id.in_(vol_ids),
                    IncidentAssignment.status.in_([
                        AssignmentStatus.ASSIGNED,
                        AssignmentStatus.ACCEPTED,
                        AssignmentStatus.IN_PROGRESS,
                    ]),
                )
                .group_by(IncidentAssignment.volunteer_id)
                .all()
            )
            active_counts = {r[0]: r[1] for r in act_res if r[0] is not None}

            comp_res = (
                db.query(IncidentAssignment.volunteer_id, func.count(IncidentAssignment.id))
                .filter(
                    IncidentAssignment.volunteer_id.in_(vol_ids),
                    IncidentAssignment.status == AssignmentStatus.COMPLETED,
                )
                .group_by(IncidentAssignment.volunteer_id)
                .all()
            )
            completed_counts = {r[0]: r[1] for r in comp_res if r[0] is not None}

        items: list[AdminVolunteerListItem] = [
            AdminVolunteerListItem(
                id=v.id,
                user_id=v.user_id,
                full_name=v.user.full_name,
                phone_number_masked=mask_phone_number(v.user.phone_number),
                email=v.user.email,
                is_available=v.is_available,
                is_user_active=v.user.is_active,
                current_latitude=float(v.current_latitude) if v.current_latitude is not None else None,
                current_longitude=float(v.current_longitude) if v.current_longitude is not None else None,
                active_assignments_count=active_counts.get(v.id, 0),
                completed_assignments_count=completed_counts.get(v.id, 0),
                created_at=v.created_at,
                updated_at=v.updated_at,
            )
            for v in volunteers
        ]

        return AdminPagedResponse[AdminVolunteerListItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @staticmethod
    def get_volunteer_detail(db: Session, *, volunteer_id: uuid.UUID) -> AdminVolunteerDetail | None:
        """Retrieve full volunteer profile, assignment history, and audit logs."""
        vol = (
            db.query(Volunteer)
            .options(
                joinedload(Volunteer.user),
                joinedload(Volunteer.assignments).joinedload(IncidentAssignment.incident),
            )
            .filter(Volunteer.id == volunteer_id)
            .first()
        )
        if not vol:
            return None

        # Build detailed assignment timeline
        assignment_details: list[AdminIncidentAssignmentDetail] = []
        active_count = 0
        completed_count = 0
        for a in vol.assignments:
            if a.status in (AssignmentStatus.ASSIGNED, AssignmentStatus.ACCEPTED, AssignmentStatus.IN_PROGRESS):
                active_count += 1
            elif a.status == AssignmentStatus.COMPLETED:
                completed_count += 1

            assignment_details.append(
                AdminIncidentAssignmentDetail(
                    id=a.id,
                    volunteer_id=a.volunteer_id,
                    volunteer_name=vol.user.full_name,
                    volunteer_phone=vol.user.phone_number,
                    status=a.status,
                    notes=a.notes,
                    assigned_at=a.assigned_at,
                    responded_at=a.responded_at,
                    completed_at=a.completed_at,
                )
            )

        # Fetch audit records
        audit_records = (
            db.query(AdminAuditLog)
            .options(joinedload(AdminAuditLog.admin))
            .filter(
                AdminAuditLog.target_type == "VOLUNTEER",
                AdminAuditLog.target_id == vol.id,
            )
            .order_by(AdminAuditLog.created_at.desc())
            .all()
        )
        audit_items = [
            AdminAuditLogItem(
                id=log.id,
                admin_id=log.admin_id,
                admin_name=log.admin.full_name if log.admin else None,
                action=log.action,
                target_type=log.target_type,
                target_id=log.target_id,
                details=log.details,
                reason=log.reason,
                created_at=log.created_at,
            )
            for log in audit_records
        ]

        return AdminVolunteerDetail(
            id=vol.id,
            user_id=vol.user_id,
            full_name=vol.user.full_name,
            phone_number=vol.user.phone_number,
            email=vol.user.email,
            is_available=vol.is_available,
            is_user_active=vol.user.is_active,
            current_latitude=float(vol.current_latitude) if vol.current_latitude is not None else None,
            current_longitude=float(vol.current_longitude) if vol.current_longitude is not None else None,
            active_assignments_count=active_count,
            completed_assignments_count=completed_count,
            assignments=assignment_details,
            audit_logs=audit_items,
            created_at=vol.created_at,
            updated_at=vol.updated_at,
        )

    # ========================================================================
    # Analytics & KPI Aggregate Queries
    # ========================================================================
    @staticmethod
    def get_stats_overview(db: Session) -> AdminStatsOverview:
        """Compute top-level summary metrics directly via database aggregations."""
        total_incidents = db.query(func.count(Incident.id)).scalar() or 0
        active_emergencies = (
            db.query(func.count(Incident.id))
            .filter(Incident.status.in_([IncidentStatus.PENDING, IncidentStatus.ASSIGNED, IncidentStatus.IN_PROGRESS]))
            .scalar() or 0
        )
        pending_incidents = (
            db.query(func.count(Incident.id))
            .filter(Incident.status == IncidentStatus.PENDING)
            .scalar() or 0
        )
        assigned_incidents = (
            db.query(func.count(Incident.id))
            .filter(Incident.status == IncidentStatus.ASSIGNED)
            .scalar() or 0
        )
        in_progress_incidents = (
            db.query(func.count(Incident.id))
            .filter(Incident.status == IncidentStatus.IN_PROGRESS)
            .scalar() or 0
        )
        resolved_incidents = (
            db.query(func.count(Incident.id))
            .filter(Incident.status == IncidentStatus.RESOLVED)
            .scalar() or 0
        )
        cancelled_incidents = (
            db.query(func.count(Incident.id))
            .filter(Incident.status == IncidentStatus.CANCELLED)
            .scalar() or 0
        )
        sos_incidents = (
            db.query(func.count(Incident.id))
            .filter(
                or_(
                    Incident.title.ilike("%SOS%"),
                    and_(Incident.severity == IncidentSeverity.CRITICAL, Incident.incident_type == IncidentType.OTHER),
                )
            )
            .scalar() or 0
        )
        total_users = db.query(func.count(User.id)).scalar() or 0
        total_citizens = (
            db.query(func.count(User.id))
            .filter(User.role == UserRole.CITIZEN)
            .scalar() or 0
        )
        total_volunteers = (
            db.query(func.count(User.id))
            .filter(User.role == UserRole.VOLUNTEER)
            .scalar() or 0
        )
        available_volunteers = (
            db.query(func.count(Volunteer.id))
            .join(Volunteer.user)
            .filter(Volunteer.is_available.is_(True), User.is_active.is_(True))
            .scalar() or 0
        )

        return AdminStatsOverview(
            total_incidents=total_incidents,
            active_emergencies=active_emergencies,
            pending_incidents=pending_incidents,
            assigned_incidents=assigned_incidents,
            in_progress_incidents=in_progress_incidents,
            resolved_incidents=resolved_incidents,
            cancelled_incidents=cancelled_incidents,
            sos_incidents=sos_incidents,
            total_users=total_users,
            total_citizens=total_citizens,
            total_volunteers=total_volunteers,
            available_volunteers=available_volunteers,
        )

    @staticmethod
    def get_incident_stats(
        db: Session,
        *,
        days: int = 30,
        month_offset: int = 0,
        month: int | None = None,
        year: int | None = None,
    ) -> AdminIncidentStats:
        """Compute incident category distributions, daily trends with SOS breakdown, and latency metrics."""
        now = datetime.now(timezone.utc)
        target_month: int | None = None
        target_year: int | None = None

        if month is not None and year is not None:
            target_month = month
            target_year = year
            start_date = datetime(year, month, 1, 0, 0, 0, tzinfo=timezone.utc)
            if month == 12:
                end_date = datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            else:
                end_date = datetime(year, month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            period_label = start_date.strftime("%B %Y")
        elif month_offset != 0:
            total_months = now.year * 12 + (now.month - 1) + month_offset
            target_year = total_months // 12
            target_month = (total_months % 12) + 1
            start_date = datetime(target_year, target_month, 1, 0, 0, 0, tzinfo=timezone.utc)
            if target_month == 12:
                end_date = datetime(target_year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            else:
                end_date = datetime(target_year, target_month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)
            period_label = start_date.strftime("%B %Y")
        else:
            end_date = now
            start_date = now - timedelta(days=days)
            period_label = f"Last {days} Days"
            target_month = now.month
            target_year = now.year

        # 1. Type distribution
        type_rows = (
            db.query(Incident.incident_type, func.count(Incident.id))
            .filter(Incident.created_at >= start_date, Incident.created_at < end_date)
            .group_by(Incident.incident_type)
            .all()
        )
        type_dist = {r[0].value if r[0] else "OTHER": r[1] for r in type_rows}

        # 2. Severity distribution
        sev_rows = (
            db.query(Incident.severity, func.count(Incident.id))
            .filter(Incident.created_at >= start_date, Incident.created_at < end_date)
            .group_by(Incident.severity)
            .all()
        )
        sev_dist = {r[0].value: r[1] for r in sev_rows}

        # 3. Status distribution
        stat_rows = (
            db.query(Incident.status, func.count(Incident.id))
            .filter(Incident.created_at >= start_date, Incident.created_at < end_date)
            .group_by(Incident.status)
            .all()
        )
        stat_dist = {r[0].value: r[1] for r in stat_rows}

        # 4. Daily trends
        date_col = func.cast(func.date_trunc("day", Incident.created_at), Date)
        trend_rows = (
            db.query(
                date_col.label("d"),
                func.count(Incident.id).label("total"),
                func.count(case((Incident.status == IncidentStatus.RESOLVED, 1))).label("resolved"),
                func.count(
                    case((
                        or_(
                            Incident.title.ilike("%SOS%"),
                            and_(Incident.severity == IncidentSeverity.CRITICAL, Incident.incident_type == IncidentType.OTHER),
                        ),
                        1,
                    ))
                ).label("sos"),
            )
            .filter(Incident.created_at >= start_date, Incident.created_at < end_date)
            .group_by(date_col)
            .order_by(date_col.asc())
            .all()
        )

        trend_map = {
            (r.d.isoformat() if hasattr(r.d, "isoformat") else str(r.d)): r
            for r in trend_rows
        }

        daily_trends: list[AdminDailyTrendItem] = []
        curr_dt = start_date.date()
        last_dt = (end_date - timedelta(seconds=1)).date() if end_date > start_date else curr_dt

        tot_incidents_period = 0
        tot_sos_period = 0

        while curr_dt <= last_dt:
            d_str = curr_dt.isoformat()
            matched = trend_map.get(d_str)
            d_total = int(matched.total) if matched else 0
            d_resolved = int(matched.resolved) if matched else 0
            d_sos = int(matched.sos) if matched else 0
            d_regular = max(0, d_total - d_sos)
            d_label = curr_dt.strftime("%d %b")

            tot_incidents_period += d_total
            tot_sos_period += d_sos

            daily_trends.append(
                AdminDailyTrendItem(
                    date=d_str,
                    total=d_total,
                    resolved=d_resolved,
                    sos=d_sos,
                    regular=d_regular,
                    day_label=d_label,
                )
            )
            curr_dt += timedelta(days=1)

        # 5. Average assignment latency (seconds)
        avg_assign_sec = (
            db.query(
                func.avg(
                    func.extract("epoch", IncidentAssignment.assigned_at) - func.extract("epoch", Incident.created_at)
                )
            )
            .join(Incident, IncidentAssignment.incident_id == Incident.id)
            .filter(
                Incident.created_at >= start_date,
                Incident.created_at < end_date,
                IncidentAssignment.assigned_at >= Incident.created_at,
            )
            .scalar()
        )
        avg_assign = round(float(avg_assign_sec), 2) if avg_assign_sec is not None else 0.0

        # 6. Average resolution latency (seconds)
        avg_res_sec = (
            db.query(
                func.avg(
                    func.extract("epoch", Incident.updated_at) - func.extract("epoch", Incident.created_at)
                )
            )
            .filter(
                Incident.created_at >= start_date,
                Incident.created_at < end_date,
                Incident.status == IncidentStatus.RESOLVED,
                Incident.updated_at >= Incident.created_at,
            )
            .scalar()
        )
        avg_res = round(float(avg_res_sec), 2) if avg_res_sec is not None else 0.0

        return AdminIncidentStats(
            type_distribution=type_dist,
            severity_distribution=sev_dist,
            status_distribution=stat_dist,
            daily_trends=daily_trends,
            avg_assignment_time_seconds=avg_assign,
            avg_resolution_time_seconds=avg_res,
            period_label=period_label,
            month=target_month,
            year=target_year,
            total_incidents_period=tot_incidents_period,
            total_sos_period=tot_sos_period,
        )

    # ========================================================================
    # Administrative Mutations & Audit Logging
    # ========================================================================
    @staticmethod
    def update_incident_status(
        db: Session,
        *,
        incident_id: uuid.UUID,
        status_in: AdminIncidentStatusUpdate,
        admin_user: User,
    ) -> tuple[Incident, list[uuid.UUID]]:
        """Update incident lifecycle status with audit logging and open assignment reconciliation.

        Returns (updated_incident, recipient_volunteer_user_ids).
        """
        incident = (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .with_for_update()
            .first()
        )
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )

        now = datetime.now(timezone.utc)
        old_status = incident.status
        target_status = status_in.status
        incident.status = target_status

        # Synchronize assignments upon terminal status transitions
        if target_status == IncidentStatus.RESOLVED:
            for assignment in incident.assignments:
                if assignment.status != AssignmentStatus.COMPLETED:
                    assignment.status = AssignmentStatus.COMPLETED
                    assignment.completed_at = now
        elif target_status == IncidentStatus.CANCELLED:
            for assignment in incident.assignments:
                if assignment.status in (
                    AssignmentStatus.ASSIGNED,
                    AssignmentStatus.ACCEPTED,
                    AssignmentStatus.IN_PROGRESS,
                ):
                    assignment.status = AssignmentStatus.CANCELLED
                    assignment.completed_at = now

        # Record audit log
        audit_details = json.dumps({
            "old_status": old_status.value,
            "new_status": target_status.value,
        })
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="INCIDENT_STATUS_OVERRIDE",
            target_type="INCIDENT",
            target_id=incident.id,
            details=audit_details,
            reason=status_in.reason,
        )
        db.add(audit_entry)

        # Notify reporter
        if incident.reporter_id:
            create_notification(
                db,
                user_id=incident.reporter_id,
                incident_id=incident.id,
                notification_type=NotificationType.INCIDENT_STATUS_UPDATED,
                title="Incident Status Updated",
                message=f"Incident '{incident.title or 'Emergency'}' status has been updated to {target_status.value} by an administrator.",
            )

        # Collect assigned volunteers to notify
        volunteer_user_ids: list[uuid.UUID] = []
        for a in incident.assignments:
            if a.volunteer and a.volunteer.user_id:
                volunteer_user_ids.append(a.volunteer.user_id)
                create_notification(
                    db,
                    user_id=a.volunteer.user_id,
                    incident_id=incident.id,
                    notification_type=NotificationType.INCIDENT_STATUS_UPDATED,
                    title="Incident Status Updated",
                    message=f"Incident '{incident.title or 'Emergency'}' status updated to {target_status.value} by an administrator.",
                )

        db.commit()
        db.refresh(incident)
        return incident, list(dict.fromkeys(volunteer_user_ids))

    @staticmethod
    def override_incident_priority(
        db: Session,
        *,
        incident_id: uuid.UUID,
        priority_in: AdminIncidentPriorityOverride,
        admin_user: User,
    ) -> Incident:
        """Override the operational dispatch priority of an incident with mandatory administrative audit.

        Preserves citizen-reported severity untouched; records the operational change, actor, and reason.
        """
        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )

        old_priority = incident.operational_priority
        target_priority = priority_in.operational_priority

        # Update operational priority; preserve citizen-reported severity untouched
        incident.operational_priority = target_priority

        # Record audit log
        audit_details = json.dumps({
            "action_type": "OPERATIONAL_PRIORITY_OVERRIDE",
            "previous_priority": old_priority.value,
            "new_priority": target_priority.value,
            "citizen_severity": incident.severity.value,
            "ai_suggested_severity": incident.ai_suggested_severity.value if incident.ai_suggested_severity else None,
            "ai_confidence": incident.ai_severity_confidence,
        })
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="OPERATIONAL_PRIORITY_OVERRIDE",
            target_type="INCIDENT",
            target_id=incident.id,
            details=audit_details,
            reason=priority_in.reason,
        )
        db.add(audit_entry)
        db.commit()
        db.refresh(incident)
        return incident

    @staticmethod
    def assign_volunteer(
        db: Session,
        *,
        incident_id: uuid.UUID,
        assign_in: AdminIncidentAssign,
        admin_user: User,
    ) -> tuple[Incident, uuid.UUID]:
        """Manually dispatch a volunteer to an incident with validation and audit logging.

        Returns (updated_incident, assigned_volunteer_user_id).
        """
        incident = (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .with_for_update()
            .first()
        )
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )

        if incident.status in (IncidentStatus.RESOLVED, IncidentStatus.CANCELLED):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot assign volunteer to an incident with status '{incident.status.value}'",
            )

        volunteer = (
            db.query(Volunteer)
            .options(joinedload(Volunteer.user))
            .filter(Volunteer.id == assign_in.volunteer_id)
            .first()
        )
        if not volunteer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Volunteer profile not found",
            )

        if not volunteer.user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot assign inactive volunteer account",
            )

        # Prevent duplicate active assignment
        existing = (
            db.query(IncidentAssignment)
            .filter(
                IncidentAssignment.incident_id == incident.id,
                IncidentAssignment.volunteer_id == volunteer.id,
                IncidentAssignment.status.in_([
                    AssignmentStatus.ASSIGNED,
                    AssignmentStatus.ACCEPTED,
                    AssignmentStatus.IN_PROGRESS,
                ]),
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Volunteer is already actively assigned to this incident",
            )

        # Transition incident from PENDING to ASSIGNED if needed
        if incident.status == IncidentStatus.PENDING:
            incident.status = IncidentStatus.ASSIGNED

        new_assignment = IncidentAssignment(
            incident_id=incident.id,
            volunteer_id=volunteer.id,
            status=AssignmentStatus.ASSIGNED,
            notes=assign_in.notes,
        )
        db.add(new_assignment)

        # Record audit log
        audit_details = json.dumps({
            "volunteer_id": str(volunteer.id),
            "volunteer_name": volunteer.user.full_name,
            "notes": assign_in.notes,
        })
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="INCIDENT_ASSIGNMENT",
            target_type="INCIDENT",
            target_id=incident.id,
            details=audit_details,
            reason=assign_in.reason,
        )
        db.add(audit_entry)

        # In-app notifications
        create_notification(
            db,
            user_id=volunteer.user_id,
            incident_id=incident.id,
            notification_type=NotificationType.INCIDENT_ASSIGNED,
            title="Emergency Incident Assigned",
            message=f"You have been assigned to incident '{incident.title or 'Emergency'}' by an administrator.",
        )
        if incident.reporter_id:
            create_notification(
                db,
                user_id=incident.reporter_id,
                incident_id=incident.id,
                notification_type=NotificationType.INCIDENT_ASSIGNED,
                title="Responder Assigned",
                message=f"Volunteer '{volunteer.user.full_name}' has been assigned to your incident report.",
            )

        db.commit()
        db.refresh(incident)
        return incident, volunteer.user_id

    @staticmethod
    def redispatch_volunteers(
        db: Session,
        *,
        incident_id: uuid.UUID,
        redispatch_in: AdminVolunteerRedispatchRequest,
        admin_user: User,
    ) -> tuple[Incident, list[uuid.UUID]]:
        """Re-evaluate volunteer demand or dispatch additional nearest volunteers.

        Excludes previously contacted or assigned volunteers and logs full audit telemetry.
        Returns (updated_incident, newly_contacted_volunteer_user_ids).
        """
        incident = (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .with_for_update()
            .first()
        )
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Incident not found",
            )

        if incident.status in (IncidentStatus.RESOLVED, IncidentStatus.CANCELLED):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot re-dispatch volunteers to an incident with status '{incident.status.value}'",
            )

        # 1. Gather all previously contacted / assigned volunteer IDs
        excluded_volunteer_ids: set[uuid.UUID] = set()
        for a in incident.assignments:
            excluded_volunteer_ids.add(a.volunteer_id)

        meta = incident.volunteer_matching_metadata or {}
        # Also collect volunteer IDs from existing matching telemetry
        if "anonymized_candidates" in meta:
            for c in meta["anonymized_candidates"]:
                try:
                    excluded_volunteer_ids.add(uuid.UUID(c["volunteer_id"]))
                except (KeyError, ValueError):
                    pass

        # 2. Determine target count for re-dispatch
        target_count = redispatch_in.additional_count or incident.estimated_volunteers_needed or 5

        # 3. Find nearest uncontacted volunteers
        matching_res = VolunteerMatchingService.find_nearest_volunteers(
            db=db,
            incident=incident,
            target_count=target_count,
            excluded_volunteer_ids=excluded_volunteer_ids,
        )

        new_vol_user_ids = [c.user_id for c in matching_res.candidates]
        now = datetime.now(timezone.utc)

        # 4. Create in-app notifications for newly targeted volunteers
        incident_type_label = (
            incident.incident_type.value
            if incident.incident_type is not None
            else "emergency"
        )
        for vol_uid in new_vol_user_ids:
            create_notification(
                db,
                user_id=vol_uid,
                incident_id=incident.id,
                notification_type=NotificationType.INCIDENT_CREATED,
                title="Urgent: Volunteer Dispatch Alert",
                message=f"Dispatch request for {incident_type_label} incident '{incident.title or 'Emergency'}'. Assistance requested by dispatcher.",
            )

        # 5. Update incident telemetry
        incident.dispatched_volunteers_count = (
            incident.dispatched_volunteers_count or 0
        ) + matching_res.matched_count
        incident.volunteer_matching_status = matching_res.status

        # Update metadata history
        meta = dict(meta)
        redispatch_history = meta.get("redispatch_history", [])
        history_entry = {
            "timestamp": now.isoformat(),
            "admin_id": str(admin_user.id),
            "admin_name": admin_user.full_name,
            "requested_count": target_count,
            "matched_count": matching_res.matched_count,
            "status": matching_res.status,
            "reason": redispatch_in.reason,
            "candidates": matching_res.metadata.get("anonymized_candidates", []),
        }
        redispatch_history.append(history_entry)
        meta["redispatch_history"] = redispatch_history
        incident.volunteer_matching_metadata = meta

        # 6. Record AdminAuditLog
        audit_details = json.dumps({
            "requested_count": target_count,
            "matched_count": matching_res.matched_count,
            "matching_status": matching_res.status,
            "total_dispatched": incident.dispatched_volunteers_count,
            "excluded_volunteers_count": len(excluded_volunteer_ids),
        })
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="REDISPATCH_VOLUNTEERS",
            target_type="INCIDENT",
            target_id=incident.id,
            details=audit_details,
            reason=redispatch_in.reason,
        )
        db.add(audit_entry)

        db.commit()
        db.refresh(incident)
        return incident, new_vol_user_ids


    @staticmethod
    def update_user_status(
        db: Session,
        *,
        user_id: uuid.UUID,
        status_in: AdminUserStatusUpdate,
        admin_user: User,
    ) -> User:
        """Activate or deactivate a user account with self-lockout guard and audit log."""
        target_user = (
            db.query(User)
            .filter(User.id == user_id)
            .with_for_update()
            .first()
        )
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        # Prevent administrator self-lockout
        if target_user.id == admin_user.id and not status_in.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own account",
            )

        old_active = target_user.is_active
        target_user.is_active = status_in.is_active

        # Record audit log
        audit_details = json.dumps({
            "old_is_active": old_active,
            "new_is_active": status_in.is_active,
        })
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="USER_STATUS_UPDATE",
            target_type="USER",
            target_id=target_user.id,
            details=audit_details,
            reason=status_in.reason,
        )
        db.add(audit_entry)
        db.commit()
        db.refresh(target_user)
        return target_user

    @staticmethod
    def update_volunteer_availability(
        db: Session,
        *,
        volunteer_id: uuid.UUID,
        status_in: AdminVolunteerAvailabilityUpdate,
        admin_user: User,
    ) -> Volunteer:
        """Override volunteer availability status with audit logging."""
        volunteer = (
            db.query(Volunteer)
            .filter(Volunteer.id == volunteer_id)
            .with_for_update()
            .first()
        )
        if not volunteer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Volunteer profile not found",
            )

        old_avail = volunteer.is_available
        volunteer.is_available = status_in.is_available

        # Record audit log
        audit_details = json.dumps({
            "old_is_available": old_avail,
            "new_is_available": status_in.is_available,
        })
        audit_entry = AdminAuditLog(
            admin_id=admin_user.id,
            action="VOLUNTEER_AVAILABILITY_OVERRIDE",
            target_type="VOLUNTEER",
            target_id=volunteer.id,
            details=audit_details,
            reason=status_in.reason,
        )
        db.add(audit_entry)
        db.commit()
        db.refresh(volunteer)
        return volunteer

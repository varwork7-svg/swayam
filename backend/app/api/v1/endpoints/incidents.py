from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.ai import get_classifier
from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.db.session import get_db
from app.models.assignment import IncidentAssignment
from app.models.enums import (
    AssignmentStatus,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    MediaType,
    NotificationType,
    UserRole,
)
from app.models.incident import Incident
from app.models.media import IncidentMedia
from app.models.user import User
from app.models.volunteer import Volunteer
from app.services.notification_service import create_notification
from app.services.push_service import (
    dispatch_push_to_users_task,
    get_active_available_volunteer_user_ids,
    get_emergency_contact_user_ids,
)
from app.services.sms_service import dispatch_sos_sms_task
from app.services.volunteer_demand_estimator import VolunteerDemandEstimator
from app.services.volunteer_matching_service import VolunteerMatchingService
from app.ai.severity import SeverityAnalysisRequest, get_severity_analyzer
from app.schemas.incident import (
    IncidentBriefResponse,
    IncidentCreate,
    IncidentResponse,
    IncidentSeverityPreviewRequest,
    IncidentSeverityPreviewResponse,
    IncidentStatusUpdate,
    IncidentUpdate,
    SOSCreate,
)
from app.schemas.media import IncidentMediaResponse
from app.services.media_service import (
    remove_media_file,
    save_media_file,
    validate_image_upload,
)

router = APIRouter(prefix="/incidents", tags=["Incidents"])


@router.post(
    "/analyze-severity",
    response_model=IncidentSeverityPreviewResponse,
    summary="Real-time pre-submission severity preview analysis",
)
def analyze_severity_preview(
    request_in: IncidentSeverityPreviewRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> IncidentSeverityPreviewResponse:
    """Analyze draft incident information and return an advisory severity recommendation.

    Stateless preview endpoint: Does not write to database or modify incidents.
    Used by mobile and web frontends to recommend severity to citizens before submission.
    """
    analyzer = get_severity_analyzer()
    analysis_req = SeverityAnalysisRequest(
        title=request_in.title,
        description=request_in.description,
        incident_type=request_in.incident_type,
        image_category=request_in.image_category,
        image_confidence=request_in.image_confidence,
    )
    result = analyzer.analyze_severity(analysis_req)

    return IncidentSeverityPreviewResponse(
        suggested_severity=result.suggested_severity,
        confidence=result.confidence,
        status=(
            result.status.value
            if hasattr(result.status, "value")
            else str(result.status)
        ),
        reasoning=result.reasoning,
        risk_factors=result.risk_factors,
        analysis_source=(
            result.analysis_source.value
            if hasattr(result.analysis_source, "value")
            else str(result.analysis_source)
        ),
        is_critical_override=result.is_critical_override,
    )


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Report a new emergency incident",
)
def create_incident(
    incident_in: IncidentCreate,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Incident:
    """Report and create a new incident as the authenticated user.

    The incident is automatically assigned PENDING status upon creation.
    Reporter ID is derived directly from the authenticated user.
    """
    incident = Incident(
        title=incident_in.title,
        description=incident_in.description,
        incident_type=incident_in.incident_type,
        severity=incident_in.severity,
        operational_priority=incident_in.severity,
        status=IncidentStatus.PENDING,
        latitude=incident_in.latitude,
        longitude=incident_in.longitude,
        address=incident_in.address,
        reporter_id=current_user.id,
    )

    # Advisory AI Severity Analysis (Non-blocking: failure never prevents incident creation)
    if settings.AI_SEVERITY_ENABLED:
        try:
            severity_analyzer = get_severity_analyzer()
            analysis_req = SeverityAnalysisRequest(
                title=incident.title,
                description=incident.description,
                incident_type=incident.incident_type,
            )
            analysis_res = severity_analyzer.analyze_severity(analysis_req)
            incident.ai_suggested_severity = analysis_res.suggested_severity
            incident.ai_severity_confidence = analysis_res.confidence
            incident.ai_severity_reasoning = analysis_res.reasoning
            incident.ai_severity_factors = analysis_res.risk_factors
            status_val = (
                analysis_res.status.value
                if hasattr(analysis_res.status, "value")
                else str(analysis_res.status)
            )
            incident.ai_severity_status = status_val
            incident.ai_severity_processed_at = datetime.now(timezone.utc)
        except Exception as exc:
            incident.ai_severity_status = "FAILED"
            incident.ai_severity_reasoning = f"AI processing error: {str(exc)}"
            incident.ai_severity_processed_at = datetime.now(timezone.utc)

    try:
        db.add(incident)
        db.flush()

        create_notification(
            db,
            user_id=current_user.id,
            incident_id=incident.id,
            notification_type=NotificationType.INCIDENT_CREATED,
            title="Incident Reported",
            message=f"Your incident report '{incident.title or 'Emergency'}' has been registered.",
        )

        # Estimate volunteer demand based on operational priority and risk factors
        demand_res = VolunteerDemandEstimator.estimate_demand(
            severity=incident.operational_priority,
            incident_type=incident.incident_type,
            risk_factors=incident.ai_severity_factors,
            description=incident.description,
        )
        incident.estimated_volunteers_needed = demand_res.estimated_volunteers

        # Execute geospatial nearest-N volunteer matching
        target_vol_user_ids: list[uuid.UUID] = []
        if settings.VOLUNTEER_MATCHING_ENABLED:
            matching_res = VolunteerMatchingService.find_nearest_volunteers(
                db=db,
                incident=incident,
                target_count=demand_res.estimated_volunteers,
            )
            incident.volunteer_matching_status = matching_res.status
            incident.dispatched_volunteers_count = matching_res.matched_count
            incident.volunteer_matching_metadata = {
                **matching_res.metadata,
                "demand_breakdown": demand_res.to_dict(),
            }
            target_vol_user_ids = [c.user_id for c in matching_res.candidates]
        else:
            incident.volunteer_matching_status = "DISABLED"
            incident.dispatched_volunteers_count = 0
            incident.volunteer_matching_metadata = {
                "reason": "VOLUNTEER_MATCHING_ENABLED is False",
                "demand_breakdown": demand_res.to_dict(),
            }
            target_vol_user_ids = get_active_available_volunteer_user_ids(
                db, exclude_user_id=current_user.id
            )

        # Create in-app notifications for targeted volunteers
        incident_type_label = (
            incident.incident_type.value
            if incident.incident_type is not None
            else "emergency"
        )
        for vol_user_id in target_vol_user_ids:
            create_notification(
                db,
                user_id=vol_user_id,
                incident_id=incident.id,
                notification_type=NotificationType.INCIDENT_CREATED,
                title="Emergency Assistance Needed",
                message=f"New {incident_type_label} incident nearby: '{incident.title or 'Emergency'}'. Assistance requested.",
            )

        db.commit()
        db.refresh(incident)

        # Schedule push delivery strictly after successful database commit
        # 1. Reporter confirmation push
        background_tasks.add_task(
            dispatch_push_to_users_task,
            user_ids=[current_user.id],
            title="Incident Reported",
            body=f"Your incident report '{incident.title or 'Emergency'}' has been registered.",
            data={
                "incident_id": str(incident.id),
                "event_type": "INCIDENT_CREATED",
            },
        )

        # 2. Alert targeted nearest volunteers only
        if target_vol_user_ids:
            severity_str = (
                incident.severity.value
                if incident.severity is not None
                else "MEDIUM"
            )
            background_tasks.add_task(
                dispatch_push_to_users_task,
                user_ids=target_vol_user_ids,
                title="New Emergency Incident",
                body=f"New {incident_type_label} incident reported: '{incident.title or 'Emergency'}'. Assistance needed.",
                data={
                    "incident_id": str(incident.id),
                    "event_type": "INCIDENT_CREATED",
                    "severity": severity_str,
                },
            )

        return incident
    except Exception:
        db.rollback()
        raise


@router.post(
    "/sos",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Trigger an emergency SOS alert",
)
def create_sos(
    sos_in: SOSCreate,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Incident:
    """Trigger an emergency SOS alert as the authenticated user.

    Creates an incident with CRITICAL severity, PENDING status, and incident type OTHER.
    Also logs an internal SOS_ALERT notification record for the authenticated user and
    dispatches push notifications to the reporter and available volunteer responders.
    """
    incident = Incident(
        title="SOS Alert",
        description="Emergency SOS triggered",
        incident_type=IncidentType.OTHER,
        severity=IncidentSeverity.CRITICAL,
        operational_priority=IncidentSeverity.CRITICAL,
        status=IncidentStatus.PENDING,
        latitude=sos_in.latitude,
        longitude=sos_in.longitude,
        reporter_id=current_user.id,
        ai_suggested_severity=IncidentSeverity.CRITICAL,
        ai_severity_confidence=1.0,
        ai_severity_reasoning="Critical priority automatically assigned for emergency SOS dispatch.",
        ai_severity_factors=["sos_emergency_trigger"],
        ai_severity_status="SUCCESS",
        ai_severity_processed_at=datetime.now(timezone.utc),
    )
    try:
        db.add(incident)
        db.flush()

        # In-app notification for the reporter
        create_notification(
            db,
            user_id=current_user.id,
            incident_id=incident.id,
            notification_type=NotificationType.SOS_ALERT,
            title="SOS Alert Sent",
            message="Your SOS alert has been created. Emergency notifications are being dispatched.",
        )

        # In-app notifications for matched emergency contacts
        emergency_contact_user_ids = get_emergency_contact_user_ids(db, current_user.id)
        for contact_user_id in emergency_contact_user_ids:
            create_notification(
                db,
                user_id=contact_user_id,
                incident_id=incident.id,
                notification_type=NotificationType.SOS_ALERT,
                title=f"🚨 EMERGENCY: {current_user.full_name} needs help!",
                message=(
                    f"{current_user.full_name} has triggered an emergency SOS alert at "
                    f"({float(incident.latitude):.4f}, {float(incident.longitude):.4f}). "
                    "Immediate response required."
                ),
            )

        # Estimate volunteer demand for SOS (CRITICAL severity, emergency trigger)
        demand_res = VolunteerDemandEstimator.estimate_demand(
            severity=IncidentSeverity.CRITICAL,
            incident_type=IncidentType.OTHER,
            risk_factors=["sos_emergency_trigger"],
            description="Emergency SOS triggered",
        )
        incident.estimated_volunteers_needed = demand_res.estimated_volunteers

        # Execute geospatial nearest-N volunteer matching
        target_vol_ids: list[uuid.UUID] = []
        if settings.VOLUNTEER_MATCHING_ENABLED:
            matching_res = VolunteerMatchingService.find_nearest_volunteers(
                db=db,
                incident=incident,
                target_count=demand_res.estimated_volunteers,
            )
            incident.volunteer_matching_status = matching_res.status
            incident.dispatched_volunteers_count = matching_res.matched_count
            incident.volunteer_matching_metadata = {
                **matching_res.metadata,
                "demand_breakdown": demand_res.to_dict(),
            }
            candidate_user_ids = [c.user_id for c in matching_res.candidates]
            # Exclude volunteers who are already emergency contacts so they don't receive duplicate alerts
            target_vol_ids = [v for v in candidate_user_ids if v not in emergency_contact_user_ids]
        else:
            incident.volunteer_matching_status = "DISABLED"
            incident.dispatched_volunteers_count = 0
            incident.volunteer_matching_metadata = {
                "reason": "VOLUNTEER_MATCHING_ENABLED is False",
                "demand_breakdown": demand_res.to_dict(),
            }
            available_vol_ids = get_active_available_volunteer_user_ids(
                db, exclude_user_id=current_user.id
            )
            target_vol_ids = [v for v in available_vol_ids if v not in emergency_contact_user_ids]

        # In-app notifications for matched nearest volunteers
        for vol_user_id in target_vol_ids:
            create_notification(
                db,
                user_id=vol_user_id,
                incident_id=incident.id,
                notification_type=NotificationType.SOS_ALERT,
                title="EMERGENCY SOS ALERT",
                message=f"Urgent: Emergency SOS alert triggered at ({float(incident.latitude):.4f}, {float(incident.longitude):.4f}). Immediate response required.",
            )

        db.commit()
        db.refresh(incident)

        # Schedule push delivery strictly after successful database commit
        # 1. Reporter confirmation push
        background_tasks.add_task(
            dispatch_push_to_users_task,
            user_ids=[current_user.id],
            title="SOS Alert Sent",
            body="Your SOS alert has been created. Emergency notifications are being dispatched.",
            data={
                "incident_id": str(incident.id),
                "event_type": "SOS_ALERT",
                "severity": incident.severity.value,
            },
        )

        # 2. Emergency contacts push notifications
        if emergency_contact_user_ids:
            background_tasks.add_task(
                dispatch_push_to_users_task,
                user_ids=emergency_contact_user_ids,
                title=f"🚨 EMERGENCY: {current_user.full_name} is in danger!",
                body=(
                    f"{current_user.full_name} triggered an SOS alert at "
                    f"({float(incident.latitude):.4f}, {float(incident.longitude):.4f}). "
                    "Tap to view details and assist."
                ),
                data={
                    "incident_id": str(incident.id),
                    "event_type": "SOS_ALERT",
                    "severity": incident.severity.value,
                },
            )

        # 3. High-priority targeted dispatch to matched nearest volunteers
        if target_vol_ids:
            background_tasks.add_task(
                dispatch_push_to_users_task,
                user_ids=target_vol_ids,
                title="EMERGENCY SOS ALERT",
                body=f"Urgent: Emergency SOS alert triggered at ({float(incident.latitude):.4f}, {float(incident.longitude):.4f}). Immediate response required.",
                data={
                    "incident_id": str(incident.id),
                    "event_type": "SOS_ALERT",
                    "severity": incident.severity.value,
                },
            )

        # 4. Dispatch SMS alert to reporter's emergency contacts
        background_tasks.add_task(
            dispatch_sos_sms_task,
            incident_id=incident.id,
            reporter_id=current_user.id,
        )

        return incident
    except Exception:
        db.rollback()
        raise


@router.get(
    "",
    response_model=list[IncidentBriefResponse],
    summary="List all emergency incidents",
)
def list_incidents(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    status: Annotated[
        IncidentStatus | None,
        Query(description="Filter incidents by lifecycle status"),
    ] = None,
) -> list[Incident]:
    """Retrieve all emergency incidents optionally filtered by status, ordered by creation time descending."""
    query = db.query(Incident)
    if status is not None:
        query = query.filter(Incident.status == status)
    return query.order_by(Incident.created_at.desc()).all()


@router.get(
    "/my",
    response_model=list[IncidentBriefResponse],
    summary="List incidents reported by current user",
)
def list_my_incidents(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Incident]:
    """Retrieve all incidents reported by the currently authenticated user ordered by creation time descending."""
    return (
        db.query(Incident)
        .filter(Incident.reporter_id == current_user.id)
        .order_by(Incident.created_at.desc())
        .all()
    )


@router.get(
    "/assigned/me",
    response_model=list[IncidentResponse],
    summary="List incidents assigned to current volunteer",
)
def list_my_assigned_incidents(
    current_user: Annotated[User, Depends(require_roles(UserRole.VOLUNTEER))],
    db: Annotated[Session, Depends(get_db)],
) -> list[Incident]:
    """Retrieve all incidents assigned to the currently authenticated volunteer."""
    volunteer = db.query(Volunteer).filter(Volunteer.user_id == current_user.id).first()
    if not volunteer:
        return []
    return (
        db.query(Incident)
        .join(IncidentAssignment, Incident.id == IncidentAssignment.incident_id)
        .filter(IncidentAssignment.volunteer_id == volunteer.id)
        .order_by(Incident.created_at.desc())
        .all()
    )


@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    summary="Get incident details by ID",
)
def get_incident(
    incident_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Incident:
    """Retrieve details of a specific emergency incident by its unique identifier."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )
    return incident


@router.put(
    "/{incident_id}",
    response_model=IncidentResponse,
    summary="Update an incident report",
)
def update_incident(
    incident_id: uuid.UUID,
    incident_in: IncidentUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Incident:
    """Update an emergency incident report with ownership authorization."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )

    if incident.reporter_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operation not permitted: You do not own this incident",
        )

    if "status" in incident_in.model_fields_set:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Modifying incident status is not permitted",
        )

    allowed_fields = {
        "title",
        "description",
        "incident_type",
        "severity",
        "latitude",
        "longitude",
        "address",
    }
    update_data = incident_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field in allowed_fields:
            setattr(incident, field, value)

    try:
        db.commit()
        db.refresh(incident)
        return incident
    except Exception:
        db.rollback()
        raise


@router.post(
    "/{incident_id}/accept",
    response_model=IncidentResponse,
    summary="Accept an emergency incident as a volunteer responder",
)
def accept_incident(
    incident_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(require_roles(UserRole.VOLUNTEER))],
    db: Annotated[Session, Depends(get_db)],
) -> Incident:
    """Accept a pending emergency incident for volunteer response.

    Transitions incident status from PENDING to ASSIGNED and records an
    assignment with ACCEPTED status for the authenticated volunteer.
    """
    volunteer = db.query(Volunteer).filter(Volunteer.user_id == current_user.id).first()
    if not volunteer:
        volunteer = Volunteer(user_id=current_user.id, is_available=True)
        db.add(volunteer)
        db.flush()

    # Lock incident row to prevent concurrent assignment races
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

    if incident.status != IncidentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot accept incident with status '{incident.status.value}'. Only PENDING incidents can be accepted.",
        )

    # Prevent duplicate assignment for the same volunteer and incident
    existing_assignment = (
        db.query(IncidentAssignment)
        .filter(
            IncidentAssignment.incident_id == incident.id,
            IncidentAssignment.volunteer_id == volunteer.id,
        )
        .first()
    )
    if existing_assignment:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Volunteer is already assigned to this incident",
        )

    # Double check no active assignment exists
    active_assignment = (
        db.query(IncidentAssignment)
        .filter(
            IncidentAssignment.incident_id == incident.id,
            IncidentAssignment.status.in_([
                AssignmentStatus.ASSIGNED,
                AssignmentStatus.ACCEPTED,
                AssignmentStatus.IN_PROGRESS,
            ]),
        )
        .first()
    )
    if active_assignment:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Incident is already assigned to a responder",
        )

    now = datetime.now(timezone.utc)
    assignment = IncidentAssignment(
        incident_id=incident.id,
        volunteer_id=volunteer.id,
        status=AssignmentStatus.ACCEPTED,
        assigned_at=now,
    )
    incident.status = IncidentStatus.ASSIGNED

    try:
        db.add(assignment)
        db.flush()

        if incident.reporter_id:
            create_notification(
                db,
                user_id=incident.reporter_id,
                incident_id=incident.id,
                notification_type=NotificationType.INCIDENT_ASSIGNED,
                title="Volunteer Assigned",
                message=f"A volunteer responder has accepted your incident report '{incident.title or 'Emergency'}'.",
            )

        create_notification(
            db,
            user_id=current_user.id,
            incident_id=incident.id,
            notification_type=NotificationType.INCIDENT_ASSIGNED,
            title="Incident Assignment Accepted",
            message=f"You have accepted the response assignment for incident '{incident.title or 'Emergency'}'.",
        )

        db.commit()
        db.refresh(incident)

        # Schedule push delivery strictly after successful database commit
        # Only notify the reporter (do NOT echo back to the volunteer who just accepted)
        if incident.reporter_id and incident.reporter_id != current_user.id:
            background_tasks.add_task(
                dispatch_push_to_users_task,
                user_ids=[incident.reporter_id],
                title="Volunteer Assigned",
                body=f"{current_user.full_name} has accepted your incident report '{incident.title or 'Emergency'}'.",
                data={
                    "incident_id": str(incident.id),
                    "event_type": "INCIDENT_ASSIGNED",
                },
            )

        return incident
    except Exception:
        db.rollback()
        raise


@router.patch(
    "/{incident_id}/status",
    response_model=IncidentResponse,
    summary="Update the lifecycle status of an emergency incident",
)
def update_incident_status(
    incident_id: uuid.UUID,
    status_in: IncidentStatusUpdate,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(require_roles(UserRole.VOLUNTEER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> Incident:
    """Update an incident's lifecycle status.

    For volunteers:
    - Must hold an active assignment for this incident.
    - Allowed transitions:
        ASSIGNED -> IN_PROGRESS
        IN_PROGRESS -> RESOLVED
    - Disallowed transitions return 400 Bad Request.

    For administrators:
    - May update incident status directly.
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
    target_status = status_in.status
    old_status = incident.status

    if current_user.role == UserRole.VOLUNTEER:
        volunteer = db.query(Volunteer).filter(Volunteer.user_id == current_user.id).first()
        if not volunteer:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Volunteer profile not found",
            )

        assignment = (
            db.query(IncidentAssignment)
            .filter(
                IncidentAssignment.incident_id == incident.id,
                IncidentAssignment.volunteer_id == volunteer.id,
            )
            .with_for_update()
            .first()
        )
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation not permitted: You do not have an active assignment for this incident",
            )

        if incident.status == IncidentStatus.ASSIGNED and target_status == IncidentStatus.IN_PROGRESS:
            incident.status = IncidentStatus.IN_PROGRESS
            assignment.status = AssignmentStatus.IN_PROGRESS
            assignment.responded_at = now
        elif incident.status == IncidentStatus.IN_PROGRESS and target_status == IncidentStatus.RESOLVED:
            incident.status = IncidentStatus.RESOLVED
            assignment.status = AssignmentStatus.COMPLETED
            assignment.completed_at = now
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status transition from '{incident.status.value}' to '{target_status.value}'",
            )
    elif current_user.role == UserRole.ADMIN:
        incident.status = target_status
        if target_status == IncidentStatus.RESOLVED:
            for assignment in incident.assignments:
                if assignment.status != AssignmentStatus.COMPLETED:
                    assignment.status = AssignmentStatus.COMPLETED
                    assignment.completed_at = now

    try:
        if old_status != target_status:
            if incident.reporter_id:
                create_notification(
                    db,
                    user_id=incident.reporter_id,
                    incident_id=incident.id,
                    notification_type=NotificationType.INCIDENT_STATUS_UPDATED,
                    title="Incident Status Updated",
                    message=f"Incident '{incident.title or 'Emergency'}' status has been updated to {target_status.value}.",
                )

            notified_volunteers: set[uuid.UUID] = set()
            if current_user.role == UserRole.VOLUNTEER:
                notified_volunteers.add(current_user.id)
            elif current_user.role == UserRole.ADMIN:
                for a in incident.assignments:
                    if (
                        a.volunteer
                        and a.status in (
                            AssignmentStatus.ASSIGNED,
                            AssignmentStatus.ACCEPTED,
                            AssignmentStatus.IN_PROGRESS,
                            AssignmentStatus.COMPLETED,
                        )
                    ):
                        notified_volunteers.add(a.volunteer.user_id)

            for vol_user_id in notified_volunteers:
                if vol_user_id != incident.reporter_id:
                    create_notification(
                        db,
                        user_id=vol_user_id,
                        incident_id=incident.id,
                        notification_type=NotificationType.INCIDENT_STATUS_UPDATED,
                        title="Incident Status Updated",
                        message=f"Incident '{incident.title or 'Emergency'}' status has been updated to {target_status.value}.",
                    )

        db.commit()
        db.refresh(incident)

        # Schedule push delivery strictly after successful database commit ONLY if status actually changed
        if old_status != target_status:
            push_recipients: list[uuid.UUID] = []
            if incident.reporter_id:
                push_recipients.append(incident.reporter_id)
            for vol_user_id in notified_volunteers:
                push_recipients.append(vol_user_id)
            push_recipients = list(dict.fromkeys(push_recipients))

            background_tasks.add_task(
                dispatch_push_to_users_task,
                user_ids=push_recipients,
                title="Incident Status Updated",
                body=f"Incident '{incident.title or 'Emergency'}' status has been updated to {target_status.value}.",
                data={
                    "incident_id": str(incident.id),
                    "event_type": "INCIDENT_STATUS_UPDATED",
                    "status": target_status.value,
                },
            )

        return incident
    except Exception:
        db.rollback()
        raise


@router.post(
    "/{incident_id}/media",
    response_model=IncidentMediaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and attach an image to an incident",
)
async def upload_incident_media(
    incident_id: uuid.UUID,
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> IncidentMedia:
    """Upload an image file and attach it to an existing incident report.

    Validates:
    - Incident exists (404 Not Found)
    - Ownership or ADMIN role (403 Forbidden)
    - Image format, size, MIME type, and magic bytes integrity
    """
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )

    # Authorization: Owner or Admin
    if incident.reporter_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operation not permitted: You do not own this incident",
        )

    content = await file.read()

    # Validate image upload (size, extension, MIME, magic bytes)
    extension, mime_type = validate_image_upload(file, content)

    # Persist file securely
    file_url, saved_path = save_media_file(content, extension)

    media_record = IncidentMedia(
        incident_id=incident.id,
        uploader_id=current_user.id,
        media_type=MediaType.IMAGE,
        file_url=file_url,
        file_name=file.filename,
        file_size=len(content),
        content_type=mime_type,
    )

    # Attempt AI classification (Assistance only: never modifies incident and never fails upload)
    if settings.AI_ENABLED:
        try:
            classifier = get_classifier()
            ai_result = classifier.classify_image(saved_path)
            media_record.ai_predicted_category = ai_result.predicted_category
            media_record.ai_confidence = ai_result.confidence
            status_val = (
                ai_result.status.value
                if hasattr(ai_result.status, "value")
                else str(ai_result.status)
            )
            media_record.ai_status = status_val
            media_record.ai_processed_at = datetime.now(timezone.utc)
            if status_val == "SUCCESS":
                media_record.ai_error = None
            else:
                media_record.ai_error = ai_result.error or ai_result.details
        except Exception as exc:
            # Fault-tolerant fallback: AI error must never suppress media upload or incident report
            media_record.ai_status = "FAILED"
            media_record.ai_error = f"AI processing error: {str(exc)}"
    # Supplementary Severity Re-Analysis with Visual Evidence (Non-blocking)
    if settings.AI_SEVERITY_ENABLED and media_record.ai_status == "SUCCESS":
        try:
            severity_analyzer = get_severity_analyzer()
            reanalysis_req = SeverityAnalysisRequest(
                title=incident.title,
                description=incident.description,
                incident_type=incident.incident_type,
                image_category=media_record.ai_predicted_category,
                image_confidence=media_record.ai_confidence,
            )
            reanalysis_res = severity_analyzer.analyze_severity(reanalysis_req)
            incident.ai_suggested_severity = reanalysis_res.suggested_severity
            incident.ai_severity_confidence = reanalysis_res.confidence
            incident.ai_severity_reasoning = reanalysis_res.reasoning
            incident.ai_severity_factors = reanalysis_res.risk_factors
            reanalysis_status = (
                reanalysis_res.status.value
                if hasattr(reanalysis_res.status, "value")
                else str(reanalysis_res.status)
            )
            incident.ai_severity_status = reanalysis_status
            incident.ai_severity_processed_at = datetime.now(timezone.utc)
            # Note: No duplicate volunteer broadcast push notification dispatched
        except Exception:
            pass

    try:
        db.add(media_record)
        db.commit()
        db.refresh(media_record)
        return media_record
    except Exception:
        db.rollback()
        remove_media_file(saved_path)
        raise


@router.get(
    "/{incident_id}/media",
    response_model=list[IncidentMediaResponse],
    summary="List all media attachments for an incident",
)
def list_incident_media(
    incident_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[IncidentMedia]:
    """Retrieve all media attachments associated with an incident ordered by upload time."""
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )
    return (
        db.query(IncidentMedia)
        .filter(IncidentMedia.incident_id == incident_id)
        .order_by(IncidentMedia.created_at.asc())
        .all()
    )

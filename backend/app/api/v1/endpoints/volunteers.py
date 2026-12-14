"""Volunteer self-service API endpoints for mobile live telemetry and on-duty controls."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.models.volunteer import Volunteer
from app.schemas.volunteer import (
    VolunteerAvailabilityUpdate,
    VolunteerLocationUpdate,
    VolunteerProfileResponse,
)

router = APIRouter(prefix="/volunteers", tags=["Volunteers"])


def _get_or_create_volunteer_profile(user: User, db: Session) -> Volunteer:
    """Retrieve the volunteer profile for the authenticated volunteer or initialize if missing."""
    profile = user.volunteer_profile
    if not profile:
        profile = (
            db.query(Volunteer)
            .filter(Volunteer.user_id == user.id)
            .first()
        )
    if not profile:
        profile = Volunteer(
            user_id=user.id,
            is_available=True,
        )
        db.add(profile)
        db.flush()
    return profile


@router.get(
    "/me",
    response_model=VolunteerProfileResponse,
    summary="Get current volunteer's operational profile and status",
)
def get_my_volunteer_profile(
    current_user: Annotated[User, Depends(require_roles(UserRole.VOLUNTEER))],
    db: Annotated[Session, Depends(get_db)],
) -> Volunteer:
    """Fetch the authenticated volunteer's on-duty status and last known location."""
    profile = _get_or_create_volunteer_profile(current_user, db)
    db.commit()
    db.refresh(profile)
    return profile


@router.patch(
    "/me/location",
    response_model=VolunteerProfileResponse,
    summary="Update current volunteer's live GPS coordinates",
)
def update_my_location(
    location_in: VolunteerLocationUpdate,
    current_user: Annotated[User, Depends(require_roles(UserRole.VOLUNTEER))],
    db: Annotated[Session, Depends(get_db)],
) -> Volunteer:
    """Update volunteer's live coordinates and refresh the freshness timestamp."""
    profile = _get_or_create_volunteer_profile(current_user, db)
    profile.current_latitude = location_in.latitude
    profile.current_longitude = location_in.longitude
    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile


@router.patch(
    "/me/availability",
    response_model=VolunteerProfileResponse,
    summary="Toggle volunteer on-duty / off-duty availability",
)
def update_my_availability(
    avail_in: VolunteerAvailabilityUpdate,
    current_user: Annotated[User, Depends(require_roles(UserRole.VOLUNTEER))],
    db: Annotated[Session, Depends(get_db)],
) -> Volunteer:
    """Toggle volunteer's availability for receiving emergency nearest-N dispatch alerts."""
    profile = _get_or_create_volunteer_profile(current_user, db)
    profile.is_available = avail_in.is_available
    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return profile

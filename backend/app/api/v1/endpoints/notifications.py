from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from urllib.parse import unquote

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.notification import Notification
from app.models.user import User
from app.schemas.device_token import (
    DeviceTokenDeregisterResponse,
    DeviceTokenRegisterRequest,
    DeviceTokenRegisterResponse,
)
from app.schemas.notification import (
    NotificationReadAllResponse,
    NotificationResponse,
    NotificationUnreadCountResponse,
)
from app.services.device_token_service import (
    deregister_device_token,
    register_or_update_device_token,
)
from app.services.notification_service import (
    get_unread_count,
    get_user_notifications,
    mark_all_notifications_as_read,
    mark_notification_as_read,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=list[NotificationResponse],
    summary="List notifications for current user",
)
def list_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[
        int,
        Query(ge=1, le=100, description="Maximum number of notifications to return"),
    ] = 50,
    offset: Annotated[
        int,
        Query(ge=0, description="Number of notifications to skip"),
    ] = 0,
    unread_only: Annotated[
        bool,
        Query(description="Filter to only unread notifications"),
    ] = False,
) -> list[Notification]:
    """Retrieve notifications belonging to the authenticated user, ordered newest first."""
    return get_user_notifications(
        db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        unread_only=unread_only,
    )


@router.get(
    "/unread-count",
    response_model=NotificationUnreadCountResponse,
    summary="Get unread notification count",
)
def get_unread_notification_count(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    """Return the number of unread notifications for the currently authenticated user."""
    count = get_unread_count(db, user_id=current_user.id)
    return {"unread_count": count}


@router.patch(
    "/read-all",
    response_model=NotificationReadAllResponse,
    summary="Mark all notifications as read",
)
def mark_all_as_read(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, int]:
    """Mark all unread notifications for the authenticated user as read."""
    count = mark_all_notifications_as_read(db, user_id=current_user.id)
    try:
        db.commit()
        return {"updated_count": count}
    except Exception:
        db.rollback()
        raise


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark a notification as read",
)
def mark_single_as_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Notification:
    """Mark a specific notification as read for the authenticated user."""
    notification = mark_notification_as_read(
        db,
        notification_id=notification_id,
        user_id=current_user.id,
    )
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    try:
        db.commit()
        db.refresh(notification)
        return notification
    except Exception:
        db.rollback()
        raise


@router.post(
    "/devices",
    response_model=DeviceTokenRegisterResponse,
    status_code=status.HTTP_200_OK,
    summary="Register or update device push token",
)
def register_device(
    payload: DeviceTokenRegisterRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DeviceTokenRegisterResponse:
    """Register a device push token for the authenticated user, or transfer ownership if already registered."""
    token_str = payload.token.strip()
    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Token cannot be empty or whitespace only",
        )

    record = register_or_update_device_token(
        db,
        user_id=current_user.id,
        token=token_str,
        platform=payload.platform,
    )
    try:
        db.commit()
        return DeviceTokenRegisterResponse(
            message="Device token registered successfully",
            platform=record.platform,
        )
    except Exception:
        db.rollback()
        raise


@router.delete(
    "/devices/{token:path}",
    response_model=DeviceTokenDeregisterResponse,
    summary="Deregister a device push token",
)
def deregister_device(
    token: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> DeviceTokenDeregisterResponse:
    """Deregister an existing device push token belonging to the authenticated user."""
    token_str = unquote(token).strip()
    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device token not found",
        )

    deleted = deregister_device_token(
        db,
        user_id=current_user.id,
        token=token_str,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device token not found",
        )

    try:
        db.commit()
        return DeviceTokenDeregisterResponse(
            message="Device token deregistered successfully",
        )
    except Exception:
        db.rollback()
        raise


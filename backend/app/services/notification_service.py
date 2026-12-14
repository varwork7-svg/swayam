from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.models.enums import NotificationType
from app.models.notification import Notification


def create_notification(
    db: Session,
    *,
    user_id: uuid.UUID,
    notification_type: NotificationType,
    title: str,
    message: str,
    incident_id: uuid.UUID | None = None,
) -> Notification:
    """Create and persist an in-database notification within the current transaction.

    Adds the notification to the session and flushes so its generated ID and default
    attributes are populated without committing the transaction. The caller remains
    responsible for committing the enclosing transaction.
    """
    notification = Notification(
        user_id=user_id,
        incident_id=incident_id,
        notification_type=notification_type,
        title=title,
        message=message,
        is_read=False,
    )
    db.add(notification)
    db.flush()
    return notification


def get_user_notifications(
    db: Session,
    *,
    user_id: uuid.UUID,
    limit: int = 50,
    offset: int = 0,
    unread_only: bool = False,
) -> list[Notification]:
    """Retrieve notifications for a user ordered by creation time descending."""
    query = db.query(Notification).filter(Notification.user_id == user_id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()


def get_unread_count(db: Session, *, user_id: uuid.UUID) -> int:
    """Return the count of unread notifications for a user."""
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .count()
    )


def mark_notification_as_read(
    db: Session,
    *,
    notification_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Notification | None:
    """Mark a single notification as read if it belongs to the user.

    Flushes changes to the session without committing. Returns the updated notification or None.
    """
    notification = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == user_id)
        .first()
    )
    if notification and not notification.is_read:
        notification.is_read = True
        db.flush()
    return notification


def mark_all_notifications_as_read(db: Session, *, user_id: uuid.UUID) -> int:
    """Mark all unread notifications as read for a given user.

    Flushes changes to the session without committing. Returns number of updated notifications.
    """
    unread_notifications = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .all()
    )
    for n in unread_notifications:
        n.is_read = True
    if unread_notifications:
        db.flush()
    return len(unread_notifications)

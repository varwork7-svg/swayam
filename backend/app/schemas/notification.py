from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import NotificationType


class NotificationResponse(BaseModel):
    """Notification response schema serialized from database entity."""

    id: uuid.UUID
    incident_id: uuid.UUID | None = None
    notification_type: NotificationType
    title: str
    message: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationUnreadCountResponse(BaseModel):
    """Response schema for unread notification count."""

    unread_count: int


class NotificationReadAllResponse(BaseModel):
    """Response schema for marking all notifications as read."""

    updated_count: int


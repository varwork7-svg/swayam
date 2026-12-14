from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.device_token import DeviceToken
from app.models.enums import DevicePlatform


def register_or_update_device_token(
    db: Session,
    *,
    user_id: uuid.UUID,
    token: str,
    platform: DevicePlatform,
) -> DeviceToken:
    """Register a new device token, or update ownership/platform if it already exists.

    Uses PostgreSQL ON CONFLICT (token) DO UPDATE to ensure race-free, idempotent
    registration and atomic ownership transfer between users on shared devices.
    Flushes changes to populate fields without committing the transaction.
    """
    stmt = (
        insert(DeviceToken)
        .values(
            id=uuid.uuid4(),
            user_id=user_id,
            token=token,
            platform=platform,
        )
        .on_conflict_do_update(
            index_elements=["token"],
            set_={
                "user_id": user_id,
                "platform": platform,
                "updated_at": func.now(),
            },
        )
        .returning(DeviceToken)
        .execution_options(populate_existing=True)
    )
    result = db.execute(stmt)
    db.flush()
    return result.scalar_one()


def deregister_device_token(
    db: Session,
    *,
    user_id: uuid.UUID,
    token: str,
) -> bool:
    """Delete a device token if and only if it belongs to the specified user.

    Returns True if a matching token was deleted, False if the token was not found
    or belonged to another user. Flushes changes without committing.
    """
    token_record = (
        db.query(DeviceToken)
        .filter(
            DeviceToken.token == token,
            DeviceToken.user_id == user_id,
        )
        .first()
    )
    if not token_record:
        return False

    db.delete(token_record)
    db.flush()
    return True


def get_device_tokens_for_user(
    db: Session,
    *,
    user_id: uuid.UUID,
) -> list[DeviceToken]:
    """Retrieve all active device tokens registered to a user."""
    return (
        db.query(DeviceToken)
        .filter(DeviceToken.user_id == user_id)
        .order_by(DeviceToken.created_at.desc())
        .all()
    )

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import EmergencyContact, User
from app.schemas.contact import (
    EmergencyContactCreate,
    EmergencyContactResponse,
    EmergencyContactUpdate,
)

router = APIRouter(prefix="/contacts", tags=["Emergency Contacts"])


@router.post(
    "",
    response_model=EmergencyContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an emergency contact",
)
def create_emergency_contact(
    contact_in: EmergencyContactCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> EmergencyContact:
    """Create an emergency contact for the currently authenticated user."""
    contact = EmergencyContact(
        user_id=current_user.id,
        name=contact_in.name,
        phone_number=contact_in.phone_number,
        relationship=contact_in.relationship,
    )
    try:
        db.add(contact)
        db.commit()
        db.refresh(contact)
        return contact
    except Exception:
        db.rollback()
        raise


@router.get(
    "",
    response_model=list[EmergencyContactResponse],
    summary="List emergency contacts",
)
def list_emergency_contacts(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[EmergencyContact]:
    """Return all emergency contacts belonging to the currently authenticated user."""
    return (
        db.query(EmergencyContact)
        .filter(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.created_at.asc())
        .all()
    )


@router.put(
    "/{contact_id}",
    response_model=EmergencyContactResponse,
    summary="Update an emergency contact",
)
def update_emergency_contact(
    contact_id: uuid.UUID,
    contact_in: EmergencyContactUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> EmergencyContact:
    """Update an emergency contact belonging to the currently authenticated user."""
    contact = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.user_id == current_user.id,
        )
        .first()
    )
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency contact not found",
        )

    update_data = contact_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(contact, field, value)

    try:
        db.commit()
        db.refresh(contact)
        return contact
    except Exception:
        db.rollback()
        raise


@router.delete(
    "/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete an emergency contact",
)
def delete_emergency_contact(
    contact_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Delete an emergency contact belonging to the currently authenticated user."""
    contact = (
        db.query(EmergencyContact)
        .filter(
            EmergencyContact.id == contact_id,
            EmergencyContact.user_id == current_user.id,
        )
        .first()
    )
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency contact not found",
        )

    try:
        db.delete(contact)
        db.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception:
        db.rollback()
        raise

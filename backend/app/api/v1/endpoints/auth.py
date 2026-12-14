from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.credential import UserCredential
from app.models.enums import UserRole
from app.models.user import User
from app.models.volunteer import Volunteer
from app.schemas.token import Token
from app.schemas.user import UserCreate, UserLogin, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user (Citizen or Volunteer)",
)
def register(
    user_in: UserCreate,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Register a new citizen or volunteer user with hashed credentials."""
    # Check phone number uniqueness
    existing_phone = db.query(User).filter(User.phone_number == user_in.phone_number).first()
    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number is already registered",
        )

    # Check email uniqueness if email provided
    if user_in.email:
        existing_email = db.query(User).filter(User.email == user_in.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email address is already registered",
            )

    # Create user and credentials in a single atomic transaction
    new_user = User(
        full_name=user_in.full_name,
        phone_number=user_in.phone_number,
        email=user_in.email,
        role=user_in.role,
        is_active=True,
    )
    db.add(new_user)
    db.flush()

    # Securely hash password and store credentials in user_credentials
    hashed = hash_password(user_in.password)
    credentials = UserCredential(
        user_id=new_user.id,
        hashed_password=hashed,
    )
    db.add(credentials)

    # If registering as Volunteer, initialize volunteer profile
    if user_in.role == UserRole.VOLUNTEER:
        volunteer_profile = Volunteer(
            user_id=new_user.id,
            is_available=True,
        )
        db.add(volunteer_profile)

    db.commit()
    db.refresh(new_user)
    return new_user


@router.post(
    "/login",
    response_model=Token,
    summary="Authenticate and receive JWT access token",
)
def login(
    user_in: UserLogin,
    db: Annotated[Session, Depends(get_db)],
) -> Token:
    """Authenticate using phone number or email and password."""
    user = db.query(User).filter(
        or_(
            User.phone_number == user_in.identifier,
            User.email == user_in.identifier.lower(),
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect phone/email or password",
        )

    # Retrieve associated credentials
    credentials = db.query(UserCredential).filter(UserCredential.user_id == user.id).first()
    if not credentials or not verify_password(user_in.password, credentials.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect phone/email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account",
        )

    # Generate signed JWT access token
    access_token = create_access_token(
        subject=user.id,
        role=user.role.value,
    )
    return Token(access_token=access_token, token_type="bearer")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
)
def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return the profile of the currently authenticated user."""
    return current_user


@router.get(
    "/admin-test",
    summary="Role-guarded endpoint for Administrator verification",
)
def admin_only_test(
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
) -> dict[str, str]:
    """Protected endpoint accessible exclusively by users with ADMIN role."""
    return {
        "message": "Access granted: Administrator role verified",
        "admin_id": str(current_user.id),
        "admin_name": current_user.full_name,
    }

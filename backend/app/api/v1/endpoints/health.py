from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="System health and database connectivity check",
)
def check_health(
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    """Verify application status and database availability."""
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "database": "connected",
    }

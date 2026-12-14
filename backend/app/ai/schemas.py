from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, ConfigDict, Field


class ClassifierCategory(str, Enum):
    """Target incident classification categories."""
    FIRE = "Fire"
    ROAD_ACCIDENT = "Road Accident"
    FLOOD = "Flood"
    OTHER = "Other"


class AIStatus(str, Enum):
    """Lifecycle status of AI inference processing."""
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    UNAVAILABLE = "UNAVAILABLE"
    FALLBACK = "FALLBACK"


class ClassificationResult(BaseModel):
    """Standardized result returned by image classifiers."""

    predicted_category: str | None = Field(
        default=None,
        description="Predicted incident category (Fire, Road Accident, Flood, Other)",
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0",
    )
    status: AIStatus = Field(
        ...,
        description="Inference execution status: PENDING, SUCCESS, FAILED, or UNAVAILABLE",
    )
    error: str | None = Field(
        default=None,
        description="Error message if inference failed or was skipped",
    )
    details: str | None = Field(
        default=None,
        description="Additional diagnostic or prototype information",
    )

    model_config = ConfigDict(from_attributes=True)

from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas import AIStatus
from app.models.enums import IncidentSeverity, IncidentType


class SeverityAnalysisSource(str, Enum):
    """Source of the AI severity evaluation."""
    LOCAL_RULE_BASED = "LOCAL_RULE_BASED"
    GEMINI_ONLINE = "GEMINI_ONLINE"
    FALLBACK = "FALLBACK"
    DEFAULT = "DEFAULT"


class SeverityAnalysisRequest(BaseModel):
    """Normalized input payload for incident severity analysis."""

    title: str | None = Field(
        default=None,
        description="Short summary or title of the emergency incident",
    )
    description: str | None = Field(
        default=None,
        description="Detailed emergency description or caller transcript",
    )
    incident_type: IncidentType | str | None = Field(
        default=None,
        description="Categorical incident type (FIRE, ROAD_ACCIDENT, FLOOD, etc.)",
    )
    image_category: str | None = Field(
        default=None,
        description="AI predicted image category from visual classifier (Fire, Road Accident, Flood, Other)",
    )
    image_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Confidence score of the visual image classifier",
    )

    model_config = ConfigDict(from_attributes=True)


class SeverityAnalysisResult(BaseModel):
    """Standardized output schema for AI severity recommendations."""

    suggested_severity: IncidentSeverity = Field(
        ...,
        description="Recommended emergency severity level (LOW, MEDIUM, HIGH, CRITICAL)",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Estimated confidence in the severity recommendation",
    )
    status: AIStatus = Field(
        ...,
        description="Execution status (SUCCESS, FALLBACK, UNAVAILABLE, FAILED)",
    )
    reasoning: str = Field(
        ...,
        description="Transparent diagnostic rationale explaining the recommended severity",
    )
    risk_factors: list[str] = Field(
        default_factory=list,
        description="Extracted key risk indicators (e.g. trapped_occupants, explosion_hazard)",
    )
    analysis_source: SeverityAnalysisSource = Field(
        default=SeverityAnalysisSource.LOCAL_RULE_BASED,
        description="Engine that generated the recommendation",
    )
    is_critical_override: bool = Field(
        default=False,
        description="True if non-cancellable critical hazard safeguards were triggered",
    )
    raw_score: float | None = Field(
        default=None,
        description="Internal heuristic score for testing and calibration",
    )
    details: str | None = Field(
        default=None,
        description="Diagnostic or error details if inference failed or fell back",
    )

    model_config = ConfigDict(from_attributes=True)


class GeminiSeverityResponseSchema(BaseModel):
    """Strict response validation schema for Gemini structured output."""

    severity: IncidentSeverity = Field(
        ...,
        description="Predicted incident severity level (LOW, MEDIUM, HIGH, CRITICAL)",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence estimate between 0.0 and 1.0",
    )
    reasoning: str = Field(
        ...,
        description="Brief, clear explanation of the assessment",
    )
    risk_factors: list[str] = Field(
        default_factory=list,
        description="List of detected risk factors",
    )

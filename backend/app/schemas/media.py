from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import MediaType


class IncidentMediaResponse(BaseModel):
    """Schema for incident media attachment response."""

    id: uuid.UUID = Field(..., description="Unique media record identifier")
    incident_id: uuid.UUID = Field(..., description="ID of the associated incident")
    uploader_id: uuid.UUID | None = Field(default=None, description="User ID of the uploader")
    media_type: MediaType = Field(..., description="Type of media attachment (IMAGE, VIDEO, AUDIO)")
    file_url: str = Field(..., description="Accessible URL/path to retrieve the file")
    file_name: str | None = Field(default=None, description="Original uploaded filename")
    file_size: int | None = Field(default=None, description="File size in bytes")
    content_type: str | None = Field(default=None, description="MIME content type of the media")
    ai_predicted_category: str | None = Field(default=None, description="AI predicted incident category")
    ai_confidence: float | None = Field(default=None, description="AI confidence score between 0.0 and 1.0")
    ai_status: str | None = Field(default=None, description="AI processing status (UNAVAILABLE, SUCCESS, FAILED)")
    ai_processed_at: datetime | None = Field(default=None, description="Timestamp of AI processing")
    ai_error: str | None = Field(default=None, description="AI error or diagnostic information")
    created_at: datetime = Field(..., description="Timestamp when the media was uploaded")

    model_config = ConfigDict(from_attributes=True)

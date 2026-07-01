from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class InterviewResponse(BaseModel):
    id: str
    user_id: str
    # Optional display name (from Mockwin or a user-supplied title)
    title: str | None = None
    # ISO date string for display; mirrors created_at
    date: str | None = None
    # Composite overall score (average of technical + communication)
    overall_score: int | None = None
    technical_score: int
    communication_score: int
    # These two scores are not always available from Mockwin; default to 0
    problem_solving_score: int = 0
    clarity_score: int = 0
    feedback_text: str | None = None
    question_level_breakdown: dict[str, Any] | list[Any] | None = None
    created_at: datetime


class InterviewCreateRequest(BaseModel):
    technical_score: int = Field(..., ge=0, le=100)
    communication_score: int = Field(..., ge=0, le=100)
    feedback_text: str | None = Field(default=None, max_length=5000)
    question_level_breakdown: dict[str, Any] | list[Any] | None = None

    @field_validator("question_level_breakdown")
    @classmethod
    def validate_question_level_breakdown(cls, value):
        if value is None:
            return value

        if isinstance(value, dict) and len(value) > 50:
            raise ValueError("question_level_breakdown cannot contain more than 50 keys.")

        if isinstance(value, list) and len(value) > 50:
            raise ValueError("question_level_breakdown cannot contain more than 50 items.")

        return value


class InterviewCreateResponse(BaseModel):
    message: str
    interview: InterviewResponse


class InterviewSyncResponse(BaseModel):
    message: str
    synced_count: int
    # Alias used by the frontend: apiSyncInterviews() reads .synced
    synced: int = 0
    new_records: int
    updated_records: int
    xp_awarded: bool
    recommendation_triggered: bool
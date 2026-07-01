from typing import Any

from pydantic import BaseModel, Field, field_validator


class TestAttemptHistoryItem(BaseModel):
    user_id: str
    test_id: int
    score: int = Field(ge=0, le=100)
    topic_breakdown: dict[str, Any] | list[Any] | None = None
    attempt_count: int = Field(ge=1)
    time_taken: int = Field(ge=0, le=86400)

    @field_validator("topic_breakdown")
    @classmethod
    def validate_topic_breakdown(cls, value):
        if value is None:
            return value

        if isinstance(value, dict) and len(value) > 50:
            raise ValueError("topic_breakdown cannot contain more than 50 keys.")

        if isinstance(value, list) and len(value) > 50:
            raise ValueError("topic_breakdown cannot contain more than 50 items.")

        return value


class TestResponse(BaseModel):
    id: int
    title: str
    topic: str
    level_required: int
    # Flat fields expected by the frontend (derived from the latest attempt)
    status: str = "pending"          # "pending" | "completed" | "failed"
    score: int | None = None         # latest attempt score, null if never attempted
    max_score: int = 100
    duration: str = "45 min"
    topic_breakdown: list[Any] | None = None   # flat list of {topic, score} for the chart
    attempt_history: list[TestAttemptHistoryItem] = []


class TestSubmitRequest(BaseModel):
    score: int = Field(ge=0, le=100)
    time_taken: int = Field(ge=0, le=86400)
    topic_breakdown: dict[str, Any] | list[Any] | None = None

    @field_validator("topic_breakdown")
    @classmethod
    def validate_topic_breakdown(cls, value):
        if value is None:
            return value

        if isinstance(value, dict) and len(value) > 50:
            raise ValueError("topic_breakdown cannot contain more than 50 keys.")

        if isinstance(value, list) and len(value) > 50:
            raise ValueError("topic_breakdown cannot contain more than 50 items.")

        return value


class TestSubmitResponse(BaseModel):
    test_id: int
    score: int
    attempt_count: int
    time_taken: int
    topic_breakdown: dict[str, Any] | list[Any] | None = None
    passed: bool
    newly_passed: bool


class TestBreakdownResponse(BaseModel):
    test_id: int
    title: str
    topic: str
    topic_breakdown: dict[str, Any] | list[Any] | None = None
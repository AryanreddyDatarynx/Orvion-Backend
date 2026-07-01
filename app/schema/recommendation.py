from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class LLMInsightResponse(BaseModel):
    user_id: str
    # Always list[str] — the frontend maps over these directly
    weak_areas: list[str] = []
    strengths: list[str] = []
    # next_actions is an object: {actions: list[str], analytics_context: {...}}
    next_actions: dict[str, Any] | None = None
    readiness_level: str
    confidence_score: float
    generated_at: datetime
    tip_of_day: Optional[str] = None


class RecommendationRefreshResponse(BaseModel):
    message: str
    status: str
    generated_at: datetime | None = None

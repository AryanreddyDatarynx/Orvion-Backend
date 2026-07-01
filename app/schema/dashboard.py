from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DashboardResponse(BaseModel):
    user_id: str
    level: int
    xp: int
    streak_days: int
    readiness_score: Optional[float] = None
    readiness_level: Optional[str] = None
    completed_lessons: int
    total_lessons: int
    completion_pct: float = 0.0
    watched_lessons: int = 0
    pending_lessons: int = 0
    badges_earned: int = 0
    completed_projects: int
    total_projects: int
    total_tests_taken: int
    latest_insight_generated_at: Optional[datetime] = None


class ReadinessScoreResponse(BaseModel):
    readiness_score: float
    level: int

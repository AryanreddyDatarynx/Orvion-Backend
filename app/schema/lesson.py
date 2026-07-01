from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class LessonResponse(BaseModel):
    id: int
    title: str
    level_required: int
    duration: int
    is_locked: bool
    watch_time: int
    completion_status: bool
    rewatch_count: int
    last_accessed_at: datetime | None = None


class LessonProgressRequest(BaseModel):
    watch_time: int = Field(ge=0)
    completion_status: bool
    rewatch_count: int = Field(ge=0)


class LessonProgressResponse(BaseModel):
    user_id: str
    lesson_id: int
    watch_time: int
    completion_status: bool
    rewatch_count: int
    last_accessed_at: datetime | None = None


class NodeStatus(BaseModel):
    node_id: str
    lesson_id: int
    status: str  # "locked" | "active" | "completed"


class ProgressResponse(BaseModel):
    completed_lessons: int
    total_lessons: int
    current_level: int
    total_watch_time: int
    nodes: list[NodeStatus] = []
    # Authoritative list of frontend node_id strings the user has completed.
    # The learning-path UI derives lock/active/completed status from this set.
    completed_nodes: list[str] = []


class CompleteNodeRequest(BaseModel):
    node_id: str = Field(min_length=1, max_length=120)
    xp_reward: Optional[int] = Field(default=0, ge=0, le=10000)


class CompleteNodeResponse(BaseModel):
    success: bool
    node_id: str
    newly_completed: bool
    xp_awarded: int
    new_xp: int
    new_level: int

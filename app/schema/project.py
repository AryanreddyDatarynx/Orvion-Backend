from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class ProjectResponse(BaseModel):
    id: int
    title: str
    level_required: int
    is_locked: bool
    status: str | None = None
    completion_time: int | None = None
    github_url: str | None = None
    code_quality_score: int | None = None


class ProjectUpdateRequest(BaseModel):
    status: Literal[
        "not_started",
        "in_progress",
        "completed",
    ]

    completion_time: int | None = Field(
        default=None,
        ge=0,
    )

    github_url: HttpUrl | None = None

    code_quality_score: int | None = Field(
        default=None,
        ge=0,
        le=100,
    )
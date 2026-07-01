from datetime import date, datetime

from pydantic import BaseModel, Field


class ActivityLogRequest(BaseModel):
    # Frontend sends this as optional — default to 1 minute so a login ping
    # still counts as an active session without requiring the caller to
    # explicitly pass a duration.
    active_time_mins: int = Field(default=1, ge=0, le=1440)


class ActivityLogResponse(BaseModel):
    message: str
    activity_date: date
    active_time_mins: int
    current_streak: int
    # Frontend reads streak_days (alias of current_streak)
    streak_days: int = 0
    inactivity_days: int
    total_xp: int
    # Frontend reads xp (alias of total_xp)
    xp: int = 0


class ActivityHistoryItem(BaseModel):
    user_id: str
    date: date
    active_time_mins: int
    streak_days: int
    inactivity_days: int


class StreakResponse(BaseModel):
    current_streak: int
    longest_streak: int = 0   # frontend reads this field
    history: list[ActivityHistoryItem]


class BadgeResponse(BaseModel):
    id: str
    name: str = ""
    description: str = ""
    icon: str = "award"
    rarity: str = "common"
    is_earned: bool = True
    awarded_at: datetime | None = None


class LeaderboardItem(BaseModel):
    user_id: str
    name: str
    xp: int
    level: int = 1    # frontend LeaderboardEntry expects this
    streak_days: int
    rank: int

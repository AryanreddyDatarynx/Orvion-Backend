from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, ConfigDict


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: EmailStr
    level: int = 1
    xp: int = 0
    streak_days: int = 0
    last_active: Optional[datetime] = None
    program_id: Optional[str] = None
    program: Optional[str] = None
    joined_at: Optional[datetime] = None

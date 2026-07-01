from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    type: str
    message: str
    title: Optional[str] = None
    description: Optional[str] = None
    is_read: bool
    created_at: datetime


class NotificationReadRequest(BaseModel):
    notification_id: str


class NotificationReadResponse(BaseModel):
    message: str
    notification_id: str
    is_read: bool

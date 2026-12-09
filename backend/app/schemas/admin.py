import datetime as dt
import uuid

from pydantic import BaseModel


class AdminDay(BaseModel):
    """One UTC calendar day of platform activity."""

    date: dt.date
    signups: int
    active_users: int
    watched_seconds: int


class AdminOverview(BaseModel):
    total_users: int
    new_users_7d: int
    active_users_7d: int
    learning_paths: int
    videos: int
    notes: int
    completed_videos: int
    watched_seconds_total: int
    watched_seconds_7d: int
    daily: list[AdminDay]


class AdminUser(BaseModel):
    """Account facts and counts only: never note text, comments or video titles."""

    id: uuid.UUID
    email: str
    display_name: str | None
    created_at: dt.datetime
    learning_paths: int
    notes: int
    watched_seconds: int
    last_active_at: dt.datetime | None

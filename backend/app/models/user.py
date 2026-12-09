import uuid
from datetime import datetime

from sqlalchemy import Boolean, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, now_column


class User(Base):
    """Mirror of a Supabase Auth user. `id` is the JWT `sub` claim; there is no password here."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(Text, unique=True)
    display_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
    # Opt-in for the AI features: only then are the user's notes embedded and sent to the provider.
    ai_opt_in: Mapped[bool] = mapped_column(Boolean, server_default=false())

"""FastAPI dependencies shared by routers."""

from functools import lru_cache
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import user_cache
from app.core.auth import TokenClaims, unauthorized, verify_supabase_token
from app.core.errors import ApiError
from app.core.settings import settings
from app.db import get_db
from app.integrations.ai.base import AIProvider
from app.integrations.ai.fake import FakeAIProvider
from app.integrations.ai.openai_client import OpenAICompatibleProvider
from app.integrations.youtube.client import HttpYouTubeClient
from app.integrations.youtube.fake import FakeYouTubeClient
from app.integrations.youtube.models import YouTubeClient
from app.models import User
from app.repositories import ai as ai_repo
from app.repositories import goals as goals_repo
from app.repositories import users as users_repo
from app.services import ai as ai_service
from app.services import goals as goal_rules

# auto_error=False so a missing header gives our 401 envelope instead of FastAPI's 403.
_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> TokenClaims:
    """The verified JWT claims (FastAPI runs this once per request)."""
    if credentials is None:
        raise unauthorized("Not authenticated")
    return await verify_supabase_token(credentials.credentials)


Claims = Annotated[TokenClaims, Depends(get_claims)]


async def get_current_user(db: DbSession, claims: Claims) -> User:
    """Authenticate the request and return the caller's user row.

    The identity comes only from the verified JWT. Every user-scoped query must filter by the
    returned `user.id` (CLAUDE.md rule 1).
    """
    if not claims.email:
        raise unauthorized("Token missing email")
    cached = user_cache.get(claims.user_id, claims.email)
    if cached is not None:
        return cached
    try:
        user = await users_repo.ensure_user(db, claims.user_id, claims.email, claims.display_name)
    except IntegrityError:
        # Same email already belongs to a different user id (e.g. a recreated Supabase account).
        await db.rollback()
        raise HTTPException(status_code=409, detail="Account conflict") from None
    user_cache.put(user)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_admin(claims: Claims, user: CurrentUser) -> User:
    """Gate for /api/v1/admin: the signed token must carry app_metadata.role == "admin"."""
    if not claims.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def resolve_timezone(
    db: AsyncSession, user: User, requested: str | None
) -> tuple[str, ZoneInfo]:
    """The zone that decides what "today" is: the saved goal's, else the browser's, else UTC."""
    goal = await goals_repo.get_goal(db, user.id)
    if goal is not None:
        return goal.timezone, goal_rules.load_timezone(goal.timezone) or ZoneInfo("UTC")
    name = requested or "UTC"
    tz = goal_rules.load_timezone(name)
    if tz is None:
        raise ApiError(422, "INVALID_TIMEZONE", "That isn't a timezone we recognise.")
    return name, tz


@lru_cache
def _fake_youtube_client() -> FakeYouTubeClient:
    return FakeYouTubeClient()


def get_youtube_client() -> YouTubeClient:
    """The fixture-backed fake under APP_ENV=test (CI never hits YouTube), else the real API."""
    if settings.is_test:
        return _fake_youtube_client()
    return HttpYouTubeClient(settings.YOUTUBE_DATA_API_KEY)


YouTube = Annotated[YouTubeClient, Depends(get_youtube_client)]


@lru_cache
def _fake_ai_provider() -> FakeAIProvider:
    return FakeAIProvider()


@lru_cache
def _ai_provider() -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        base_url=settings.AI_BASE_URL,
        api_key=settings.AI_API_KEY,
        chat_model=settings.AI_CHAT_MODEL,
        embed_model=settings.AI_EMBED_MODEL,
        timeout=settings.AI_TIMEOUT_SECONDS,
        embed_dim=settings.AI_EMBED_DIM,
        vision_model=settings.AI_VISION_MODEL,
    )


def get_ai_provider() -> AIProvider:
    """The offline fake under APP_ENV=test (CI never calls a model), else the configured one."""
    return _fake_ai_provider() if settings.is_test else _ai_provider()


AI = Annotated[AIProvider, Depends(get_ai_provider)]


async def require_ai_consent(db: DbSession, user: CurrentUser) -> User:
    """Gate for AI endpoints that call no model: switched on and the caller opted in."""
    if not settings.AI_ENABLED:
        raise ApiError(503, "AI_NOT_CONFIGURED", "AI features are not switched on.")
    if not await ai_repo.get_opt_in(db, user.id):
        raise ApiError(403, "AI_CONSENT_REQUIRED", "Turn on AI features for your notes first.")
    return user


DAILY_LIMIT_ERROR = ("AI_DAILY_LIMIT", "You've reached today's AI limit. Try tomorrow.")


async def require_ai(db: DbSession, user: Annotated[User, Depends(require_ai_consent)]) -> User:
    """Gate for endpoints that call a model: consent plus today's per-user cap."""
    if await ai_service.over_daily_limit(db, user.id):
        raise ApiError(429, *DAILY_LIMIT_ERROR)
    return user


AiUser = Annotated[User, Depends(require_ai)]
AiConsentUser = Annotated[User, Depends(require_ai_consent)]

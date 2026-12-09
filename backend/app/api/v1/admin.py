"""Read-only platform reporting. The router-level dependency guards every route in it."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_admin
from app.repositories import admin as admin_repo
from app.schemas.admin import AdminOverview, AdminUser
from app.schemas.common import Page

router = APIRouter(prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/overview", response_model=AdminOverview)
async def get_overview(db: DbSession) -> AdminOverview:
    return AdminOverview.model_validate(await admin_repo.overview(db, datetime.now(UTC)))


@router.get("/users", response_model=Page[AdminUser])
async def list_users(
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AdminUser]:
    total, rows = await admin_repo.list_users(db, (q or "").strip() or None, limit, offset)
    return Page[AdminUser](
        total=total, limit=limit, offset=offset, items=[AdminUser.model_validate(r) for r in rows]
    )

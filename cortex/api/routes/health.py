import asyncio
import time
from datetime import datetime

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.logging import get_logger
from db.models import DraftEmail as DraftEmailModel, DraftStatus, TriggerEvent, TriggerStatus
from db.session import get_db

logger = get_logger(__name__)
router = APIRouter()


# ── Response models ──────────────────────────────────────────────────────────

class ServiceStatus(BaseModel):
    status: str  # "ok" | "error"
    latency_ms: float | None = None
    error: str | None = None


class HealthOut(BaseModel):
    db: ServiceStatus
    redis: ServiceStatus
    last_ingestion_at: datetime | None
    trigger_counts: dict[str, int]
    draft_counts: dict[str, int]


# ── Checks ───────────────────────────────────────────────────────────────────

async def _check_db(db: AsyncSession) -> ServiceStatus:
    t0 = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
        return ServiceStatus(status="ok", latency_ms=round((time.perf_counter() - t0) * 1000, 2))
    except Exception as exc:
        return ServiceStatus(status="error", error=str(exc))


async def _check_redis() -> ServiceStatus:
    t0 = time.perf_counter()
    try:
        headers = {"Authorization": f"Bearer {settings.UPSTASH_REDIS_TOKEN}"}
        async with httpx.AsyncClient(timeout=3, headers=headers) as client:
            resp = await client.get(f"{settings.UPSTASH_REDIS_URL}/ping")
            resp.raise_for_status()
        return ServiceStatus(status="ok", latency_ms=round((time.perf_counter() - t0) * 1000, 2))
    except Exception as exc:
        return ServiceStatus(status="error", error=str(exc))


# ── Endpoint ─────────────────────────────────────────────────────────────────

@router.get("/health", response_model=HealthOut)
async def health(db: AsyncSession = Depends(get_db)) -> HealthOut:
    db_status, redis_status = await asyncio.gather(_check_db(db), _check_redis())

    last_ingestion: datetime | None = await db.scalar(
        select(func.max(TriggerEvent.created_at))
    )

    trigger_rows = (
        await db.execute(
            select(TriggerEvent.status, func.count(TriggerEvent.id)).group_by(TriggerEvent.status)
        )
    ).all()
    trigger_counts: dict[str, int] = {s.value: 0 for s in TriggerStatus}
    for status, count in trigger_rows:
        trigger_counts[status.value] = count

    draft_rows = (
        await db.execute(
            select(DraftEmailModel.status, func.count(DraftEmailModel.id)).group_by(DraftEmailModel.status)
        )
    ).all()
    draft_counts: dict[str, int] = {s.value: 0 for s in DraftStatus}
    for status, count in draft_rows:
        draft_counts[status.value] = count

    return HealthOut(
        db=db_status,
        redis=redis_status,
        last_ingestion_at=last_ingestion,
        trigger_counts=trigger_counts,
        draft_counts=draft_counts,
    )

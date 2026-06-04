import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import Company, Signal, TriggerEvent, TriggerStatus
from db.session import get_db

logger = get_logger(__name__)
router = APIRouter()


# ── Response models ──────────────────────────────────────────────────────────

class SignalOut(BaseModel):
    id: str
    source: str
    signal_type: str
    signal_detail: str
    source_url: str
    detected_at: datetime
    raw_metadata: dict


class TriggerOut(BaseModel):
    trigger_id: str
    canonical_name: str
    canonical_domain: str
    status: str
    final_score: float | None
    signal_count: int
    composite_freshness: float
    created_at: datetime


class TriggerDetailOut(TriggerOut):
    signals: list[SignalOut]


class RegenerateOut(BaseModel):
    trigger_id: str
    status: str
    task_id: str


# ── Helpers ──────────────────────────────────────────────────────────────────

def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def _parse_uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid {label} format")


async def _fetch_trigger(t_uuid: uuid.UUID, db: AsyncSession, request: Request):
    row = (
        await db.execute(
            select(TriggerEvent, Company)
            .join(Company, TriggerEvent.company_id == Company.id)
            .where(TriggerEvent.id == t_uuid)
        )
    ).first()
    if not row:
        raise HTTPException(
            status_code=404,
            detail={"error": "Trigger not found", "request_id": _req_id(request)},
        )
    return row


def _build_trigger_out(te: TriggerEvent, co: Company) -> TriggerOut:
    return TriggerOut(
        trigger_id=str(te.id),
        canonical_name=co.canonical_name,
        canonical_domain=co.canonical_domain,
        status=te.status.value,
        final_score=te.final_score,
        signal_count=te.signal_count,
        composite_freshness=te.composite_freshness,
        created_at=te.created_at,
    )


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[TriggerOut])
async def list_triggers(
    request: Request,
    status: TriggerStatus | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[TriggerOut]:
    stmt = (
        select(TriggerEvent, Company)
        .join(Company, TriggerEvent.company_id == Company.id)
        .order_by(TriggerEvent.created_at.desc())
    )
    if status is not None:
        stmt = stmt.where(TriggerEvent.status == status)

    rows = (await db.execute(stmt)).all()
    return [_build_trigger_out(te, co) for te, co in rows]


@router.get("/{trigger_id}", response_model=TriggerDetailOut)
async def get_trigger(
    trigger_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TriggerDetailOut:
    t_uuid = _parse_uuid(trigger_id, "trigger_id")
    te, co = await _fetch_trigger(t_uuid, db, request)

    signals = list(
        (await db.execute(select(Signal).where(Signal.trigger_id == te.id))).scalars().all()
    )

    return TriggerDetailOut(
        **_build_trigger_out(te, co).model_dump(),
        signals=[
            SignalOut(
                id=str(s.id),
                source=s.source,
                signal_type=s.signal_type,
                signal_detail=s.signal_detail,
                source_url=s.source_url,
                detected_at=s.detected_at,
                raw_metadata=s.raw_metadata or {},
            )
            for s in signals
        ],
    )


@router.post("/{trigger_id}/regenerate", response_model=RegenerateOut)
async def regenerate_trigger(
    trigger_id: str,
    request: Request,
    customer_id: str = Query(default="default"),
    db: AsyncSession = Depends(get_db),
) -> RegenerateOut:
    t_uuid = _parse_uuid(trigger_id, "trigger_id")
    te, _ = await _fetch_trigger(t_uuid, db, request)

    te.status = TriggerStatus.pending
    await db.commit()

    from workers.celery_app import run_generation_task
    task = run_generation_task.delay(trigger_id, customer_id)

    logger.info("trigger_regenerate_queued", extra={"trigger_id": trigger_id, "task_id": task.id})
    return RegenerateOut(trigger_id=trigger_id, status="pending", task_id=task.id)


@router.delete("/{trigger_id}", status_code=204)
async def discard_trigger(
    trigger_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> None:
    t_uuid = _parse_uuid(trigger_id, "trigger_id")
    te, _ = await _fetch_trigger(t_uuid, db, request)

    te.status = TriggerStatus.discarded
    await db.commit()
    logger.info("trigger_discarded", extra={"trigger_id": trigger_id})

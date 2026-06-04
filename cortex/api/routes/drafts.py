import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import Company, DraftEmail as DraftEmailModel, DraftStatus, Signal, TriggerEvent
from db.session import get_db

logger = get_logger(__name__)
router = APIRouter()


# ── Response models ──────────────────────────────────────────────────────────

class DraftOut(BaseModel):
    draft_id: str
    subject: str
    body: str
    word_count: int
    quality_score: float
    grounding_score: float
    company_name: str
    prospect_name: str
    hook_used: str
    status: str
    created_at: datetime


class DraftDetailOut(DraftOut):
    trigger_id: str
    prospect_role: str
    trigger_status: str
    trigger_final_score: float | None
    signals: list[dict]


class DraftPatchIn(BaseModel):
    subject: str | None = None
    body: str | None = None


# ── Helpers ──────────────────────────────────────────────────────────────────

def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def _parse_uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid draft_id format")


async def _fetch_draft(d_uuid: uuid.UUID, db: AsyncSession, request: Request):
    """Returns (DraftEmailModel, Company) or raises 404."""
    row = (
        await db.execute(
            select(DraftEmailModel, Company)
            .join(TriggerEvent, DraftEmailModel.trigger_id == TriggerEvent.id)
            .join(Company, TriggerEvent.company_id == Company.id)
            .where(DraftEmailModel.id == d_uuid)
        )
    ).first()
    if not row:
        raise HTTPException(
            status_code=404,
            detail={"error": "Draft not found", "request_id": _req_id(request)},
        )
    return row


def _build_draft_out(d: DraftEmailModel, co: Company) -> DraftOut:
    return DraftOut(
        draft_id=str(d.id),
        subject=d.subject,
        body=d.body,
        word_count=d.word_count,
        quality_score=d.quality_score,
        grounding_score=d.grounding_score,
        company_name=co.canonical_name,
        prospect_name=d.prospect_name,
        hook_used=d.hook_used,
        status=d.status.value,
        created_at=d.created_at,
    )


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[DraftOut])
async def list_drafts(
    request: Request,
    status: DraftStatus | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[DraftOut]:
    stmt = (
        select(DraftEmailModel, Company)
        .join(TriggerEvent, DraftEmailModel.trigger_id == TriggerEvent.id)
        .join(Company, TriggerEvent.company_id == Company.id)
        .order_by(DraftEmailModel.created_at.desc())
    )
    if status is not None:
        stmt = stmt.where(DraftEmailModel.status == status)

    rows = (await db.execute(stmt)).all()
    return [_build_draft_out(d, co) for d, co in rows]


@router.get("/{draft_id}", response_model=DraftDetailOut)
async def get_draft(
    draft_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> DraftDetailOut:
    d_uuid = _parse_uuid(draft_id)

    row = (
        await db.execute(
            select(DraftEmailModel, TriggerEvent, Company)
            .join(TriggerEvent, DraftEmailModel.trigger_id == TriggerEvent.id)
            .join(Company, TriggerEvent.company_id == Company.id)
            .where(DraftEmailModel.id == d_uuid)
        )
    ).first()
    if not row:
        raise HTTPException(
            status_code=404,
            detail={"error": "Draft not found", "request_id": _req_id(request)},
        )

    d, te, co = row
    signals = list(
        (await db.execute(select(Signal).where(Signal.trigger_id == te.id))).scalars().all()
    )

    return DraftDetailOut(
        **_build_draft_out(d, co).model_dump(),
        trigger_id=str(te.id),
        prospect_role=d.prospect_role,
        trigger_status=te.status.value,
        trigger_final_score=te.final_score,
        signals=[
            {
                "source": s.source,
                "signal_type": s.signal_type,
                "signal_detail": s.signal_detail,
                "source_url": s.source_url,
                "detected_at": s.detected_at.isoformat(),
            }
            for s in signals
        ],
    )


@router.patch("/{draft_id}", response_model=DraftOut)
async def update_draft(
    draft_id: str,
    body: DraftPatchIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> DraftOut:
    d_uuid = _parse_uuid(draft_id)
    d, co = await _fetch_draft(d_uuid, db, request)

    if body.subject is not None:
        d.subject = body.subject
    if body.body is not None:
        d.body = body.body
        d.word_count = len(body.body.split())

    await db.commit()
    logger.info("draft_updated", extra={"draft_id": draft_id})
    return _build_draft_out(d, co)


@router.post("/{draft_id}/approve", response_model=DraftOut)
async def approve_draft(
    draft_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> DraftOut:
    d_uuid = _parse_uuid(draft_id)
    d, co = await _fetch_draft(d_uuid, db, request)

    d.status = DraftStatus.approved
    await db.commit()
    logger.info("draft_approved", extra={"draft_id": draft_id})
    return _build_draft_out(d, co)


@router.post("/{draft_id}/discard", response_model=DraftOut)
async def discard_draft(
    draft_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> DraftOut:
    d_uuid = _parse_uuid(draft_id)
    d, co = await _fetch_draft(d_uuid, db, request)

    d.status = DraftStatus.discarded
    await db.commit()
    logger.info("draft_discarded", extra={"draft_id": draft_id})
    return _build_draft_out(d, co)

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import ICPConfig as ICPConfigModel
from db.session import get_db
from scoring.schemas import ICPConfig

logger = get_logger(__name__)
router = APIRouter()


# ── Response model ───────────────────────────────────────────────────────────

class ICPOut(BaseModel):
    customer_id: str
    target_company_sizes: list[str]
    target_roles: list[str]
    target_tech_stack: list[str]
    excluded_domains: list[str]
    target_geos: list[str]
    created_at: datetime
    updated_at: datetime


# ── Helpers ──────────────────────────────────────────────────────────────────

def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def _to_out(row: ICPConfigModel) -> ICPOut:
    data = row.config_data or {}
    return ICPOut(
        customer_id=row.customer_id,
        target_company_sizes=data.get("target_company_sizes", []),
        target_roles=data.get("target_roles", []),
        target_tech_stack=data.get("target_tech_stack", []),
        excluded_domains=data.get("excluded_domains", []),
        target_geos=data.get("target_geos", []),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _fetch_icp(customer_id: str, db: AsyncSession, request: Request) -> ICPConfigModel:
    row = await db.scalar(select(ICPConfigModel).where(ICPConfigModel.customer_id == customer_id))
    if not row:
        raise HTTPException(
            status_code=404,
            detail={"error": f"ICP config for '{customer_id}' not found", "request_id": _req_id(request)},
        )
    return row


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/{customer_id}", response_model=ICPOut)
async def get_icp(
    customer_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> ICPOut:
    return _to_out(await _fetch_icp(customer_id, db, request))


@router.post("/", response_model=ICPOut, status_code=201)
async def create_icp(
    body: ICPConfig,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> ICPOut:
    existing = await db.scalar(
        select(ICPConfigModel).where(ICPConfigModel.customer_id == body.customer_id)
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail={
                "error": f"ICP config for '{body.customer_id}' already exists",
                "request_id": _req_id(request),
            },
        )

    row = ICPConfigModel(
        customer_id=body.customer_id,
        config_data=body.model_dump(exclude={"customer_id"}),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    logger.info("icp_created", extra={"customer_id": body.customer_id})
    return _to_out(row)


@router.put("/{customer_id}", response_model=ICPOut)
async def update_icp(
    customer_id: str,
    body: ICPConfig,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> ICPOut:
    row = await _fetch_icp(customer_id, db, request)
    row.config_data = body.model_dump(exclude={"customer_id"})
    await db.commit()
    await db.refresh(row)
    logger.info("icp_updated", extra={"customer_id": customer_id})
    return _to_out(row)

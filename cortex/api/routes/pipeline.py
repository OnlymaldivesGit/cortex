import asyncio

import httpx
from fastapi import APIRouter, Query
from pydantic import BaseModel

from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()


# ── Response models ──────────────────────────────────────────────────────────

class PipelineRunOut(BaseModel):
    task_id: str
    status: str
    customer_id: str


class WorkerInfo(BaseModel):
    worker_count: int
    active_tasks: int
    worker_names: list[str]


class PipelineStatusOut(BaseModel):
    workers: WorkerInfo
    queue_depth: int
    broker: str


# ── Helpers ──────────────────────────────────────────────────────────────────

def _inspect_workers() -> dict:
    """Synchronous Celery inspect — run via asyncio.to_thread."""
    from workers.celery_app import celery_app

    inspect = celery_app.control.inspect(timeout=2)
    active = inspect.active() or {}
    stats = inspect.stats() or {}
    worker_names = list(stats.keys())
    active_tasks = sum(len(tasks) for tasks in active.values())
    return {
        "worker_count": len(worker_names),
        "active_tasks": active_tasks,
        "worker_names": worker_names,
    }


async def _queue_depth() -> int:
    """Check Celery's default Redis queue depth via Upstash REST LLEN."""
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{settings.UPSTASH_REDIS_URL}/llen/celery")
            resp.raise_for_status()
            return int(resp.json().get("result", 0))
    except Exception as exc:
        logger.warning("queue_depth_check_failed", extra={"error": str(exc)})
        return -1


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/run", response_model=PipelineRunOut)
async def run_pipeline(
    customer_id: str = Query(default="default"),
) -> PipelineRunOut:
    from workers.celery_app import run_ingestion_pipeline

    task = run_ingestion_pipeline.delay(customer_id)
    logger.info("pipeline_manually_triggered", extra={"task_id": task.id, "customer_id": customer_id})
    return PipelineRunOut(task_id=task.id, status="queued", customer_id=customer_id)


@router.get("/status", response_model=PipelineStatusOut)
async def pipeline_status() -> PipelineStatusOut:
    worker_data, depth = await asyncio.gather(
        asyncio.to_thread(_inspect_workers),
        _queue_depth(),
        return_exceptions=True,
    )

    if isinstance(worker_data, Exception):
        logger.warning("celery_inspect_failed", extra={"error": str(worker_data)})
        worker_data = {"worker_count": 0, "active_tasks": 0, "worker_names": []}

    if isinstance(depth, Exception):
        depth = -1

    return PipelineStatusOut(
        workers=WorkerInfo(**worker_data),
        queue_depth=depth,
        broker="upstash_redis",
    )

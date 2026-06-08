import asyncio

from celery import Celery
from celery.schedules import crontab

from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)

celery_app = Celery(
    "cortex",
    broker="rediss://:gQAAAAAAATyHAAIgcDFjMWVmODBlMTExZWY0MWMwYTM4OGYzZmU1MjM5ZGZiMg@pure-donkey-81031.upstash.io:6379?ssl_cert_reqs=CERT_NONE",
    backend="rediss://:gQAAAAAAATyHAAIgcDFjMWVmODBlMTExZWY0MWMwYTM4OGYzZmU1MjM5ZGZiMg@pure-donkey-81031.upstash.io:6379?ssl_cert_reqs=CERT_NONE",
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=3600,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "run-ingestion-every-6h": {
            "task": "workers.celery_app.run_ingestion_pipeline",
            "schedule": crontab(minute=0, hour="*/6"),
        },
    },
)


@celery_app.task(name="workers.celery_app.run_ingestion_pipeline")
def run_ingestion_pipeline(customer_id: str = "default") -> dict:
    async def _run() -> dict:
        from db.session import AsyncSessionLocal, init_db
        from ingestion import run_all_workers
        from normalisation.pipeline import normalise_signals
        from scoring.engine import score_trigger

        await init_db()
        signals = await run_all_workers()

        async with AsyncSessionLocal() as db:
            triggers = await normalise_signals(signals, db)

        queued = 0
        async with AsyncSessionLocal() as db:
            for trigger in triggers:
                scored = await score_trigger(trigger, customer_id, db)
                if scored.should_generate:
                    run_generation_task.delay(trigger.trigger_id, customer_id)
                    queued += 1

        logger.info("ingestion_pipeline_done", extra={"triggers": len(triggers), "queued": queued})
        return {"triggers": len(triggers), "queued": queued}

    return asyncio.run(_run())


@celery_app.task(name="workers.celery_app.run_generation_task")
def run_generation_task(trigger_id: str, customer_id: str = "default") -> dict:
    async def _run() -> dict:
        from generation.pipeline import run_generation_pipeline

        draft = await run_generation_pipeline(trigger_id, customer_id)
        return {"trigger_id": trigger_id, "draft_created": draft is not None}

    return asyncio.run(_run())

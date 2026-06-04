import asyncio

from core.logging import get_logger
from ingestion.schemas import RawSignal
from ingestion.workers.github_worker import run_github_worker
from ingestion.workers.huggingface_worker import run_huggingface_worker
from ingestion.workers.jobs_worker import run_jobs_worker
from ingestion.workers.news_worker import run_news_worker

logger = get_logger(__name__)

_WORKERS = {
    "github": run_github_worker,
    "huggingface": run_huggingface_worker,
    "jobs": run_jobs_worker,
    "news": run_news_worker,
}


async def run_all_workers() -> list[RawSignal]:
    results = await asyncio.gather(*[fn() for fn in _WORKERS.values()], return_exceptions=True)

    all_signals: list[RawSignal] = []
    for name, result in zip(_WORKERS, results):
        if isinstance(result, Exception):
            logger.error("worker_failed", extra={"worker": name, "error": str(result)})
        else:
            logger.info("worker_success", extra={"worker": name, "signal_count": len(result)})
            all_signals.extend(result)

    logger.info("all_workers_done", extra={"total_signals": len(all_signals)})
    return all_signals

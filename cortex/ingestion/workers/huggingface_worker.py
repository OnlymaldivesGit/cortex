from datetime import datetime, timedelta, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from core.logging import get_logger
from ingestion.schemas import RawSignal

logger = get_logger(__name__)

HF_API = "https://huggingface.co/api"
ALLOWED_PIPELINES = {"text-generation", "feature-extraction", "text-classification", "question-answering"}
CUTOFF_HOURS = 120


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=2, max=30))
async def _fetch_hf(client: httpx.AsyncClient, kind: str) -> list[dict]:
    resp = await client.get(
        f"{HF_API}/{kind}s",
        params={"sort": "createdAt", "direction": -1, "limit": 100},
    )
    resp.raise_for_status()
    return resp.json()


async def run_huggingface_worker() -> list[RawSignal]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=CUTOFF_HOURS)
    signals: list[RawSignal] = []

    async with httpx.AsyncClient(timeout=30) as client:
        for kind in ("model", "dataset"):
            try:
                items = await _fetch_hf(client, kind)
            except Exception as exc:
                logger.warning("hf_fetch_failed", extra={"kind": kind, "error": str(exc)})
                continue

            for item in items:
                item_id = item.get("modelId") or item.get("id", "")
                if "/" not in item_id:
                    continue
                created_raw = item.get("createdAt") or item.get("lastModified")
                if not created_raw:
                    continue
                detected_at = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
                if detected_at < cutoff:
                    continue
                if kind == "model" and item.get("pipeline_tag") not in ALLOWED_PIPELINES:
                    continue

                org = item_id.split("/")[0]
                signals.append(
                    RawSignal(
                        source="huggingface",
                        company_name=org,
                        company_domain=f"{org}.huggingface.co",
                        signal_type="model_upload",
                        signal_detail=f"New {kind}: {item_id}",
                        detected_at=detected_at,
                        source_url=f"https://huggingface.co/{item_id}",
                        raw_metadata={
                            "id": item_id,
                            "kind": kind,
                            "pipeline_tag": item.get("pipeline_tag"),
                            "downloads": item.get("downloads"),
                            "likes": item.get("likes"),
                        },
                    )
                )

    logger.info("hf_worker_done", extra={"signal_count": len(signals)})
    return signals

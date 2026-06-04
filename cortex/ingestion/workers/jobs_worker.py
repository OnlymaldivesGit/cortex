from datetime import datetime, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from core.logging import get_logger
from ingestion.schemas import RawSignal

logger = get_logger(__name__)

ML_KEYWORDS = ["ML", "Machine Learning", "MLOps", "Data Infrastructure", "AI Engineer", "LLM", "Vector"]
COMPETITOR_TOOLS = [
    "langchain", "llamaindex", "pinecone", "weaviate", "qdrant", "milvus", "chroma",
    "mlflow", "wandb", "comet", "neptune", "bentoml", "ray", "dvc", "feast",
    "tecton", "vertex", "sagemaker", "databricks", "snowflake",
]
SEED_COMPANIES = [
    "anthropic", "cohere", "mistral", "together", "replicate", "modal", "anyscale",
    "scale-ai", "huggingface", "weights-biases", "deepmind", "inflection", "adept",
    "imbue", "aleph-alpha", "stability", "runwayml", "jasper", "writer", "12labs",
    "baseten", "bentoml", "dstack", "prefect", "zenml", "truera", "arize",
    "whylabs", "fiddler", "superwise",
]


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=2, max=30))
async def _fetch_jobs(client: httpx.AsyncClient, company: str) -> list[dict]:
    for url in [
        f"https://{company}.greenhouse.io/embed/job_board/json",
        f"https://boards.eu.greenhouse.io/embed/job_board/json?for={company}",
    ]:
        try:
            resp = await client.get(url, timeout=15)
            if resp.status_code == 200:
                return resp.json().get("jobs", [])
        except Exception:
            continue
    return []


def _is_ml_title(title: str) -> bool:
    lower = title.lower()
    return any(kw.lower() in lower for kw in ML_KEYWORDS)


def _extract_tech_stack(text: str) -> list[str]:
    lower = text.lower()
    return [t for t in COMPETITOR_TOOLS if t in lower]


async def run_jobs_worker() -> list[RawSignal]:
    signals: list[RawSignal] = []

    async with httpx.AsyncClient(timeout=20) as client:
        for company in SEED_COMPANIES:
            try:
                jobs = await _fetch_jobs(client, company)
            except Exception as exc:
                logger.warning("jobs_fetch_failed", extra={"company": company, "error": str(exc)})
                continue

            for job in jobs:
                title = job.get("title", "")
                if not _is_ml_title(title):
                    continue

                description = job.get("content", "") or ""
                tech_stack = _extract_tech_stack(description)
                location = job.get("location", {})
                location_str = location.get("name", "") if isinstance(location, dict) else str(location)

                raw_date = job.get("updated_at") or job.get("created_at") or ""
                try:
                    detected_at = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    detected_at = datetime.now(timezone.utc)

                signals.append(
                    RawSignal(
                        source="jobs",
                        company_name=company.replace("-", " ").title(),
                        company_domain=f"{company}.com",
                        signal_type="job_post",
                        signal_detail=title,
                        detected_at=detected_at,
                        source_url=job.get("absolute_url", ""),
                        raw_metadata={
                            "job_id": job.get("id"),
                            "location": location_str,
                            "tech_stack_mentions": tech_stack,
                            "departments": [d.get("name") for d in job.get("departments", [])],
                        },
                    )
                )

    logger.info("jobs_worker_done", extra={"signal_count": len(signals)})
    return signals

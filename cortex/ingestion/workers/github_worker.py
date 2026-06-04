from datetime import datetime, timedelta, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings
from core.logging import get_logger
from ingestion.schemas import RawSignal

logger = get_logger(__name__)

GITHUB_API = "https://api.github.com"
AI_TOPICS = ["rag", "embeddings", "vector-store", "mlops", "llm-inference", "fine-tuning"]


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=2, max=30))
async def _search_topic(client: httpx.AsyncClient, topic: str) -> list[dict]:
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    resp = await client.get(
        f"{GITHUB_API}/search/repositories",
        params={"q": f"topic:{topic} created:>{cutoff}", "sort": "updated", "per_page": 50},
    )
    resp.raise_for_status()
    return resp.json().get("items", [])


async def run_github_worker() -> list[RawSignal]:
    headers = {
        "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    signals: list[RawSignal] = []
    seen: set[str] = set()

    async with httpx.AsyncClient(headers=headers, timeout=30) as client:
        for topic in AI_TOPICS:
            try:
                repos = await _search_topic(client, topic)
            except Exception as exc:
                logger.warning("github_topic_failed", extra={"topic": topic, "error": str(exc)})
                continue

            for repo in repos:
                if repo.get("owner", {}).get("type") != "Organization":
                    continue
                if repo.get("stargazers_count", 0) < 10:
                    continue
                url = repo.get("html_url", "")
                if url in seen:
                    continue
                seen.add(url)

                owner = repo["owner"]["login"]
                signals.append(
                    RawSignal(
                        source="github",
                        company_name=owner,
                        company_domain=f"{owner}.github.io",
                        signal_type="new_repo",
                        signal_detail=repo.get("description") or repo.get("name", ""),
                        detected_at=datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00")),
                        source_url=url,
                        raw_metadata={
                            "repo_name": repo.get("name"),
                            "stars": repo.get("stargazers_count"),
                            "language": repo.get("language"),
                            "topics": repo.get("topics", []),
                            "matched_topic": topic,
                        },
                    )
                )

    logger.info("github_worker_done", extra={"signal_count": len(signals)})
    return signals

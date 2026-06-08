from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings
from core.logging import get_logger
from ingestion.schemas import RawSignal

logger = get_logger(__name__)

GITHUB_API = "https://api.github.com"
SEARCH_QUERIES = [
    "vector database embedding",
    "RAG pipeline production",
    "LLM inference serving",
    "MLOps platform",
    "fine-tuning pipeline",
    "embedding model evaluation",
]


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=2, max=30))
async def _search_query(client: httpx.AsyncClient, query: str) -> list[dict]:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    resp = await client.get(
        f"{GITHUB_API}/search/repositories",
        params={
            "q": f"{query} in:name,description created:>{cutoff} fork:false stars:>5",
            "sort": "stars",
            "order": "desc",
            "per_page": 10,
        },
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
        for query in SEARCH_QUERIES:
            try:
                repos = await _search_query(client, query)
            except Exception as exc:
                logger.warning("github_query_failed", extra={"query": query, "error": str(exc)})
                continue

            for item in repos:
                stars = item.get("stargazers_count", 0)
                owner_type = item.get("owner", {}).get("type")

                url = item.get("html_url", "")
                if url in seen:
                    continue
                seen.add(url)

                owner_login = item["owner"]["login"]
                company_domain = f"github.com/{owner_login}"
                signal_detail = (
                    f"{item['full_name']} — {stars} stars — "
                    f"{item.get('description') or 'No description'}"
                )

                signals.append(
                    RawSignal(
                        source="github",
                        company_name=owner_login,
                        company_domain=company_domain,
                        signal_type="new_repo",
                        signal_detail=signal_detail,
                        detected_at=datetime.now(timezone.utc),
                        source_url=url,
                        raw_metadata={
                            "repo_name": item.get("name"),
                            "full_name": item.get("full_name"),
                            "stars": stars,
                            "language": item.get("language"),
                            "topics": item.get("topics", []),
                            "owner_type": owner_type,
                            "matched_query": query,
                        },
                    )
                )

    logger.info("github_worker_done", extra={"signal_count": len(signals)})
    return signals

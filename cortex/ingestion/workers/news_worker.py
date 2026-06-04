from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser
import httpx
from newsapi import NewsApiClient
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings
from core.logging import get_logger
from ingestion.schemas import RawSignal

logger = get_logger(__name__)

RSS_FEEDS = [
    "https://techcrunch.com/tag/artificial-intelligence/feed/",
    "https://feeds.feedburner.com/venturebeat/SZYF",
    "https://www.infoq.com/ai-ml-data-eng/rss",
]
FUNDING_KEYWORDS = ["funding", "raises", "series", "launch", "raise", "seed", "round"]
BING_ENDPOINT = "https://api.bing.microsoft.com/v7.0/news/search"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_recent(dt: datetime, hours: int = 48) -> bool:
    return dt >= _now() - timedelta(hours=hours)


def _has_funding_keyword(text: str) -> bool:
    lower = text.lower()
    return any(kw in lower for kw in FUNDING_KEYWORDS)


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, min=2, max=30))
async def _bing_search(client: httpx.AsyncClient) -> list[dict]:
    resp = await client.get(
        BING_ENDPOINT,
        headers={"Ocp-Apim-Subscription-Key": settings.BING_SEARCH_API_KEY},
        params={"q": "AI ML startup funding 2025", "count": 50, "mkt": "en-US", "freshness": "Day"},
    )
    resp.raise_for_status()
    return resp.json().get("value", [])


async def run_news_worker() -> list[RawSignal]:
    signals: list[RawSignal] = []
    seen: set[str] = set()

    def _push(source: str, title: str, url: str, description: str, detected_at: datetime, extra: dict) -> None:
        if not url or url in seen:
            return
        seen.add(url)
        signals.append(
            RawSignal(
                source=source,
                company_name="",
                company_domain="",
                signal_type="funding",
                signal_detail=title,
                detected_at=detected_at,
                source_url=url,
                raw_metadata={"description": description, **extra},
            )
        )

    # Layer 1: NewsAPI
    try:
        from_date = (_now() - timedelta(days=2)).strftime("%Y-%m-%d")
        napi = NewsApiClient(api_key=settings.NEWS_API_KEY)
        result = napi.get_everything(
            q='AI startup funding OR "machine learning" OR MLOps',
            language="en",
            from_param=from_date,
            sort_by="publishedAt",
            page_size=100,
        )
        for article in result.get("articles", []):
            raw_dt = article.get("publishedAt", "")
            try:
                dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
            except ValueError:
                dt = _now()
            _push(
                "news_api",
                article.get("title", ""),
                article.get("url", ""),
                article.get("description", "") or "",
                dt,
                {"source_name": article.get("source", {}).get("name", "")},
            )
    except Exception as exc:
        logger.warning("newsapi_failed", extra={"error": str(exc)})

    # Layer 2: RSS feeds
    for feed_url in RSS_FEEDS:
        try:
            parsed = feedparser.parse(feed_url)
            for entry in parsed.entries:
                url = entry.get("link", "")
                title = entry.get("title", "")
                summary = entry.get("summary", "")
                pub = entry.get("published") or entry.get("updated")
                try:
                    dt = parsedate_to_datetime(pub) if pub else _now()
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                except Exception:
                    dt = _now()
                if not _is_recent(dt):
                    continue
                if not _has_funding_keyword(title + " " + summary):
                    continue
                _push("rss", title, url, summary, dt, {"feed_url": feed_url})
        except Exception as exc:
            logger.warning("rss_failed", extra={"feed_url": feed_url, "error": str(exc)})

    # Layer 3: Bing News
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            articles = await _bing_search(client)
            for article in articles:
                raw_dt = article.get("datePublished", "")
                try:
                    dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    dt = _now()
                providers = article.get("provider", [])
                provider = providers[0].get("name", "") if providers else ""
                _push(
                    "bing",
                    article.get("name", ""),
                    article.get("url", ""),
                    article.get("description", ""),
                    dt,
                    {"provider": provider},
                )
        except Exception as exc:
            logger.warning("bing_failed", extra={"error": str(exc)})

    logger.info("news_worker_done", extra={"signal_count": len(signals)})
    return signals

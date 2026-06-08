import hashlib

import httpx

from core.config import settings
from core.logging import get_logger
from ingestion.schemas import RawSignal

logger = get_logger(__name__)

_TTL_SECONDS = 7 * 24 * 3600  # 7 days


def _signal_hash(signal: RawSignal) -> str:
    date_str = signal.detected_at.strftime("%Y-%m-%d")
    key = f"{signal.source}:{signal.company_domain}:{signal.signal_type}:{date_str}"
    return hashlib.sha256(key.encode()).hexdigest()


async def _redis_set_nx(hash_key: str) -> bool:
    """Returns True if the key was newly set (not a duplicate)."""
    url = f"{settings.UPSTASH_REDIS_URL}/set/{hash_key}/1"
    params = {"nx": "", "ex": str(_TTL_SECONDS)}
    headers = {"Authorization": f"Bearer {settings.UPSTASH_REDIS_TOKEN}"}
    async with httpx.AsyncClient(timeout=10, headers=headers) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json().get("result") == "OK"


async def deduplicate(signals: list[RawSignal]) -> list[RawSignal]:
    if not signals:
        return []

    # Pre-deduplicate within batch before hitting Redis
    seen_hashes: dict[str, RawSignal] = {}
    for signal in signals:
        h = _signal_hash(signal)
        if h not in seen_hashes:
            seen_hashes[h] = signal

    fresh: list[RawSignal] = []
    for h, signal in seen_hashes.items():
        try:
            is_new = await _redis_set_nx(h)
        except Exception as exc:
            logger.warning("dedup_redis_error", extra={"error": str(exc)})
            is_new = True  # fail open — better to process a duplicate than drop a real signal
        if is_new:
            fresh.append(signal)

    logger.info("dedup_done", extra={"input": len(signals), "output": len(fresh)})
    return fresh

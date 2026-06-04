from datetime import datetime, timezone

from ingestion.schemas import RawSignal
from normalisation.schemas import FreshnessScore

_FRESHNESS_CONFIG: dict[str, dict] = {
    "funding": {"max_age_hours": 48, "decay": "linear"},
    "new_repo": {"max_age_hours": 168, "decay": "slow"},
    "github": {"max_age_hours": 168, "decay": "slow"},
    "huggingface": {"max_age_hours": 120, "decay": "slow"},
    "model_upload": {"max_age_hours": 120, "decay": "slow"},
    "jobs": {"max_age_hours": 72, "decay": "steep"},
    "job_post": {"max_age_hours": 72, "decay": "steep"},
    "news": {"max_age_hours": 24, "decay": "linear"},
    "news_api": {"max_age_hours": 24, "decay": "linear"},
    "rss": {"max_age_hours": 48, "decay": "linear"},
    "bing": {"max_age_hours": 24, "decay": "linear"},
}
_DEFAULT = {"max_age_hours": 48, "decay": "linear"}


def _decay(ratio: float, mode: str) -> float:
    ratio = min(ratio, 1.0)
    if mode == "slow":
        return max(0.0, 1.0 - ratio ** 0.5)
    if mode == "steep":
        return max(0.0, 1.0 - ratio ** 2)
    return max(0.0, 1.0 - ratio)  # linear


def compute_freshness(signal: RawSignal) -> FreshnessScore:
    cfg = (
        _FRESHNESS_CONFIG.get(signal.source)
        or _FRESHNESS_CONFIG.get(signal.signal_type)
        or _DEFAULT
    )
    now = datetime.now(timezone.utc)
    detected = signal.detected_at
    if detected.tzinfo is None:
        detected = detected.replace(tzinfo=timezone.utc)

    age_hours = (now - detected).total_seconds() / 3600
    score = _decay(age_hours / cfg["max_age_hours"], cfg["decay"])

    return FreshnessScore(
        source=signal.source,
        age_hours=round(age_hours, 2),
        freshness_score=round(score, 4),
    )

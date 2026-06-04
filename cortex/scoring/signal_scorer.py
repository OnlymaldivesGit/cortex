from normalisation.schemas import CompanyTrigger
from scoring.schemas import SignalStrengthScore

_BASE_SCORES: dict[str, float] = {
    "funding": 3.0,
    "new_repo": 2.5,
    "model_upload": 2.5,
    "job_post": 1.5,
    "news": 1.0,
}


def compute_signal_strength(trigger: CompanyTrigger) -> SignalStrengthScore:
    breakdown: dict[str, float] = {}

    base = sum(_BASE_SCORES.get(s.signal_type, 0.5) for s in trigger.signals)
    breakdown["base"] = round(base, 3)

    multi_bonus = 0.0
    if trigger.signal_count >= 3:
        multi_bonus = 3.0
    elif trigger.signal_count >= 2:
        multi_bonus = 1.5
    breakdown["multi_signal_bonus"] = multi_bonus
    breakdown["freshness_multiplier"] = round(trigger.composite_freshness, 4)

    raw = (base + multi_bonus) * trigger.composite_freshness
    score = min(round(raw, 2), 10.0)
    breakdown["raw"] = round(raw, 3)
    breakdown["final"] = score

    return SignalStrengthScore(score=score, breakdown=breakdown)

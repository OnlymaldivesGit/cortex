from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ingestion.schemas import RawSignal


class EntityMatch(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    canonical_name: str
    canonical_domain: str
    confidence: float
    match_method: Literal["exact", "fuzzy", "llm", "new"]


class FreshnessScore(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    age_hours: float
    freshness_score: float = Field(ge=0.0, le=1.0)


class CompanyTrigger(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    trigger_id: str
    canonical_domain: str
    canonical_name: str
    signals: list[RawSignal]
    composite_freshness: float
    signal_count: int
    detected_at: datetime
    status: Literal["pending", "scored", "generating", "drafted", "flagged", "discarded"]

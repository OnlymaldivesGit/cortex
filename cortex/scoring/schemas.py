from pydantic import BaseModel, ConfigDict, Field

from normalisation.schemas import CompanyTrigger


class ICPConfig(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: str
    target_company_sizes: list[str]
    target_roles: list[str]
    target_tech_stack: list[str]
    excluded_domains: list[str]
    target_geos: list[str]


class SignalStrengthScore(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    score: float = Field(ge=0.0, le=10.0)
    breakdown: dict[str, float]


class ICPFitScore(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    score: float = Field(ge=0.0, le=10.0)
    matched_fields: list[str]


class ScoredTrigger(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    trigger: CompanyTrigger
    signal_strength: float
    icp_fit: float
    final_score: float
    should_generate: bool

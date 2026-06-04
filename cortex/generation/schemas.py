from pydantic import BaseModel, ConfigDict, Field, field_validator


class Hook(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hook: str
    why_it_matters: str
    outreach_angle: str


class CriticOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hooks: list[Hook] = Field(max_length=2)
    best_hook_index: int
    confidence: float = Field(ge=0.0, le=1.0)
    rejection_reason: str | None = None


class DraftEmail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subject: str
    body: str
    word_count: int
    trigger_id: str
    prospect_name: str
    prospect_role: str
    company_name: str
    hook_used: str

    @field_validator("word_count")
    @classmethod
    def enforce_word_limit(cls, v: int) -> int:
        if v > 80:
            raise ValueError(f"Email body must be 80 words or fewer, got {v}")
        return v


class EvalResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quality_score: float = Field(ge=0.0, le=10.0)
    grounding_score: float = Field(ge=0.0, le=10.0)
    combined_score: float = Field(ge=0.0, le=10.0)
    passed: bool
    failure_reasons: list[str]

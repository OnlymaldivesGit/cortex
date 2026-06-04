import uuid

import groq
import instructor
from langsmith import traceable
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.logging import get_logger
from db.models import DraftEmail as DraftEmailModel
from db.models import DraftStatus, TriggerEvent, TriggerStatus
from generation.schemas import DraftEmail, EvalResult
from normalisation.schemas import CompanyTrigger

logger = get_logger(__name__)

_BANNED_PHRASES = [
    "i hope", "i came across", "synergy", "revolutionize",
    "game-changing", "game changing", "let me know if interested",
]
_PASS_THRESHOLD = 7.0


class _GroundingResult(BaseModel):
    verified_claims: list[str]
    unverified_claims: list[str]


def _quality_check(draft: DraftEmail) -> tuple[float, list[str]]:
    failures: list[str] = []
    score = 0.0

    if draft.word_count <= 80:
        score += 1.0
    else:
        failures.append(f"Body too long: {draft.word_count} words (max 80)")

    body_lower = draft.body.lower()
    found_banned = [p for p in _BANNED_PHRASES if p in body_lower]
    if not found_banned:
        score += 1.0
    else:
        failures.append(f"Banned phrases: {found_banned}")

    # Hook referenced in first sentence (check first 150 chars)
    if draft.hook_used[:40].lower() in draft.body[:150].lower():
        score += 1.0
    else:
        failures.append("Hook fact not referenced in opening sentence")

    if draft.body.rstrip().endswith("?"):
        score += 1.0
    else:
        failures.append("Email does not end with a question")

    if len(draft.subject.split()) <= 8:
        score += 1.0
    else:
        failures.append(f"Subject too long: {len(draft.subject.split())} words (max 8)")

    return score, failures


@traceable(name="eval_judge")
async def run_eval_judge(
    draft: DraftEmail,
    trigger: CompanyTrigger,
    draft_db_id: uuid.UUID,
    db: AsyncSession,
) -> EvalResult:
    quality_score, quality_failures = _quality_check(draft)

    groq_client = instructor.from_groq(groq.AsyncGroq(api_key=settings.GROQ_API_KEY))
    signal_facts = "\n".join(f"- {s.signal_detail}" for s in trigger.signals)

    grounding: _GroundingResult = await groq_client.chat.completions.create(
        model="llama-3.1-8b-instant",
        response_model=_GroundingResult,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Email body:\n{draft.body}\n\n"
                    f"Source facts from signals:\n{signal_facts}\n\n"
                    f"Categorize each factual claim in the email body as verified "
                    f"(found in source facts) or unverified (not in source facts). "
                    f"Return verified_claims and unverified_claims lists."
                ),
            }
        ],
    )

    grounding_score = min(len(grounding.verified_claims) * 1.0, 3.0)
    grounding_score -= len(grounding.unverified_claims) * 3.0
    grounding_score = max(0.0, round(grounding_score, 2))
    grounding_failures = [f"Unverified claim: {c}" for c in grounding.unverified_claims]

    combined = min(round(quality_score + grounding_score, 2), 10.0)
    passed = combined >= _PASS_THRESHOLD
    all_failures = quality_failures + grounding_failures

    draft_row = await db.scalar(select(DraftEmailModel).where(DraftEmailModel.id == draft_db_id))
    trigger_row = await db.scalar(
        select(TriggerEvent).where(TriggerEvent.id == uuid.UUID(trigger.trigger_id))
    )

    if draft_row:
        draft_row.status = DraftStatus.ready if passed else DraftStatus.flagged
    if trigger_row:
        trigger_row.status = TriggerStatus.drafted if passed else TriggerStatus.flagged

    await db.commit()

    logger.info(
        "eval_done",
        extra={
            "trigger_id": trigger.trigger_id,
            "quality": quality_score,
            "grounding": grounding_score,
            "combined": combined,
            "passed": passed,
        },
    )

    return EvalResult(
        quality_score=quality_score,
        grounding_score=grounding_score,
        combined_score=combined,
        passed=passed,
        failure_reasons=all_failures,
    )

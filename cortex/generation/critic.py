import asyncio
import uuid

import google.generativeai as genai
import instructor
from langsmith import traceable
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.logging import get_logger
from db.models import TriggerEvent, TriggerStatus
from generation.schemas import CriticOutput

logger = get_logger(__name__)


def _make_gemini_client() -> instructor.Instructor:
    genai.configure(api_key=settings.GEMINI_API_KEY)
    return instructor.from_gemini(
        client=genai.GenerativeModel(model_name="gemini-1.5-flash"),
        mode=instructor.Mode.GEMINI_JSON,
    )


@traceable(name="critic_agent")
async def run_critic(
    context_block: str,
    prospect_role: str,
    trigger_id: str,
    db: AsyncSession,
) -> CriticOutput | None:
    client = _make_gemini_client()

    prompt = (
        f"You are an expert B2B sales researcher analyzing company signals.\n\n"
        f"CONTEXT:\n{context_block}\n\n"
        f"PROSPECT ROLE: {prospect_role}\n\n"
        f"Extract exactly 2 hooks from the context above. "
        f"Each hook MUST be a specific, verifiable fact present in the context — not an inference.\n"
        f"For each hook provide:\n"
        f"- hook: the specific fact (verbatim or minimally paraphrased from signals)\n"
        f"- why_it_matters: why this fact signals a pain or initiative\n"
        f"- outreach_angle: how an AI/ML infrastructure vendor could address this\n\n"
        f"If you cannot find 2 grounded hooks with confidence >= 0.7, "
        f"return an empty hooks list and populate rejection_reason."
    )

    result: CriticOutput = await asyncio.to_thread(
        client.chat.completions.create,
        response_model=CriticOutput,
        messages=[{"role": "user", "content": prompt}],
    )

    if result.confidence < 0.7:
        logger.info("critic_rejected", extra={"trigger_id": trigger_id, "reason": result.rejection_reason})
        row = await db.scalar(select(TriggerEvent).where(TriggerEvent.id == uuid.UUID(trigger_id)))
        if row:
            row.status = TriggerStatus.flagged
            await db.commit()
        return None

    logger.info("critic_done", extra={"trigger_id": trigger_id, "confidence": result.confidence})
    return result

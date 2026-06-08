import asyncio
import uuid

from groq import Groq
from langsmith import traceable
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.logging import get_logger
from db.models import TriggerEvent, TriggerStatus
from generation.schemas import CriticOutput

logger = get_logger(__name__)


@traceable(name="critic_agent")
async def run_critic(
    context_block: str,
    prospect_role: str,
    trigger_id: str,
    db: AsyncSession,
) -> CriticOutput | None:
    client = Groq(api_key=settings.GROQ_API_KEY)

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
        f"return an empty hooks list and populate rejection_reason.\n\n"
        f"You must return a JSON object with exactly this structure:\n"
        f"{{\n"
        f"  \"hooks\": [\n"
        f"    {{\n"
        f"      \"hook\": \"specific verifiable fact from the context\",\n"
        f"      \"why_it_matters\": \"what pain or moment this signals\",\n"
        f"      \"outreach_angle\": \"how to connect this to an AI/ML vendor's product\"\n"
        f"    }}\n"
        f"  ],\n"
        f"  \"best_hook_index\": 0,\n"
        f"  \"confidence\": 0.85,\n"
        f"  \"rejection_reason\": null\n"
        f"}}\n\n"
        f"Rules:\n"
        f"- hooks must contain exactly 2 items\n"
        f"- best_hook_index must be 0 or 1\n"
        f"- confidence must be a float between 0.0 and 1.0\n"
        f"- rejection_reason must be null if confidence >= 0.7, or a string if < 0.7\n"
        f"- Respond with a valid JSON object only."
    )

    response = await asyncio.to_thread(
        client.chat.completions.create,
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content
    result = CriticOutput.model_validate_json(content)

    if result.confidence < 0.7:
        logger.info("critic_rejected", extra={"trigger_id": trigger_id, "reason": result.rejection_reason})
        row = await db.scalar(select(TriggerEvent).where(TriggerEvent.id == uuid.UUID(trigger_id)))
        if row:
            row.status = TriggerStatus.flagged
            await db.commit()
        return None

    logger.info("critic_done", extra={"trigger_id": trigger_id, "confidence": result.confidence})
    return result

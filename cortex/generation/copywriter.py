import asyncio

import google.generativeai as genai
import instructor
from langsmith import traceable

from core.config import settings
from core.logging import get_logger
from generation.schemas import DraftEmail, Hook

logger = get_logger(__name__)

_BANNED_PHRASES = [
    "i hope",
    "i came across",
    "synergy",
    "revolutionize",
    "game-changing",
    "game changing",
    "let me know if interested",
]


def _make_gemini_client() -> instructor.Instructor:
    genai.configure(api_key=settings.GEMINI_API_KEY)
    return instructor.from_gemini(
        client=genai.GenerativeModel(model_name="gemini-1.5-flash"),
        mode=instructor.Mode.GEMINI_JSON,
    )


@traceable(name="copywriter_agent")
async def run_copywriter(
    hook: Hook,
    prospect_name: str,
    prospect_role: str,
    company_name: str,
    trigger_id: str,
) -> DraftEmail:
    client = _make_gemini_client()

    banned = ", ".join(f'"{p}"' for p in _BANNED_PHRASES)
    prompt = (
        f"Write a cold outreach email with these hard constraints:\n"
        f"1. Body must be under 80 words\n"
        f"2. First sentence must reference this exact fact: {hook.hook!r}\n"
        f"3. Never use these phrases: {banned}\n"
        f"4. End with exactly one specific question (not 'let me know if interested')\n"
        f"5. Subject line under 8 words, no clickbait\n"
        f"6. Write peer-to-peer, technical, no corporate speak\n\n"
        f"HOOK CONTEXT:\n"
        f"Why it matters: {hook.why_it_matters}\n"
        f"Outreach angle: {hook.outreach_angle}\n\n"
        f"PROSPECT: {prospect_name}, {prospect_role} at {company_name}\n\n"
        f"Return a DraftEmail. Set trigger_id to {trigger_id!r}, "
        f"word_count to the actual word count of the body only, "
        f"hook_used to the hook fact verbatim."
    )

    result: DraftEmail = await asyncio.to_thread(
        client.chat.completions.create,
        response_model=DraftEmail,
        messages=[{"role": "user", "content": prompt}],
    )

    logger.info("copywriter_done", extra={"trigger_id": trigger_id, "word_count": result.word_count})
    return result

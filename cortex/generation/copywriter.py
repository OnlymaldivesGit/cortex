import asyncio
import json

from groq import Groq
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


@traceable(name="copywriter_agent")
async def run_copywriter(
    hook: Hook,
    prospect_name: str,
    prospect_role: str,
    company_name: str,
    trigger_id: str,
) -> DraftEmail:
    client = Groq(api_key=settings.GROQ_API_KEY)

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
        f"You must return a JSON object with exactly this structure "
        f"(no wrapper keys, fields at root level):\n"
        f"{{\n"
        f"  \"subject\": \"email subject line under 8 words\",\n"
        f"  \"body\": \"email body under 80 words\",\n"
        f"  \"word_count\": 45,\n"
        f"  \"trigger_id\": \"<trigger_id value passed to you>\",\n"
        f"  \"prospect_name\": \"name of the prospect\",\n"
        f"  \"prospect_role\": \"role of the prospect\",\n"
        f"  \"company_name\": \"name of the company\",\n"
        f"  \"hook_used\": \"the specific fact you referenced in the email\"\n"
        f"}}\n\n"
        f"Set trigger_id to {trigger_id!r}, "
        f"word_count to the actual word count of the body only, "
        f"hook_used to the hook fact verbatim.\n\n"
        f"Respond with a valid JSON object only. No wrapper keys."
    )

    response = await asyncio.to_thread(
        client.chat.completions.create,
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content
    parsed = json.loads(content)
    if "DraftEmail" in parsed:
        parsed = parsed["DraftEmail"]
    content = json.dumps(parsed)
    result = DraftEmail.model_validate_json(content)

    logger.info("copywriter_done", extra={"trigger_id": trigger_id, "word_count": result.word_count})
    return result

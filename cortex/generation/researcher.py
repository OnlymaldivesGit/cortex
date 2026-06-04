import groq
from langsmith import traceable

from core.config import settings
from core.logging import get_logger
from normalisation.schemas import CompanyTrigger

logger = get_logger(__name__)


@traceable(name="researcher_agent")
async def run_researcher(trigger: CompanyTrigger) -> str:
    client = groq.AsyncGroq(api_key=settings.GROQ_API_KEY)

    signals_block = "\n".join(
        f"  - [{s.signal_type.upper()}] {s.detected_at.strftime('%Y-%m-%d')} "
        f"| {s.signal_detail} | {s.source_url}"
        for s in trigger.signals
    )

    prompt = (
        f"Structure the following company trigger data into a clean context block.\n\n"
        f"COMPANY: {trigger.canonical_name} ({trigger.canonical_domain})\n"
        f"RECENT SIGNALS:\n{signals_block}\n\n"
        f"Write a 2-sentence SIGNAL SUMMARY of what this company is actively doing, "
        f"based solely on the signals above. Do not infer or add any information beyond what is listed."
    )

    response = await client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    summary = response.choices[0].message.content

    context_block = (
        f"COMPANY: {trigger.canonical_name} ({trigger.canonical_domain})\n"
        f"RECENT SIGNALS:\n{signals_block}\n"
        f"SIGNAL SUMMARY:\n{summary}"
    )

    logger.info("researcher_done", extra={"trigger_id": trigger.trigger_id})
    return context_block

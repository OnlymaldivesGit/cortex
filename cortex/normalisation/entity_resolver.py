import re
from urllib.parse import urlparse

import groq
import instructor
from pydantic import BaseModel
from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.logging import get_logger
from db.models import Company
from ingestion.schemas import RawSignal
from normalisation.schemas import EntityMatch

logger = get_logger(__name__)

_CORP_SUFFIXES = re.compile(
    r"\b(inc\.?|ltd\.?|llc\.?|corp\.?|co\.?|ai|technologies|labs|systems|group|"
    r"solutions|services|platform|platforms|software|cloud|data|analytics)\b",
    re.IGNORECASE,
)


def _clean_name(name: str) -> str:
    cleaned = _CORP_SUFFIXES.sub("", name)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _extract_domain(source_url: str) -> str:
    try:
        return urlparse(source_url).netloc.lstrip("www.")
    except Exception:
        return ""


class _LLMMatchResult(BaseModel):
    match: bool
    confidence: float
    reasoning: str


async def _llm_resolve(name_a: str, name_b: str) -> tuple[bool, float]:
    client = instructor.from_groq(groq.AsyncGroq(api_key=settings.GROQ_API_KEY))
    result = await client.chat.completions.create(
        model="llama-3.1-8b-instant",
        response_model=_LLMMatchResult,
        messages=[
            {
                "role": "user",
                "content": (
                    f'Do these two strings refer to the same company?\n'
                    f'A: "{name_a}"\nB: "{name_b}"\n'
                    f"Return JSON with match (bool), confidence (0-1), reasoning (str)."
                ),
            }
        ],
    )
    return result.match, result.confidence


async def resolve_entity(signal: RawSignal, db: AsyncSession) -> EntityMatch:
    # Tier 1: exact domain match
    domain = _extract_domain(signal.source_url) or signal.company_domain
    if domain:
        row = await db.scalar(select(Company).where(Company.canonical_domain == domain))
        if row:
            return EntityMatch(
                canonical_name=row.canonical_name,
                canonical_domain=row.canonical_domain,
                confidence=1.0,
                match_method="exact",
            )

    # Tier 2: fuzzy name match
    companies = list((await db.scalars(select(Company))).all())
    clean_input = _clean_name(signal.company_name)
    best_score, best_company = 0.0, None
    for company in companies:
        score = fuzz.token_sort_ratio(clean_input, _clean_name(company.canonical_name))
        if score > best_score:
            best_score, best_company = score, company

    if best_score >= 85 and best_company:
        return EntityMatch(
            canonical_name=best_company.canonical_name,
            canonical_domain=best_company.canonical_domain,
            confidence=0.85,
            match_method="fuzzy",
        )
    if 70 <= best_score < 85 and best_company:
        logger.info("fuzzy_low_confidence", extra={"score": best_score, "company": best_company.canonical_name})
        return EntityMatch(
            canonical_name=best_company.canonical_name,
            canonical_domain=best_company.canonical_domain,
            confidence=0.7,
            match_method="fuzzy",
        )

    # Tier 3: LLM for ambiguous zone only (60-70)
    if 60 <= best_score < 70 and best_company:
        try:
            is_match, confidence = await _llm_resolve(signal.company_name, best_company.canonical_name)
            if is_match:
                return EntityMatch(
                    canonical_name=best_company.canonical_name,
                    canonical_domain=best_company.canonical_domain,
                    confidence=confidence,
                    match_method="llm",
                )
        except Exception as exc:
            logger.warning("llm_resolve_failed", extra={"error": str(exc)})

    # New company
    return EntityMatch(
        canonical_name=signal.company_name,
        canonical_domain=domain or signal.company_domain,
        confidence=1.0,
        match_method="new",
    )

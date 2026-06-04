from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import ICPConfig as ICPConfigModel
from normalisation.schemas import CompanyTrigger
from scoring.schemas import ICPConfig, ICPFitScore

logger = get_logger(__name__)

_COUNTRY_TLD: dict[str, str] = {
    "uk": "GB", "de": "DE", "fr": "FR", "in": "IN", "ca": "CA",
    "au": "AU", "sg": "SG", "nl": "NL", "se": "SE", "io": "INTL",
}


async def load_icp(customer_id: str, db: AsyncSession) -> ICPConfig | None:
    row = await db.scalar(select(ICPConfigModel).where(ICPConfigModel.customer_id == customer_id))
    if not row:
        return None
    data = row.config_data
    return ICPConfig(
        customer_id=customer_id,
        target_company_sizes=data.get("target_company_sizes", []),
        target_roles=data.get("target_roles", []),
        target_tech_stack=data.get("target_tech_stack", []),
        excluded_domains=data.get("excluded_domains", []),
        target_geos=data.get("target_geos", []),
    )


def _infer_size(trigger: CompanyTrigger) -> str:
    detail = " ".join(s.signal_detail for s in trigger.signals).lower()
    job_count = sum(1 for s in trigger.signals if s.signal_type == "job_post")
    if job_count >= 10 or "series c" in detail or "series d" in detail:
        return "large"
    if job_count >= 3 or "series b" in detail:
        return "mid"
    return "small"


def _infer_geo(trigger: CompanyTrigger) -> str:
    tld = trigger.canonical_domain.rsplit(".", 1)[-1].lower()
    return _COUNTRY_TLD.get(tld, "US")


def compute_icp_fit(trigger: CompanyTrigger, icp: ICPConfig) -> ICPFitScore:
    if trigger.canonical_domain in icp.excluded_domains:
        return ICPFitScore(score=0.0, matched_fields=[])

    matched: list[str] = []
    all_text = (
        " ".join(s.signal_detail for s in trigger.signals)
        + " "
        + " ".join(str(s.raw_metadata) for s in trigger.signals)
    ).lower()

    if _infer_size(trigger) in icp.target_company_sizes:
        matched.append("company_size")

    if any(tech.lower() in all_text for tech in icp.target_tech_stack):
        matched.append("tech_stack")

    job_titles = " ".join(
        s.signal_detail for s in trigger.signals if s.signal_type == "job_post"
    ).lower()
    if any(role.lower() in job_titles for role in icp.target_roles):
        matched.append("role_match")

    if _infer_geo(trigger) in icp.target_geos:
        matched.append("geo")

    return ICPFitScore(score=min(len(matched) * 2.5, 10.0), matched_fields=matched)

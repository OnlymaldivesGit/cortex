import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import Company, Signal, TriggerEvent, TriggerStatus
from ingestion.schemas import RawSignal
from normalisation.dedup import deduplicate
from normalisation.entity_resolver import resolve_entity
from normalisation.freshness import compute_freshness
from normalisation.schemas import CompanyTrigger

logger = get_logger(__name__)

_GROUP_WINDOW_HOURS = 72


async def normalise_signals(signals: list[RawSignal], db: AsyncSession) -> list[CompanyTrigger]:
    fresh = await deduplicate(signals)
    logger.info("normalise_after_dedup", extra={"count": len(fresh)})

    # Entity resolution
    from normalisation.schemas import EntityMatch
    resolved: list[tuple[RawSignal, EntityMatch]] = []
    for signal in fresh:
        match = await resolve_entity(signal, db)
        resolved.append((signal, match))

    # Group by canonical_domain
    groups: dict[str, list[RawSignal]] = defaultdict(list)
    domain_to_match: dict[str, EntityMatch] = {}
    for signal, match in resolved:
        domain_to_match[match.canonical_domain] = match
        groups[match.canonical_domain].append(signal)

    now = datetime.now(timezone.utc)
    window_cutoff = now - timedelta(hours=_GROUP_WINDOW_HOURS)
    triggers: list[CompanyTrigger] = []

    for domain, domain_signals in groups.items():
        windowed = [s for s in domain_signals if s.detected_at >= window_cutoff]
        if not windowed:
            continue

        match = domain_to_match[domain]
        freshness_scores = [compute_freshness(s) for s in windowed]
        composite = sum(f.freshness_score for f in freshness_scores) / len(freshness_scores)

        # Upsert Company
        company = await db.scalar(select(Company).where(Company.canonical_domain == domain))
        if company is None:
            company = Company(
                canonical_name=match.canonical_name,
                canonical_domain=domain,
                first_seen_at=now,
                last_triggered_at=now,
                total_triggers=1,
            )
            db.add(company)
            await db.flush()
        else:
            company.last_triggered_at = now
            company.total_triggers = (company.total_triggers or 0) + 1

        trigger_id = uuid.uuid4()
        trigger_event = TriggerEvent(
            id=trigger_id,
            company_id=company.id,
            status=TriggerStatus.pending,
            composite_freshness=composite,
            signal_count=len(windowed),
            created_at=now,
            updated_at=now,
        )
        db.add(trigger_event)
        await db.flush()

        for s in windowed:
            db.add(
                Signal(
                    trigger_id=trigger_event.id,
                    source=s.source,
                    signal_type=s.signal_type,
                    signal_detail=s.signal_detail,
                    source_url=s.source_url,
                    detected_at=s.detected_at,
                    raw_metadata=s.raw_metadata,
                )
            )

        triggers.append(
            CompanyTrigger(
                trigger_id=str(trigger_id),
                canonical_domain=domain,
                canonical_name=match.canonical_name,
                signals=windowed,
                composite_freshness=round(composite, 4),
                signal_count=len(windowed),
                detected_at=now,
                status="pending",
            )
        )

    await db.commit()
    logger.info("normalise_done", extra={"trigger_count": len(triggers)})
    return triggers

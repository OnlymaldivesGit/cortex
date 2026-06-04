import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import TriggerEvent, TriggerStatus
from normalisation.schemas import CompanyTrigger
from scoring.icp_scorer import compute_icp_fit, load_icp
from scoring.schemas import ICPFitScore, ScoredTrigger
from scoring.signal_scorer import compute_signal_strength

logger = get_logger(__name__)

_GENERATE_THRESHOLD = 6.0
_SIGNAL_WEIGHT = 0.6
_ICP_WEIGHT = 0.4


async def score_trigger(trigger: CompanyTrigger, customer_id: str, db: AsyncSession) -> ScoredTrigger:
    ss = compute_signal_strength(trigger)

    icp = await load_icp(customer_id, db)
    if icp:
        icp_fit = compute_icp_fit(trigger, icp)
    else:
        logger.warning("icp_not_found", extra={"customer_id": customer_id})
        icp_fit = ICPFitScore(score=0.0, matched_fields=[])

    final = round(ss.score * _SIGNAL_WEIGHT + icp_fit.score * _ICP_WEIGHT, 2)
    should_generate = final >= _GENERATE_THRESHOLD
    new_status = TriggerStatus.scored if should_generate else TriggerStatus.discarded

    row = await db.scalar(select(TriggerEvent).where(TriggerEvent.id == uuid.UUID(trigger.trigger_id)))
    if row:
        row.final_score = final
        row.status = new_status
        await db.commit()

    logger.info(
        "trigger_scored",
        extra={
            "trigger_id": trigger.trigger_id,
            "signal_strength": ss.score,
            "icp_fit": icp_fit.score,
            "final_score": final,
            "should_generate": should_generate,
            "breakdown": ss.breakdown,
            "matched_fields": icp_fit.matched_fields,
        },
    )

    return ScoredTrigger(
        trigger=trigger,
        signal_strength=ss.score,
        icp_fit=icp_fit.score,
        final_score=final,
        should_generate=should_generate,
    )

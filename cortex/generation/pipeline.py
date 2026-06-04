import uuid

from langsmith import traceable
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.logging import get_logger
from db.models import Company, DraftEmail as DraftEmailModel, Signal, TriggerEvent, TriggerStatus
from db.session import AsyncSessionLocal
from generation.critic import run_critic
from generation.copywriter import run_copywriter
from generation.eval_judge import run_eval_judge
from generation.researcher import run_researcher
from generation.schemas import DraftEmail
from ingestion.schemas import RawSignal
from normalisation.schemas import CompanyTrigger

logger = get_logger(__name__)

_DEFAULT_PROSPECT = {"name": "the team", "role": "Head of ML Infrastructure"}


@traceable(name="generation_pipeline")
async def run_generation_pipeline(trigger_id: str, customer_id: str) -> DraftEmail | None:
    async with AsyncSessionLocal() as db:
        trigger_row = await db.scalar(
            select(TriggerEvent).where(TriggerEvent.id == uuid.UUID(trigger_id))
        )
        if not trigger_row:
            logger.error("trigger_not_found", extra={"trigger_id": trigger_id})
            return None

        company_row = await db.scalar(select(Company).where(Company.id == trigger_row.company_id))
        signal_rows = list((await db.scalars(select(Signal).where(Signal.trigger_id == trigger_row.id))).all())

        raw_signals = [
            RawSignal(
                source=s.source,
                company_name=company_row.canonical_name if company_row else "",
                company_domain=company_row.canonical_domain if company_row else "",
                signal_type=s.signal_type,
                signal_detail=s.signal_detail,
                detected_at=s.detected_at,
                source_url=s.source_url,
                raw_metadata=s.raw_metadata or {},
            )
            for s in signal_rows
        ]

        trigger = CompanyTrigger(
            trigger_id=trigger_id,
            canonical_domain=company_row.canonical_domain if company_row else "",
            canonical_name=company_row.canonical_name if company_row else "",
            signals=raw_signals,
            composite_freshness=trigger_row.composite_freshness,
            signal_count=trigger_row.signal_count,
            detected_at=trigger_row.created_at,
            status=trigger_row.status.value,
        )

        trigger_row.status = TriggerStatus.generating
        await db.commit()

        # Agent 1: Researcher
        context_block = await run_researcher(trigger)

        # Agent 2: Critic
        critic_output = await run_critic(
            context_block=context_block,
            prospect_role=_DEFAULT_PROSPECT["role"],
            trigger_id=trigger_id,
            db=db,
        )
        if critic_output is None:
            return None

        best_hook = critic_output.hooks[critic_output.best_hook_index]

        # Agent 3: Copywriter
        draft = await run_copywriter(
            hook=best_hook,
            prospect_name=_DEFAULT_PROSPECT["name"],
            prospect_role=_DEFAULT_PROSPECT["role"],
            company_name=trigger.canonical_name,
            trigger_id=trigger_id,
        )

        # Persist draft to DB
        draft_row = DraftEmailModel(
            trigger_id=trigger_row.id,
            subject=draft.subject,
            body=draft.body,
            word_count=draft.word_count,
            prospect_name=draft.prospect_name,
            prospect_role=draft.prospect_role,
            hook_used=draft.hook_used,
            quality_score=0.0,
            grounding_score=0.0,
        )
        db.add(draft_row)
        await db.flush()

        # Agent 4: Eval Judge
        eval_result = await run_eval_judge(draft, trigger, draft_row.id, db)

        draft_row.quality_score = eval_result.quality_score
        draft_row.grounding_score = eval_result.grounding_score
        await db.commit()

        logger.info(
            "generation_pipeline_done",
            extra={
                "trigger_id": trigger_id,
                "passed": eval_result.passed,
                "score": eval_result.combined_score,
            },
        )
        return draft

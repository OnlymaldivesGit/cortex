import uuid

from langsmith import traceable
from sqlalchemy.exc import IntegrityError

from core.logging import get_logger
from db.models import DraftEmail as DraftEmailModel
from db.session import AsyncSessionLocal
from generation.critic import run_critic
from generation.copywriter import run_copywriter
from generation.eval_judge import run_eval_judge
from generation.researcher import run_researcher
from generation.schemas import DraftEmail
from normalisation.schemas import CompanyTrigger

logger = get_logger(__name__)

_DEFAULT_PROSPECT = {"name": "the team", "role": "Head of ML Infrastructure"}


@traceable(name="generation_pipeline")
async def run_generation_pipeline(trigger: CompanyTrigger, customer_id: str) -> DraftEmail | None:
    # Agent 1: Researcher
    context_block = await run_researcher(trigger)

    async with AsyncSessionLocal() as db:
        # Agent 2: Critic
        critic_output = await run_critic(
            context_block=context_block,
            prospect_role=_DEFAULT_PROSPECT["role"],
            trigger_id=trigger.trigger_id,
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
            trigger_id=trigger.trigger_id,
        )

        # Persist draft to DB
        draft_row = DraftEmailModel(
            trigger_id=uuid.UUID(trigger.trigger_id),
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
        try:
            await db.flush()

            # Agent 4: Eval Judge
            eval_result = await run_eval_judge(draft, trigger, draft_row.id, db)

            draft_row.quality_score = eval_result.quality_score
            draft_row.grounding_score = eval_result.grounding_score
            await db.commit()

            logger.info(
                "generation_pipeline_done",
                extra={
                    "trigger_id": trigger.trigger_id,
                    "passed": eval_result.passed,
                    "score": eval_result.combined_score,
                },
            )
        except IntegrityError:
            await db.rollback()
            logger.warning("draft_db_write_skipped", extra={"trigger_id": str(trigger.trigger_id)})

        return draft

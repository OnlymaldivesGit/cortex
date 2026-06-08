import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""
End-to-end smoke test for the Cortex pipeline.
Runs outside Celery — calls each layer directly.

Usage:
    cd cortex/
    python scripts/test_pipeline.py
"""
import asyncio


async def main() -> None:
    from core.logging import get_logger
    logger = get_logger("smoke_test")

    # ── Step 1: GitHub worker ──────────────────────────────────────────────
    print("\n[1/5] Running GitHub ingestion worker…")
    from ingestion.workers.github_worker import run_github_worker
    github_signals = await run_github_worker()
    print(f"  → {len(github_signals)} raw signals from GitHub")

    for sig in github_signals[:3]:
        print(f"    • [{sig.signal_type}] {sig.company_name} — {sig.signal_detail[:80]}")

    if not github_signals:
        print("  ⚠  No GitHub signals (token missing or rate-limited). Continuing with empty set.")

    # Pull a few signals from news worker as fallback if github dry
    if not github_signals:
        print("\n  Trying news worker as fallback…")
        from ingestion.workers.news_worker import run_news_worker
        github_signals = (await run_news_worker())[:5]
        print(f"  → {len(github_signals)} signals from news worker")

    # ── Step 2: Normalisation ─────────────────────────────────────────────
    print("\n[2/5] Running normalisation pipeline…")
    from db.session import AsyncSessionLocal, init_db
    from normalisation.pipeline import normalise_signals

    await init_db()

    async with AsyncSessionLocal() as db:
        triggers = await normalise_signals(github_signals, db)

    print(f"  → {len(triggers)} CompanyTriggers produced")
    for t in triggers[:3]:
        print(f"    • {t.canonical_name} ({t.canonical_domain}) — {t.signal_count} signals, freshness={t.composite_freshness:.2f}")

    if not triggers:
        print("  ⚠  No triggers produced. Pipeline smoke test complete (no data to score).")
        return

    # ── Step 3: Scoring ───────────────────────────────────────────────────
    print("\n[3/5] Scoring triggers…")
    from scoring.engine import score_trigger

    scored = []
    async with AsyncSessionLocal() as db:
        for trigger in triggers[:5]:
            result = await score_trigger(trigger, customer_id="default", db=db)
            scored.append(result)
            print(f"    • {result.trigger.canonical_name}: signal={result.signal_strength:.1f}, icp={result.icp_fit:.1f}, final={result.final_score:.1f} → generate={result.should_generate}")

    hot = [s for s in scored if s.should_generate]
    print(f"  → {len(hot)}/{len(scored)} triggers eligible for generation")

    if not hot:
        print("  ⚠  No triggers scored >= 6.0 (check ICP config or signal quality).")
        print("     Run: python scripts/seed_icp.py to create default ICP config.")
        return

    # ── Step 4: Generation ────────────────────────────────────────────────
    best = hot[0]
    print(f"\n[4/5] Running generation pipeline for: {best.trigger.canonical_name}…")
    from generation.pipeline import run_generation_pipeline

    draft = await run_generation_pipeline(
        trigger=best.trigger,
        customer_id="default",
    )

    # ── Step 5: Print result ──────────────────────────────────────────────
    print("\n[5/5] Result:")
    if draft is None:
        print("  ⚠  Generation returned None (critic rejected or low confidence).")
    else:
        print(f"\n{'='*60}")
        print(f"  Subject : {draft.subject}")
        print(f"  Words   : {draft.word_count}")
        print(f"  Prospect: {draft.prospect_name} — {draft.prospect_role}")
        print(f"  Company : {draft.company_name}")
        print(f"\n  Body:\n")
        for line in draft.body.strip().split('\n'):
            print(f"    {line}")
        print(f"{'='*60}\n")
        print("✓ Smoke test passed.")


if __name__ == "__main__":
    asyncio.run(main())

"""Live end-to-end test of execute_analysis via real RoleRoutedProvider.
No credentials or case text printed to logs."""
import asyncio
import os
import sys
import time
from uuid import uuid4

sys.path.insert(0, "apps/api")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.core.config import get_settings
from app.providers.factory import build_routed_provider
from app.agent.graph import execute_analysis
from app.domain.models import CaseState

settings = get_settings()
print(f"provider_mode={settings.legal_agent_provider}")
print(f"api_key_present={bool(settings.nvidia_api_key)}")
print(f"base_url={settings.nvidia_base_url}")

INTAKE = (
    "On 1 July 2025, A rented a residential flat in Pune from B under an 11-month agreement. "
    "Monthly rent was 20000 and the refundable security deposit was 60000. A vacated on 30 June 2026. "
    "B deducted 15000 for painting, 10000 for cupboard damage, and 8000 for an allegedly unpaid "
    "electricity bill. A disputes the deductions, has photographs and an electricity receipt, and states "
    "that B has retained the entire deposit. The agreement requires refund within 30 days after vacating, "
    "subject to unpaid dues and reasonable restoration costs. No documents have yet been uploaded. "
    "A wants to understand applicable legal issues, possible remedies, and missing information."
)

state = CaseState(
    case_id=uuid4(),
    case_revision=1,
    raw_intake=INTAKE,
    status="draft",
    research_status="incomplete",
    created_at="2026-09-18T00:00:00Z",
    updated_at="2026-09-18T00:00:00Z",
)


async def main():
    provider = build_routed_provider(get_settings())
    print(f"provider type={type(provider).__name__}")

    events = []
    t0 = time.monotonic()
    try:
        async for event in execute_analysis(state, provider):
            events.append(event)
            print(f"[{event.stage}] {event.title}: {event.summary[:110]}")
    except Exception as e:
        print(f"EXCEPTION: {type(e).__name__}: {e}")
    dt = int((time.monotonic() - t0) * 1000)

    print(f"\n===== RESULT =====")
    print(f"elapsed_ms={dt}")
    print(f"events={len(events)}")
    print(f"status={state.status.value}")
    print(f"case_summary={bool(state.case_summary)}")
    print(f"parties={len(state.parties)}")
    print(f"established_facts={len(state.established_facts)}")
    for f in state.established_facts[:5]:
        print(f"  fact: statement={f.statement[:70]!r} status={f.status} source_text={bool(f.source_text)}")
    print(f"evidence={len(state.evidence)}")
    print(f"legal_issues={len(state.legal_issues)}")
    for i in state.legal_issues[:5]:
        print(f"  issue: {i.category} — {i.explanation[:80]!r}")
    print(f"missing_facts={len(state.missing_facts)}")
    print(f"research_status={state.research_status.value}")
    print(f"research_warnings={len(state.research_warnings)}")
    # Router instrumentation
    try:
        records = provider.router.call_records
        print(f"model_call_records={len(records)}")
        for r in records:
            print(f"  call: role={r.role.value} model={r.model} status={r.status} attempts={r.attempts} "
                  f"latency_ms={r.latency_ms} fallback={r.fallback_used} truncated={r.truncated} "
                  f"finish={r.finish_reason} validation={r.validation_status}")
    except Exception as e:
        print(f"could not inspect call records: {e}")


asyncio.run(main())

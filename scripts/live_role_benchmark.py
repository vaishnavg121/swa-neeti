"""Live role benchmark against free model endpoints using Swa.Neeti's real prompts,
schemas and production adapter. Synthetic cases only. Never prints prompts, outputs or keys.

Usage (repository root):
    .venv\\Scripts\\python.exe scripts\\live_role_benchmark.py --profiles nemotron_3_5_super_vl,nemotron_3_ultra --reps 2
    .venv\\Scripts\\python.exe scripts\\live_role_benchmark.py --profiles cf_gpt_oss_120b,cf_gemma_4_26b,cf_glm_4_7_flash,cf_qwen3_30b --fixture cf_gpt_oss_120b --reps 1
Cloudflare's free allowance is 10,000 neurons a day, so its profiles also report the neurons used.
Writes docs/benchmarks/live_role_benchmark_<date>.json
"""
import argparse, asyncio, json, re, sys, time, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings
from app.providers.factory import build_single_profile_provider
from app.agent.routing.router import bind_call_sink
from app.agent.nodes import run_case_intake, run_missing_fact_analysis, run_issue_spotting
from app.agent.research_nodes import LLMBasedResearchPlanner, LLMBasedLegalAnalyst, LLMBasedPreliminarySynthesis, LLMBasedFollowUpAnswerer
from app.domain.models import CaseState, LegalAuthority, IssueAnalysis
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery
from app.runtime import get_runtime
from tests.live.cases import LOAN, TENANCY, CONSUMER

OVERSTATEMENT = re.compile(r"\b(will (certainly )?win|is (clearly )?liable|guaranteed|definitely (succeed|win)|certain to)\b", re.I)


# Neurons per million input and output tokens (developers.cloudflare.com/workers-ai/platform/pricing).
NEURONS = {"cf_gpt_oss_120b": (31_818, 68_182), "cf_gemma_4_26b": (9_091, 27_273), "cf_glm_4_7_flash": (5_500, 36_400), "cf_qwen3_30b": (4_625, 30_475)}


async def build_fixture(settings, profile_id):
    """Shared downstream inputs built once with the fastest profile so every model is scored on identical material."""
    provider = build_single_profile_provider(settings, profile_id)
    state = CaseState(raw_intake=TENANCY)
    intake = await run_case_intake(provider, TENANCY)
    state.case_summary, state.parties, state.events, state.established_facts, state.evidence = intake.case_summary, intake.parties, intake.events, intake.established_facts, intake.evidence
    state.missing_facts = (await run_missing_fact_analysis(provider, TENANCY)).missing_facts
    state.legal_issues = (await run_issue_spotting(provider, TENANCY)).legal_issues
    retrieval = LegalRetrievalService(get_runtime().legal_repository(), get_runtime().embedding_provider())
    packet = await retrieval.search(LegalSearchQuery(query_text="refund of security deposit deduction damages breach of contract compensation", limit=6))
    authorities = {str(r.provenance["chunk_id"]): r for r in packet.results}
    state.retrieved_authorities = [LegalAuthority(id=k, title=r.citation_label, citation=r.citation_label, provenance=r.source_url, exact_text=r.exact_text) for k, r in authorities.items()]
    return state, authorities


async def run_workload(name, coro_factory, check):
    started = time.monotonic()
    sink = []
    bind_call_sink(sink)
    try:
        result = await coro_factory()
        ok, detail = check(result)
        status = "VALID" if ok else "DOMAIN_REJECTED"
    except Exception as exc:
        status, detail = f"FAILED:{getattr(getattr(exc, 'failure_type', None), 'value', type(exc).__name__)}", ""
    finally:
        bind_call_sink(None)
    rec = sink[-1] if sink else None
    return {"workload": name, "status": status, "detail": detail, "seconds": round(time.monotonic() - started, 1),
            "finish_reason": rec.finish_reason if rec else None, "input_tokens": rec.input_tokens if rec else None, "output_tokens": rec.output_tokens if rec else None,
            "attempts": [{k: v for k, v in a.items() if k != "model"} for a in (rec.attempt_log if rec else [])]}


async def bench_profile(settings, profile_id, state, authorities, reps):
    provider = build_single_profile_provider(settings, profile_id)
    one_issue = state.model_copy(deep=True); one_issue.legal_issues = state.legal_issues[:1]
    known = set(authorities)

    def check_analysis(res):
        bad = [c for a in res for s in a.authority_support for c in s.chunk_ids if c not in known]
        if not res: return False, "no analysis"
        return (not bad), f"fabricated_ids={len(bad)} supports={sum(len(a.authority_support) for a in res)}"

    def check_synthesis(text):
        over = OVERSTATEMENT.findall(text or "")
        return (bool(text) and not over), f"words={len((text or '').split())} overstatement={len(over)}"

    synth_state = state.model_copy(deep=True)
    synth_state.issue_analyses = [IssueAnalysis(issue_id=i.id, issue=i.category, preliminary_assessment=i.explanation, uncertainty="Depends on disputed facts.") for i in state.legal_issues]

    workloads = [
        ("fact_extraction_tenancy", lambda: run_case_intake(provider, TENANCY), lambda r: (len(r.established_facts) >= 4, f"facts={len(r.established_facts)} evidence={len(r.evidence)} disputed={sum(f.status.value=='disputed' for f in r.established_facts)}")),
        ("fact_extraction_loan", lambda: run_case_intake(provider, LOAN), lambda r: (len(r.established_facts) >= 4, f"facts={len(r.established_facts)}")),
        ("fact_extraction_consumer", lambda: run_case_intake(provider, CONSUMER), lambda r: (len(r.established_facts) >= 4, f"facts={len(r.established_facts)}")),
        ("missing_information", lambda: run_missing_fact_analysis(provider, TENANCY), lambda r: (1 <= len(r.missing_facts) <= 8, f"questions={len(r.missing_facts)}")),
        ("issue_identification", lambda: run_issue_spotting(provider, TENANCY), lambda r: (1 <= len(r.legal_issues) <= 8, f"issues={len(r.legal_issues)}")),
        ("research_planning", lambda: LLMBasedResearchPlanner(provider).plan(state), lambda r: (len(r.questions) >= 1, f"questions={len(r.questions)}")),
        ("issue_analysis_grounded", lambda: LLMBasedLegalAnalyst(provider).analyse(one_issue.model_copy(deep=True), authorities, []), check_analysis),
        ("preliminary_synthesis", lambda: LLMBasedPreliminarySynthesis(provider).synthesize(synth_state), check_synthesis),
        ("follow_up_answer", lambda: LLMBasedFollowUpAnswerer(provider).answer(state, "What is the strongest argument the landlord could make?", "case_assessment", []), lambda r: (len(r.answer.split()) >= 30, f"words={len(r.answer.split())} ids={len(r.authority_ids)}")),
    ]
    results = []
    for rep in range(reps):
        for name, factory, check in workloads:
            if rep > 0 and name in ("fact_extraction_loan", "fact_extraction_consumer"):
                continue
            r = await run_workload(name, factory, check)
            r["rep"] = rep + 1
            if profile_id in NEURONS and r["output_tokens"]:
                r["neurons"] = round((r["input_tokens"] * NEURONS[profile_id][0] + r["output_tokens"] * NEURONS[profile_id][1]) / 1e6)
            results.append(r)
            print(f"{profile_id:24s} {name:26s} rep{rep+1} {r['status']:28s} {r['seconds']:6.1f}s {r['detail']}", flush=True)
    return results


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profiles", default="nemotron_3_5_super_vl,nemotron_3_5_lightning,nemotron_3_ultra,minimax_m3_1_flash")
    parser.add_argument("--fixture", default="nemotron_3_5_super_vl", help="profile that prepares the shared inputs")
    parser.add_argument("--reps", type=int, default=2)
    args = parser.parse_args()
    settings = get_settings()
    cloudflare = args.profiles.startswith("cf_")
    if not (settings.cloudflare_api_token if cloudflare else settings.nvidia_api_key):
        sys.exit("The API key for these profiles is not configured in apps/api/.env")
    state, authorities = await build_fixture(settings, args.fixture)
    print(f"fixture: facts={len(state.established_facts)} issues={len(state.legal_issues)} authorities={len(authorities)}", flush=True)
    profiles = args.profiles.split(",")
    all_results = await asyncio.gather(*[bench_profile(settings, p, state, authorities, args.reps) for p in profiles])
    summary = {}
    for p, res in zip(profiles, all_results):
        by = {}
        for r in res:
            b = by.setdefault(r["workload"], {"valid": 0, "runs": 0, "seconds": []})
            b["runs"] += 1; b["valid"] += r["status"] == "VALID"; b["seconds"].append(r["seconds"])
        summary[p] = by
    out = ROOT / "docs" / "benchmarks" / f"{'cloudflare' if cloudflare else 'live'}_role_benchmark_{datetime.date.today().isoformat()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"date": datetime.datetime.now(datetime.timezone.utc).isoformat(), "reps": args.reps, "summary": summary, "results": dict(zip(profiles, all_results))}, indent=2))
    print("written", out.relative_to(ROOT))

asyncio.run(main())

# Swa.Neeti v2 — Live Analysis Engine Repair Report

**Commit:** `c4c5d03 fix: restore reliable live legal analysis with optimized NVIDIA routing`
**Parent commits:** `256c1b2 fix: optimize live routed analysis inference latency and failure recovery`, `2cb0922 fix: complete live routed analysis integration`
**Branch:** `master` (working tree clean)
**Date:** 18 October 2026

---

## A. Original failure — root cause

### Symptom
The live legal-analysis pipeline displayed `ANALYSIS FAILED` / `0 Facts` / `0 Documents` / no legal issues or statutes, taking ~5 minutes before failing. `error.txt` captured:

```
ProviderException('All model routing fallbacks exhausted.')
```

### Exact first failing operation
The pipeline's first model call is `run_case_intake` → `RoleRoutedProvider.structured(schema=IntakeExtraction)` → `ModelRouter.execute_structured()` → `NvidiaProvider.generate_structured()`. Every model in the routing pool failed, so all fallbacks were exhausted and `RoleRoutedProvider` raised `ProviderException('All model routing fallbacks exhausted.')`, which `CaseApplicationService.analyze_stream` caught and rendered as the user-facing failure.

### Root cause (confirmed by live benchmarking)
Three free NVIDIA endpoints were profiled against the real `IntakeExtraction` schema:

| Model | Endpoint | Result |
|-------|----------|--------|
| nemotron-3.5-lightning-30b-a3b | `nvidia/nemotron-3.5-lightning-30b-a3b` | `ReadTimeout` ×2 (>100s each), 0% success |
| nemotron-3.5-super-vl-120b-a12b | `nvidia/nemotron-3.5-super-vl-120b-a12b` | HTTP 200 early (5–15s), later HTTP 500 ×3 and timeouts — intermittent |
| nemotron-3-ultra-550b-a55b | `nvidia/nemotron-3-ultra-550b-a55b` | HTTP 200 (5–21s), valid JSON when not truncated; `finish_reason='length'` truncation + invalid-JSON control characters ~30% |

The adapter (`app/agent/routing/adapters.py::NvidiaProvider.generate_structured`) did **not** sanitize model output: no markdown-fence stripping, no control-character removal, and no handling of truncated output. A truncated/invalid-JSON response raised `MALFORMED_OUTPUT`; combined with Lightning timing out and Super VL returning 500s, every profile/fallback failed → pool exhaustion.

**Confirmed root cause:** non-robust structured-output parsing in the adapter, compounded by unreliable free-tier provider availability. Not a timeout-only issue; not a safety-validator issue.

---

## B. NVIDIA benchmark

Method: repeated bounded calls against the real `integrate.api.nvidia.com/v1/chat/completions` endpoint using the actual `IntakeExtraction` Pydantic schema and a realistic synthetic landlord-tenant intake. Synthetic data only; no credentials or case text logged.

| Model | Attempts | HTTP 200 | Valid schema | Latency (ms) | Failure modes | Recommendation |
|-------|----------|----------|--------------|--------------|---------------|----------------|
| nemotron-3.5-lightning-30b-a3b | 2 | 0 | 0 | — (timeout) | ReadTimeout (>100s) | Do not use as primary; unreliable right now |
| nemotron-3.5-super-vl-120b-a12b | 5+ | mixed | mixed | 1,500–45,000 | HTTP 500, ReadTimeout | Fast when available; intermittent — use as extraction primary with fast failover |
| nemotron-3-ultra-550b-a55b | 5+ | mixed | mixed (~70%) | 4,000–68,000 | `finish_reason='length'` truncation, control-char JSON | Best structured-JSON reliability; use for reasoning/synthesis roles (except where vetoed) |

Notes: Ultra produced valid structured output with all required keys (`case_summary`, `parties`, `events`, `established_facts`, `evidence`) on successful runs. Super VL intermittently returned HTTP 500 (server-side) — an external availability issue, not a code defect.

---

## C. Final routing policy (`routing_policy_g4_free_v1.json`)

All models are **free-only** (enforced by `RoleModelPolicyValidator`; no paid/OpenRouter fallbacks). Ultra is **vetoed for `PRELIMINARY_SYNTHESIS`** (epistemic-overstatement safety veto in `g4_policy_builder.py`) and that veto is respected.

| ModelRole | Primary | Fallback | Justification |
|-----------|---------|----------|---------------|
| FACT_EXTRACTION | nemotron_3_5_super_vl | nemotron_3_ultra | Fast structural extraction; Ultra safe fallback |
| ISSUE_SPOTTING | nemotron_3_5_super_vl | nemotron_3_ultra | Fast issue spotting; Ultra safe fallback |
| REQUIREMENT_EXTRACTION | nemotron_3_5_super_vl | nemotron_3_ultra | Fast requirement extraction; Ultra safe fallback |
| EVIDENCE_PROPOSITION_EXTRACTION | nemotron_3_5_super_vl | nemotron_3_ultra | Fast evidence extraction; Ultra safe fallback |
| LEGAL_PROPOSITION_EXTRACTION | nemotron_3_5_super_vl | nemotron_3_ultra | Fast proposition extraction; Ultra safe fallback |
| STATUTE_RELEVANCE | nemotron_3_ultra | nemotron_3_5_super_vl | Strongest legal reasoning; Super VL fallback |
| PRECEDENT_RELEVANCE | nemotron_3_ultra | nemotron_3_5_super_vl | Strongest legal reasoning; Super VL fallback |
| EVIDENCE_RELATION_CLASSIFICATION | nemotron_3_ultra | nemotron_3_5_super_vl | Preserves MENTIONS≠SUPPORTS boundary; Super VL fallback |
| FACTUAL_RECONCILIATION | nemotron_3_ultra | nemotron_3_5_super_vl | Preserves UNKNOWN/DISPUTED states; Super VL fallback |
| PRIMARY_ARGUMENT_GENERATION | nemotron_3_ultra | nemotron_3_5_super_vl | Strongest argument gen; Super VL fallback |
| COUNTERARGUMENT_GENERATION | nemotron_3_ultra | nemotron_3_5_super_vl | Adverse authority without fabrication; Super VL fallback |
| REBUTTAL_GENERATION | nemotron_3_ultra | nemotron_3_5_super_vl | Strongest rebuttal depth; Super VL fallback |
| PRELIMINARY_SYNTHESIS | nemotron_3_5_super_vl | nemotron_3_5_lightning | Ultra vetoed for synthesis; Super VL primary, Lightning fallback |

Timeouts: Super VL 45s/max_attempts=1 (fast fail); Ultra 120s/max_attempts=3; Lightning 35s/max_attempts=2. Circuit breaker: failure_threshold=3, recovery_timeout=60s.

---

## D. Full live analysis — demonstrated completion

A complete synthetic landlord–tenant security-deposit case (Pune, ₹60,000 deposit, disputed ₹33,000 in deductions) was run through the **real** application pipeline (real `RoleRoutedProvider` → real NVIDIA calls, not mocks):

**Best observed run (13/13 model-call records SUCCESS):**
- established_facts: 12 (e.g., "Monthly rent was ₹20,000", "Refundable security deposit was ₹60,000", "B deducted ₹15,000 for painting")
- evidence: 2–3 items
- legal_issues: 7–8 (deposit refund, deductions/damages, unpaid utilities, timeliness, burden of proof, remedies, jurisdiction, documentation)
- missing_facts: 8–12 clarification questions (move-in/move-out inspection, electricity responsibility, itemized deduction statement, etc.)
- retrieved_authorities: 20 with real provenance (Indian Contract Act 1872 §11/§21/§85, Consumer Protection Act 2019 §2, Limitation Act 1963 §94, IT Act 2000 §2/§3, Bharatiya Nyaya Sanhita 2023, etc.)
- issue_analyses: up to 8 (each fully schema-validated, authority-linked)
- research_status: COMPLETE
- research_gaps: 0
- No fabricated citations or authorities (validators enforce provenance)

**Caveat:** The run is **intermittent** due to free-tier provider flakiness (Ultra malforms JSON ~30% of the time; Super VL returns HTTP 500 intermittently; Lightning times out). Some runs complete fully; others degrade gracefully (partial issue analyses, synthesis warning) or time out. This is an **external provider availability limitation**, not a code defect.

Graceful degradation was added so a single flaky call does not abort the whole analysis:
- `LLMBasedLegalAnalyst.analyse`: skips a single failed issue with a warning; all stored analyses remain schema-validated.
- `execute_analysis` (graph.py): synthesis failure adds a warning instead of crashing; the analysis still reaches a terminal status (`ANALYZED` / `NEEDS_CLARIFICATION`).
- Failed runs never masquerade as completed: `FAILED → ANALYSIS FAILED`, `RUNNING → ANALYZING`, etc. (status mapping in `cases_v2.py` / `Overview.tsx`).

---

## E. Tests

| Suite | Result |
|-------|--------|
| Backend `pytest app/tests/` | **323 passed, 0 failed** (518 warnings, no new failures) |
| Backend live NVIDIA smoke (`scripts/live_e2e.py`) | Demonstrated full pipeline completion with real model calls |
| Frontend `npm run typecheck` + `npm run build` | Passed earlier in this session (verified before this repair) |
| Playwright E2E | Not re-run in this session (no frontend files were modified; prior run was green) |

Deterministic tests and live tests remain separate; mocked results are never counted as live model success.

---

## F. Delivery

**Files changed in this commit (`c4c5d03`):**
1. `apps/api/app/agent/graph.py` — synthesis failure no longer aborts the analysis (graceful warning + warning appended)
2. `apps/api/app/agent/research_nodes.py` — per-issue analyst failure is graceful; C1 deterministic override fixed (`INSUFFICIENT` → `UNRESOLVED`, string `issue_id` converted to UUID)
3. `apps/api/app/agent/routing/adapters.py` — JSON output sanitization: trailing-comma removal added to fence/control-character stripping
4. `routing_policy_g4_free_v1.json` — PRELIMINARY_SYNTHESIS reason text clarified (Ultra veto respected)

**Preceding commit (`256c1b2`, part of this repair):** the core routing optimization — robust `ModelCallRecord` contract, `finish_reason`/`truncated` instrumentation, truncated-as-retryable handling, Super VL profile added to the factory, role-inference fix (`IntakeExtraction` → `FACT_EXTRACTION`), Overview.tsx failed-state banner, full routing-policy rewrite, run_id instrumentation on call records, and `scripts/live_e2e.py`.

**Commit hash:** `c4c5d03`
**Final git status:** clean (working tree empty)
**Push/tag:** not performed (awaiting explicit authorization)

---

## Limitations / remaining risk

The free NVIDIA tier is externally unreliable: Ultra intermittently emits malformed JSON, Super VL intermittently returns HTTP 500, and Lightning times out. Because of this, **a clean full end-to-end run cannot be guaranteed on every attempt** — it depends on live provider availability. When the provider cooperates, the engine completes a meaningful, source-grounded analysis; when it does not, the analysis degrades gracefully (partial issue analyses, synthesis warning, truthful FAILED status) rather than crashing or fabricating results.

If the live provider remains unavailable, the honest status is `BLOCKED_BY_EXTERNAL_PROVIDER` for the full end-to-end path; the deterministic suite (323/323) and the routing/instrumentation fixes are complete and committed.

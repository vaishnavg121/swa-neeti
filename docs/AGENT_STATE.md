# Agent state and graph

`CaseState` in `apps/api/app/domain/models.py` is the canonical typed state. It includes case metadata, parties, events, facts, evidence, missing facts, preliminary issues, future research/authority/argument fields, contradictions, scenario branches, warnings, and execution status.

## M0 transitions

```
DRAFT -> case_intake -> missing_fact_analysis -> issue_spotting -> initial_summary
                                                              -> ANALYZED | NEEDS_CLARIFICATION
                                                         provider failure -> FAILED
```

Each node has one responsibility:

- `case_intake`: extracts input-supported parties, events, facts, and evidence.
- `missing_fact_analysis`: creates only legally material follow-up questions.
- `issue_spotting`: identifies preliminary legal categories, never conclusions.
- `initial_summary`: sets terminal status and emits a safe completion event.

## M3 research fields and loop

`CaseState` additionally carries `research_plan`, `research_iterations`, `issue_analyses`, `research_gaps`, `research_warnings`, and `research_status`. Each analysis links propositions only through retained chunk IDs; unknown IDs are rejected by support validation.

Only a material, issue-changing missing fact (for example, whether a transfer was a gift or loan) blocks research. Missing location may still permit preliminary central-law research. The bounded loop is `planning -> retrieval -> authority selection -> analysis -> sufficiency`; gaps can generate another limited search iteration, and the terminal state preserves incomplete coverage.

### M3.1 Gap taxonomy and branch state

`ResearchGap` now includes:
- `gap_type`: `RETRIEVAL_GAP` | `SUPPORT_GAP` | `FACT_GAP` | `CORPUS_COVERAGE_GAP`
- `retryable`: deterministic flag controlling whether the gap consumes an iteration
- `required_document_or_domain`: the missing corpus domain (for coverage gaps)
- `occurrence_count`: deduplication counter

`ResearchQuestion.status` uses `ResearchQuestionStatus`:
`PENDING` | `IN_PROGRESS` | `SUFFICIENT` | `PARTIAL` | `BLOCKED_BY_FACT` | `BLOCKED_BY_CORPUS` | `EXHAUSTED`

`CorpusCoverageService` provides centralized coverage queries (`has_evidence_law()`, `has_procedural_law()`, `missing_domains_for_query()`). No hard-coded corpus checks in agent logic.

## Invariants

- Every `MaterialFact` in M0 carries `source_text` from the user's intake.
- `MissingFact.status` is `missing`, and missing questions do not enter established facts.
- Every `LegalIssue` is `preliminary` and requires authoritative research.
- `retrieved_authorities` stays empty in M0; a future authority requires provenance.
- Errors terminate the run with `FAILED` and an opaque user-safe message.
# M4 adversarial additions

`CaseState` now carries `legal_arguments`, `argument_pairs`, `argument_assessments`, `material_fact_analyses`, `case_turn_scenarios`, and `balanced_assessments`. Existing `contradictions` remains backwards compatible and now supports typed references, materiality, authority IDs, and status.

## M8 derived reasoning state

`reasoning_graph_summary`, `support_matrices`, and `analysis_stale` record the validated graph revision and the compact issue views consumed by synthesis/frontend. Canonical facts, evidence, authorities, and scenarios remain in their existing fields. A document mutation marks the analysis stale; a successful graph validation clears it. Invalid graphs clear support matrices and block synthesis.

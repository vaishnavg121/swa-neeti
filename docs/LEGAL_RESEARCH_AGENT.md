# Legal research agent (M3 + M3.1)

The M3 graph extends the M0 intake pipeline after issue spotting:

```
intake -> missing facts -> issue spotting -> research planning -> restricted legal search
       -> authority selection -> issue analysis -> support validation -> sufficiency
       -> bounded gap iteration -> preliminary synthesis
```

`ResearchService` is separate from HTTP and model providers. Its only corpus capability is `RestrictedLegalRetrievalTool.search_legal_authorities()`, which accepts M2's typed `LegalSearchQuery`; it has no SQL, filesystem, or web access.

The planner makes bounded, non-leading questions (maximum three searches each). It uses the current preliminary issue categories to request Contract Act or BNS authority; evidence-law questions explicitly generate a corpus gap because BSA is not currently ingested. Results are deduplicated by parent section and capped before analysis.

`IssueAnalysis` contains only source-linked `AuthoritySupport` records. `validate_authority_support()` rejects unknown chunk IDs. The deterministic sufficiency controller reports `SUFFICIENT`, `PARTIAL`, or `INSUFFICIENT`; it may make up to three iterations and preserves unresolved gaps rather than forcing a conclusion.

## M3.1 Gap-Aware Branch Termination

Research gaps are classified into four types with deterministic retry policies:

| Gap Type | Meaning | Retryable | Action |
|---|---|---|---|
| `RETRIEVAL_GAP` | Relevant law likely exists but retrieval found insufficient authority | Yes | Reformulate query, search again |
| `SUPPORT_GAP` | Some authority retrieved but insufficient for key propositions | Yes | Targeted search for stronger authority |
| `FACT_GAP` | Legal research cannot resolve without a material case fact | No | Flag missing fact, do not search law |
| `CORPUS_COVERAGE_GAP` | Required authoritative corpus (e.g., BSA) not indexed | No | Terminate branch, preserve warning |

Gaps are deduplicated by (issue, question, gap_type, required_domain). The research loop tracks per-question status (`SUFFICIENT`, `PARTIAL`, `BLOCKED_BY_FACT`, `BLOCKED_BY_CORPUS`, `EXHAUSTED`). Completed and non-retryable branches are skipped in subsequent iterations. The global iteration limit applies only to retryable work.

Corpus coverage is queried centrally via `CorpusCoverageService` — no hard-coded checks in agent logic. Adding a missing Act (e.g., BSA) automatically unblocks the branch.

Research actions are safe execution trace events, not chain-of-thought: planning, question creation, search start/completion, retained authority, gap (with type), branch termination, analysis, iteration, and sufficiency. The final output is always a **preliminary legal research analysis**, not a legal opinion or outcome prediction.
# M4 extension

Adversarial reasoning consumes only the M3 research packet. It does not launch a second retrieval loop or provide law from memory. Scenarios are conditional and preserve retained-authority provenance.
# M5 coverage behavior

Coverage is derived from actual document metadata through `CorpusCoverageService`. The current eight-source central-law corpus includes BSA and BNSS. A branch becomes a non-retryable corpus gap only when its required domain is genuinely absent; adding a document unlocks that domain without changing agent logic.

## M8 graph-aware synthesis

After bounded legal and adversarial research, retained authority IDs are converted into typed statute/precedent edges. Unresolved authority labels are skipped. The preliminary synthesis receives validated issue support matrices and is not run when graph validation fails. Explicit citations and evidence quotations are checked again before the generated summary is retained.

# Conversational Case Evolution (H2)
## Typed Follow-Up Intents & Case Mutation

Follow-ups in Swa.Neeti are strictly typed and routed to deterministic handlers. This isolates canonical case state from exploratory LLM chat and prevents conversational drift.

### FollowUpIntent Taxonomy
* **Canonical Mutations**: FACT_ASSERTION, FACT_CORRECTION, FACT_WITHDRAWAL, EVIDENCE_SUBMISSION, EVIDENCE_QUESTION
* **Exploratory Overlays**: HYPOTHETICAL, SCENARIO_COMPARISON
* **Derived Research**: RESEARCH_EXPANSION
* **Read-Only / Explanatory**: LEGAL_EXPLANATION, AUTHORITY_EXPLANATION, CASE_STATUS_QUERY, MISSING_INFORMATION_QUERY

### Mutation Matrix
Canonical state (CanonicalCase.revision) is only incremented when an explicitly mutating intent safely completes a transaction.
- New facts become UserAssertions, pending Phase E reconciliation.
- Exact corrections supersede older FactVersions with new derivations.
- Read-only explanation intents answer from current DerivedReasoning and never touch revision.

### Impact Analysis
When a canonical mutation occurs, FollowUpImpactAnalyzer assesses its downstream blast radius:
- Changes to irrelevant metadata yield NO_REANALYSIS.
- Missing target facts yield targeted queries.
- Material factual updates trigger recomputation via FollowUpReanalysisPlanner.

### Hypotheticals & Scenario Isolation
HYPOTHETICAL intents generate a ScenarioOverlay. The core FactStatus and DerivedFactualState are never contaminated by "What if?" statements. A user must explicitly confirm a scenario via a later FACT_ASSERTION to promote it to case reality.

### Concurrency & Idempotency
Each typed mutation expects the canonical case_revision and provides an idempotency_key. 
- **Idempotency**: Repeated retries of the identical network request return the exact cached FollowUpResult. No duplicate assertions or reruns.
- **Concurrency**: Dual corrections against evision=N race. One wins and increments to N+1. The loser hits REVISION_CONFLICT and must be evaluated against the new state.

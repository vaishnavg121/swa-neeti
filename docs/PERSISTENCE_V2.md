# Swa.Neeti Persistence Model v2 (Phase B1)

## Overview

Milestone B1 establishes a durable, normalized persistence foundation for Swa.Neeti v2 canonical state. 
This marks a shift from large JSON-blob architectures to a disciplined, transaction-safe relational database implementation in SQLite.

## Authoritative Data Ownership
- **Canonical Store**: `cases_v2.sqlite3` owns the source of truth for the case lifecycle, facts, clarification questions, and scenario history.
- **Derived Storage**: `analysis_runs` is separated from `cases`. Derived models like `LegalIssue`, `Argument`, and `LegalAuthority` will be persisted in subsequent milestones.
- **Evidence Storage**: Remains temporarily decoupled in `evidence.sqlite3`.

## Case Revision Semantics & Optimistic Concurrency
The `case_revision` is fundamental to V2. 
- Every successful USER-LEVEL CANONICAL MUTATION increments the `case_revision` exactly once.
- Concurrency is managed via **Optimistic Revision Checking**. When writing to the database, a mutation must supply the `expected_revision`. If the database's current revision differs from the expected revision, the transaction fails closed, preventing silent overwrites of stale state.

## Transaction Boundaries
Database transactions are tightly scoped using Python's `sqlite3` context managers (`with conn:`). This ensures atomicity for operations like `apply_correction`, which involves superseding a `FactVersion`, creating a new `FactVersion`, creating a `Correction` record, and incrementing `case_revision`. A failure at any point rolls back the entire operation safely.

## Table / Entity Map
- `cases`: The root aggregate (`case_id`, `lifecycle_status`, `case_revision`).
- `assertions`: Raw claims made by a user or system.
- `propositions`: Normalized statements (Factual, Legal, etc.).
- `facts` / `fact_versions`: The historical evolution of canonical facts. `FactVersion` enforces a unique index on active versions.
- `clarification_questions` / `clarification_answers`: State of semantic queries. `UNKNOWN` dispositions are stored safely without forcing fact creation.
- `corrections`: Explicit linkages detailing the supersession of fact versions.
- `contradictions`: Pointers to conflicting propositions.
- `scenarios`: Sandboxed scenario boundaries.
- `analysis_runs`: Recomputable execution records linking to the specific `input_case_revision` they executed against.

## Data-Root Resolution
Database files are resolved safely via `SWANEETI_DATA_DIR` in `config.py`. This defaults to a predictable path (`.swaneeti_data`) located consistently at the project root, regardless of the Python process's current working directory.

## Document / Evidence Referential Strategy
Currently, `cases_v2.sqlite3` and `evidence.sqlite3` exist as separate SQLite databases. SQLite does not support cross-database foreign key enforcement. 
**Decision (Strategy B)**: We will temporarily keep the stores separate to avoid a destructive rewrite of the evidence ingestion pipeline in B1. We enforce parent-case existence strictly through the repository service API layer and plan full consolidation into a single data-store in Phase B2/B3.

## Milestone B2: Runtime Persistence Cutover
In Milestone B2, we integrated `cases_v2.sqlite3` directly into the FastAPI application, replacing `InMemoryCaseRepository`.

### The `CaseApplicationService` Adapter
- Acts as the orchestrator between canonical state (`cases_v2.sqlite3`) and the legacy LLM analysis engine.
- Instead of keeping a second authoritative copy of `CaseState` in memory, the adapter **dynamically reconstructs** a legacy `CaseState` struct for the frontend on every request.
- It pulls the base facts (like user intake) from `CanonicalCase`.
- It overlays the **derived analysis snapshot**, which is now stored durably as a JSON blob (`result_snapshot`) directly on the `analysis_runs` table.

### Case Creation & Lifecycle
- `POST /api/cases` writes a durable canonical case and creates a user intake assertion.
- Analysis execution is orchestrated using `AnalysisRun`. A failed analysis run does **not** fail the case itself. The UI can retry analysis if it fails.
- Cross-case evidence referential integrity is enforced at the API layer: you cannot upload or delete documents for a case that doesn't exist in `cases_v2.sqlite3`.

### Separation of Canonical and Derived Data
- The LLM's generated "facts," "issues," and "arguments" are strictly **derived**. They live in the `result_snapshot` of the `AnalysisRun`.
- Clarifications and follow-ups append to the Canonical `Assertion` table. The adapter handles merging these updates back into the snapshot for legacy compatibility.

## Restart Durability
All critical canonical operations survive process termination and DB closure. Assertions, Clarification states, Corrections, and AnalysisRuns are stored durably and persist their identifiers identically across restarts.

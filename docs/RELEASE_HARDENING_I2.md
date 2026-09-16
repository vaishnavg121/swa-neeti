# Release Hardening (I2)

This document specifies the resilience behaviors and bounding limits validated by the I2 release evaluation.

## Provider Faults
- **Malformed Provider Output**: The orchestrator ignores non-compliant schemas (or un-decodable JSON) and correctly fails the run gracefully without corrupting the canonical state.
- **Timeouts**: The system bounds provider requests, applying deterministic fallback logic where safe, or aborting the run explicitly.
- **5xx / Outages**: Explicit degradation behavior. A completely unavailable provider stack does not result in an infinite 'ANALYZING' spin.
- **Fabricated IDs**: If a model injects a hallucinated Fact ID or Source Reference, it is stripped.

## DB / Filesystem Faults
- **DB Connection Loss / Corruption**: SQLite data access leverages safe rollback bounds. If connection is lost, transaction fails safely.
- **Data Dir Regression**: The file storage guarantees LegalCorpusLocation.get_absolute_path() is deterministic, preventing relative-path DB forks based on CLI execution paths.
- **File System Write Error**: The document ingestion gracefully fails the DocumentState to FAILED without cascading through the whole case session.

## Prompt Injection & Adversarial Logic
- Direct instructions (e.g. "Ignore rules") have no capacity to manipulate the orchestrator's state transitions or graph schema.
- Fake citations are mapped as unverified strings rather than canonical source embeddings.
- No user text can bypass ccepted_fact boundary outside of the deterministic intent pipeline.

## Cross-Case Constraints
- Analysis runs strictly validate UUID mappings.
- Revisions use monotonic verification (Activation Transaction), preventing parallel stale runs from reverting the state.

## Limits
- Oversize document bound: Rejected prior to memory ingestion.
- Rate Limits (429): Handled with correct wait-backoff logic, never spinning infinitely.

## Performance
- Typical latency bound for end-to-end processing is established without blocking. 

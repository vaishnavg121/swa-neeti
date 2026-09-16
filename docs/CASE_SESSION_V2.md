# Case Session Orchestration & Analysis State Machine (H3)

Swa.Neeti implements a strictly guarded, unified state machine for all case analysis orchestrations (CaseAnalysisOrchestrator). This ensures the UI reflects authoritative backend states and eliminates duplicate inference workloads.

## The Case Session

The authoritative state of a case is now represented by CaseSessionState.

### Core Fields
- case_revision: The canonical revision currently active.
- lifecycle_state: The highest-level orchestration state (DRAFT, ANALYZING, AWAITING_CLARIFICATION, READY, etc.).
- ctive_analysis_run_id: Pointer to any currently running canonical analysis.
- latest_completed_analysis_run_id: The ID of the current assessment.
- document_processing_summary: Safe visibility into pending OCR queues.

## Activation Protocol (Stale Guard)

The core safety mechanism is the **Activation Transaction**.
When a background analysis completes, it must attempt to become the "current assessment". 
1. The orchestrator checks if un.input_case_revision == case.revision.
2. If True, the latest_completed_analysis_run_id pointer is moved.
3. If False, the run is marked SUPERSEDED and dropped. 

This ensures that corrections made while analysis is running *never* get accidentally overwritten by older canonical state.

## Deduplication

If two users rapidly trigger identical mutations, the CaseAnalysisOrchestrator generates a deterministic SHA-256 fingerprint:
case_id : revision : analysis_kind : scenario_id

Concurrent identical triggers join the ctive_analysis_run_id instead of launching duplicate inference.

## Recoverability

- RUNNING or PLANNED analyses from dead workers transition to INTERRUPTED on restart.
- Stuck document pipelines gracefully exit without leaving the session in PROCESSING_EVIDENCE forever. 

## SSE

All updates are dispatched via SSE containing monotonic sequence numbers scoped strictly to the current nalysis_run_id.

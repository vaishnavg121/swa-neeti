import uuid
import hashlib
from typing import Dict, List, Optional
from datetime import datetime, timezone

from app.domain.models_v2 import (
    CanonicalCase, CaseSessionState, CaseLifecycleState, AnalysisPlan,
    AnalysisKind, AnalysisRunSummary, AnalysisRunStatus, DocumentProcessingSummary,
    DocumentProcessingState, OrchestrationException, FollowUpImpact
)

class CaseAnalysisOrchestrator:
    def __init__(self):
        # In-memory storage for analysis runs (representing DB)
        self.runs: Dict[uuid.UUID, AnalysisRunSummary] = {}
        # In-memory session states
        self.sessions: Dict[uuid.UUID, CaseSessionState] = {}
        # Simple lock representation for dedup
        self.active_dedup_keys: Dict[str, uuid.UUID] = {}
        
    def _get_session(self, case_id: uuid.UUID, case_revision: int) -> CaseSessionState:
        if case_id not in self.sessions:
            self.sessions[case_id] = CaseSessionState(
                case_id=case_id,
                case_revision=case_revision,
                lifecycle_state=CaseLifecycleState.DRAFT
            )
        session = self.sessions[case_id]
        # Sync revision
        if session.case_revision != case_revision:
            session.case_revision = case_revision
        return session
        
    def _generate_dedup_key(self, case_id: uuid.UUID, revision: int, kind: AnalysisKind, scenario_id: Optional[uuid.UUID]) -> str:
        base = f"{case_id}:{revision}:{kind.value}"
        if scenario_id:
            base += f":{scenario_id}"
        return hashlib.sha256(base.encode()).hexdigest()

    def handle_initial_analysis(self, case: CanonicalCase) -> uuid.UUID:
        session = self._get_session(case.id, case.revision)
        if session.lifecycle_state != CaseLifecycleState.DRAFT:
            raise OrchestrationException("INVALID_SESSION_TRANSITION")
            
        session.lifecycle_state = CaseLifecycleState.READY_FOR_ANALYSIS
        
        plan = AnalysisPlan(
            case_id=case.id,
            input_case_revision=case.revision,
            analysis_kind=AnalysisKind.INITIAL,
            reason="Initial case analysis"
        )
        
        return self._start_analysis(session, plan)

    def handle_clarification_submission(self, case: CanonicalCase, has_documents: bool) -> uuid.UUID:
        session = self._get_session(case.id, case.revision)
        
        if session.lifecycle_state != CaseLifecycleState.AWAITING_CLARIFICATION:
            raise OrchestrationException("INVALID_SESSION_TRANSITION")
            
        session.lifecycle_state = CaseLifecycleState.CLARIFICATION_SUBMITTED
        
        if has_documents:
            session.lifecycle_state = CaseLifecycleState.PROCESSING_EVIDENCE
            # Wait for document readiness...
            # The system must check terminal states (READY, OCR_REQUIRED, FAILED)
            # We mock this delay for tests via direct calls to check_document_readiness
            return None
            
        return self.trigger_reanalysis(case, AnalysisKind.REANALYSIS, "Clarification submitted")
        
    def check_document_readiness(self, case: CanonicalCase, summary: DocumentProcessingSummary) -> Optional[uuid.UUID]:
        session = self._get_session(case.id, case.revision)
        if session.lifecycle_state != CaseLifecycleState.PROCESSING_EVIDENCE:
            return None
            
        session.document_processing_summary = summary
        
        if summary.pending > 0 or summary.processing > 0:
            return None # Still waiting
            
        # All terminal. OCR_REQUIRED and FAILED do not block analysis forever.
        if summary.ocr_required > 0:
            session.warnings.append("Some documents require OCR and were skipped.")
        if summary.failed > 0:
            session.warnings.append("Some documents failed extraction and were skipped.")
            
        return self.trigger_reanalysis(case, AnalysisKind.EVIDENCE_DELTA, "Documents processed")

    def trigger_reanalysis(self, case: CanonicalCase, kind: AnalysisKind, reason: str, scenario_id: Optional[uuid.UUID] = None) -> uuid.UUID:
        session = self._get_session(case.id, case.revision)
        
        # Determine transition
        if kind == AnalysisKind.SCENARIO:
            session.lifecycle_state = CaseLifecycleState.SCENARIO_ANALYZING
        elif kind == AnalysisKind.RESEARCH_EXPANSION:
            session.lifecycle_state = CaseLifecycleState.RESEARCH_EXPANDING
        else:
            session.lifecycle_state = CaseLifecycleState.REANALYZING

        plan = AnalysisPlan(
            case_id=case.id,
            input_case_revision=case.revision,
            analysis_kind=kind,
            scenario_id=scenario_id,
            reason=reason
        )
        
        return self._start_analysis(session, plan)

    def _start_analysis(self, session: CaseSessionState, plan: AnalysisPlan) -> uuid.UUID:
        dedup_key = self._generate_dedup_key(session.case_id, session.case_revision, plan.analysis_kind, plan.scenario_id)
        
        if dedup_key in self.active_dedup_keys:
            existing_run_id = self.active_dedup_keys[dedup_key]
            # Ensure it hasn't failed/cancelled
            if self.runs[existing_run_id].status in [AnalysisRunStatus.RUNNING, AnalysisRunStatus.PLANNED]:
                return existing_run_id
                
        # Mark running runs for THIS case (non-scenario/research) as superseded if revision bumped
        if plan.analysis_kind in [AnalysisKind.INITIAL, AnalysisKind.REANALYSIS, AnalysisKind.EVIDENCE_DELTA]:
            if session.active_analysis_run_id:
                prev_run = self.runs.get(session.active_analysis_run_id)
                if prev_run and prev_run.status in [AnalysisRunStatus.RUNNING, AnalysisRunStatus.PLANNED]:
                    if prev_run.input_case_revision != session.case_revision:
                        prev_run.status = AnalysisRunStatus.SUPERSEDED

        run = AnalysisRunSummary(
            case_id=session.case_id,
            input_case_revision=session.case_revision,
            analysis_kind=plan.analysis_kind,
            status=AnalysisRunStatus.RUNNING,
            plan=plan
        )
        
        self.runs[run.id] = run
        self.active_dedup_keys[dedup_key] = run.id
        
        if plan.analysis_kind not in [AnalysisKind.SCENARIO, AnalysisKind.RESEARCH_EXPANSION]:
            session.active_analysis_run_id = run.id
            session.lifecycle_state = CaseLifecycleState.ANALYZING
            
        return run.id

    def complete_analysis(self, case: CanonicalCase, run_id: uuid.UUID, new_state: CaseLifecycleState = CaseLifecycleState.READY) -> bool:
        """
        Activation transaction. Verifies staleness before updating the current assessment pointer.
        Returns True if successfully activated, False if rejected as stale.
        """
        run = self.runs.get(run_id)
        if not run:
            raise OrchestrationException("Run not found")
            
        # Stale activation test
        if run.input_case_revision != case.revision:
            run.status = AnalysisRunStatus.SUPERSEDED
            run.completed_at = datetime.now(timezone.utc)
            return False # Stale run cannot become current
            
        run.status = AnalysisRunStatus.COMPLETED
        run.completed_at = datetime.now(timezone.utc)
        
        session = self._get_session(case.id, case.revision)
        
        if run.analysis_kind not in [AnalysisKind.SCENARIO, AnalysisKind.RESEARCH_EXPANSION]:
            session.latest_completed_analysis_run_id = run.id
            session.lifecycle_state = new_state
        else:
            # For scenario or research expansion, we just drop back to READY
            session.lifecycle_state = CaseLifecycleState.READY
            
        return True

    def process_follow_up_impact(self, case: CanonicalCase, impact: FollowUpImpact, intent_name: str) -> Optional[uuid.UUID]:
        if impact == FollowUpImpact.NO_REANALYSIS:
            session = self._get_session(case.id, case.revision)
            # Session remains READY. No new run.
            if session.lifecycle_state not in [CaseLifecycleState.READY, CaseLifecycleState.AWAITING_CLARIFICATION]:
                 session.lifecycle_state = CaseLifecycleState.READY
            return None
            
        return self.trigger_reanalysis(case, AnalysisKind.REANALYSIS, f"Triggered by {intent_name}")
        
    def recover_after_restart(self, case_id: uuid.UUID):
        """Simulates finding broken runs and setting them to INTERRUPTED."""
        session = self.sessions.get(case_id)
        if not session:
            return
            
        if session.active_analysis_run_id:
            run = self.runs.get(session.active_analysis_run_id)
            if run and run.status == AnalysisRunStatus.RUNNING:
                run.status = AnalysisRunStatus.INTERRUPTED
                session.lifecycle_state = CaseLifecycleState.READY # Reset so a new one can be started safely

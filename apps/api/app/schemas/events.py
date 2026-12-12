from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class StreamEventType(str, Enum):
    CASE_CREATED = "case_created"
    CASE_INTAKE_STARTED = "case_intake_started"
    FACTS_EXTRACTED = "facts_extracted"
    MISSING_FACT_ANALYSIS_STARTED = "missing_fact_analysis_started"
    MISSING_FACT_IDENTIFIED = "missing_fact_identified"
    MISSING_FACT_ANALYSIS_COMPLETED = "missing_fact_analysis_completed"
    ISSUE_SPOTTING_STARTED = "issue_spotting_started"
    LEGAL_ISSUE_IDENTIFIED = "legal_issue_identified"
    ISSUE_SPOTTING_COMPLETED = "issue_spotting_completed"
    RESEARCH_PLANNING_STARTED = "research_planning_started"
    RESEARCH_QUESTION_CREATED = "research_question_created"
    LEGAL_SEARCH_STARTED = "legal_search_started"
    LEGAL_SEARCH_COMPLETED = "legal_search_completed"
    AUTHORITY_RETRIEVED = "authority_retrieved"
    CASE_LAW_SEARCH_STARTED = "case_law_search_started"
    CASE_LAW_SEARCH_COMPLETED = "case_law_search_completed"
    PRECEDENT_RETRIEVED = "precedent_retrieved"
    PRECEDENT_COMPARISON_STARTED = "precedent_comparison_started"
    PRECEDENT_COMPARISON_COMPLETED = "precedent_comparison_completed"
    DOCUMENT_FACT_RECONCILIATION_STARTED = "document_fact_reconciliation_started"
    DOCUMENT_FACT_RECONCILED = "document_fact_reconciled"
    REASONING_GRAPH_BUILD_STARTED = "reasoning_graph_build_started"
    REASONING_GRAPH_BUILD_COMPLETED = "reasoning_graph_build_completed"
    REASONING_GRAPH_VALIDATION_STARTED = "reasoning_graph_validation_started"
    REASONING_GRAPH_VALIDATION_COMPLETED = "reasoning_graph_validation_completed"
    SUPPORT_MATRIX_STARTED = "support_matrix_started"
    SUPPORT_MATRIX_COMPLETED = "support_matrix_completed"
    ISSUE_ANALYSIS_STARTED = "issue_analysis_started"
    ISSUE_ANALYSIS_COMPLETED = "issue_analysis_completed"
    RESEARCH_GAP_DETECTED = "research_gap_detected"
    RESEARCH_ITERATION_STARTED = "research_iteration_started"
    SUFFICIENCY_CHECK_STARTED = "sufficiency_check_started"
    SUFFICIENCY_CHECK_COMPLETED = "sufficiency_check_completed"
    ARGUMENT_ANALYSIS_STARTED = "argument_analysis_started"
    PRIMARY_ARGUMENT_COMPLETED = "primary_argument_completed"
    OPPOSING_ARGUMENT_COMPLETED = "opposing_argument_completed"
    CONTRADICTION_CHECK_STARTED = "contradiction_check_started"
    CONTRADICTION_DETECTED = "contradiction_detected"
    CONTRADICTION_CHECK_COMPLETED = "contradiction_check_completed"
    MATERIAL_FACT_ANALYSIS_STARTED = "material_fact_analysis_started"
    MATERIAL_FACT_IDENTIFIED = "material_fact_identified"
    SCENARIO_GENERATION_STARTED = "scenario_generation_started"
    CASE_TURN_IDENTIFIED = "case_turn_identified"
    SCENARIO_GENERATION_COMPLETED = "scenario_generation_completed"
    BALANCED_ASSESSMENT_STARTED = "balanced_assessment_started"
    BALANCED_ASSESSMENT_COMPLETED = "balanced_assessment_completed"
    PRELIMINARY_SYNTHESIS_STARTED = "preliminary_synthesis_started"
    SYNTHESIS_STARTED = "synthesis_started"
    ANALYSIS_COMPLETED = "analysis_completed"
    STAGE_STATUS = "stage_status"
    RUN_STARTED = "run_started"
    ANALYSIS_FAILED = "analysis_failed"
    ERROR = "error"


class AgentStreamEvent(BaseModel):
    type: StreamEventType
    stage: str
    title: str
    summary: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = Field(default_factory=dict)

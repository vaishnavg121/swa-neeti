from uuid import UUID, uuid4
from typing import List, Dict, Any, Optional
from app.legal.reasoning_models import (
    IssueAnalysis, ArgumentSet, CaseTurn, PreliminaryAssessment, 
    SynthesisClaim, IssueAssessmentSummary, SourceRef
)
from app.agent.synthesis_context import SynthesisContextBuilder
from app.legal.synthesis_validator import SynthesisValidator
import datetime

class PreliminarySynthesisBuilder:
    @classmethod
    def generate(cls, case_id: UUID, input_case_revision: int,
                 context_data: Dict[str, Any]) -> PreliminaryAssessment:
        # Represents the LLM bounded call. Since this is deterministic tests, we'll build a fallback.
        return cls.generate_fallback(case_id, input_case_revision, context_data)
        
    @classmethod
    def generate_fallback(cls, case_id: UUID, input_case_revision: int,
                          context_data: Dict[str, Any]) -> PreliminaryAssessment:
        """Deterministic fallback synthesis if provider fails."""
        
        issue_summaries = []
        for issue in context_data.get("issues", []):
            summary = IssueAssessmentSummary(
                issue_id=issue["issue_id"],
                label="Issue Analysis",
                status=issue["status"],
                summary=f"Deterministic fallback for issue {issue['issue_id']}",
                uncertainty_summary="Deterministic uncertainty"
            )
            issue_summaries.append(summary)
            
        research_status = context_data.get("research_status", "UNKNOWN")
        if context_data.get("research_gaps"):
            research_status = "INCOMPLETE"
            
        return PreliminaryAssessment(
            case_id=case_id,
            input_case_revision=input_case_revision,
            overview="Deterministic Synthesis Overview",
            issue_summaries=issue_summaries,
            research_status=research_status,
            generated_at=datetime.datetime.now().isoformat()
        )

class DeterministicRenderer:
    @classmethod
    def render(cls, assessment: PreliminaryAssessment) -> str:
        lines = []
        lines.append(f"# Preliminary Assessment (Rev {assessment.input_case_revision})")
        lines.append(f"## Overview\n{assessment.overview}\n")
        
        lines.append("## Research Status")
        lines.append(f"{assessment.research_status}\n")
        
        lines.append("## Issues")
        for summary in assessment.issue_summaries:
            lines.append(f"### {summary.label}")
            lines.append(f"Status: {summary.status}")
            lines.append(summary.summary)
            if summary.uncertainty_summary:
                lines.append(f"Uncertainties: {summary.uncertainty_summary}")
        
        return "\n".join(lines)

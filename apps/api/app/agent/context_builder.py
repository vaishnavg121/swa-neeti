from dataclasses import dataclass
from typing import List, Optional
from uuid import UUID

from app.domain.models import CaseState
from app.legal.corpus import CorpusCapabilities
from app.legal.research_models import CandidateLegalIssue, ResearchQuestion


@dataclass(frozen=True)
class ResearchContext:
    case_id: UUID
    jurisdiction: Optional[str]
    facts: List[dict]
    active_issues: List[dict]
    answered_questions: List[dict]
    corpus_capabilities: CorpusCapabilities


class ResearchContextBuilder:
    """
    Deterministically projects a canonical CaseState and CorpusCapabilities into a 
    bounded context for research/issue planning to prevent context bloat.
    """
    
    @classmethod
    def for_case(cls, state: CaseState, capabilities: CorpusCapabilities) -> ResearchContext:
        """Projects the entire case for initial issue hypothesis generation."""
        # Project facts concisely:
        facts = [
            {"fact_key": f.question, "status": f.status, "proposition": f.proposition or "Unknown"} 
            for f in getattr(state, "missing_facts", [])
        ]
        
        # In a real impl, we'd pull from state.issues if available. 
        # For now, just project the basic intake.
        active_issues = []
        answered_questions = []
        
        return ResearchContext(
            case_id=state.case_id,
            jurisdiction=state.jurisdiction if hasattr(state, "jurisdiction") else "India",
            facts=facts,
            active_issues=active_issues,
            answered_questions=answered_questions,
            corpus_capabilities=capabilities
        )
        
    @classmethod
    def for_issue(cls, state: CaseState, issue: CandidateLegalIssue, capabilities: CorpusCapabilities) -> ResearchContext:
        """Projects the case specifically scoped for answering a single active issue."""
        # Same bounded logic but restricted to the issue's relevant fact IDs
        all_facts = getattr(state, "missing_facts", [])
        facts = []
        # Filter facts if needed, but for now we just return a concise set
        for f in all_facts:
            facts.append({"fact_key": f.question, "status": f.status, "proposition": f.proposition or "Unknown"})
            
        return ResearchContext(
            case_id=state.case_id,
            jurisdiction=state.jurisdiction if hasattr(state, "jurisdiction") else "India",
            facts=facts,
            active_issues=[{"issue_id": str(issue.issue_id), "label": issue.label}],
            answered_questions=[],
            corpus_capabilities=capabilities
        )

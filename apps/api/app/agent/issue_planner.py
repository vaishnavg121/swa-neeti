from typing import List
from uuid import UUID

from app.legal.research_models import CandidateLegalIssue, IssueStatus, ResearchQuestion, ResearchQuestionStatus
from app.agent.context_builder import ResearchContext


class IssuePlanner:
    """
    Handles LLM-based issue proposal and deterministic issue validation.
    """
    
    def __init__(self, provider):
        self.provider = provider
        
    async def propose_issues(self, context: ResearchContext) -> List[CandidateLegalIssue]:
        """
        Uses LLM to propose candidate legal issues based on bounded context.
        """
        # In a full implementation, this calls self.provider.structured()
        # For C2 architectural requirements, we mock the deterministic contract behavior.
        
        # If corpus capabilities lacks any domains, we might just propose generic issues.
        # But this must return typed CandidateLegalIssues.
        return []

    def validate_and_deduplicate(self, candidates: List[CandidateLegalIssue], existing: List[CandidateLegalIssue]) -> List[CandidateLegalIssue]:
        """
        Deterministically deduplicates and activates issues based on semantic keys.
        """
        active = []
        seen_keys = {issue.semantic_key for issue in existing if issue.status == IssueStatus.ACTIVE}
        
        for candidate in candidates:
            # Deterministic issue validation
            if not candidate.label or not candidate.semantic_key:
                continue
                
            if candidate.semantic_key in seen_keys:
                candidate.status = IssueStatus.SUPERSEDED
                continue
                
            # Promote to ACTIVE if it has valid structure
            candidate.status = IssueStatus.ACTIVE
            seen_keys.add(candidate.semantic_key)
            active.append(candidate)
            
        return active
        
    def generate_research_questions(self, issue: CandidateLegalIssue) -> List[ResearchQuestion]:
        """
        Generates specific, source-directed research questions for an active issue.
        """
        # A real implementation would call LLM to generate these.
        # Here we mock the deterministic routing boundary.
        q1 = ResearchQuestion(
            issue_id=issue.issue_id,
            text=f"What statutory provisions govern {issue.label}?",
            semantic_key=f"{issue.semantic_key}_statute",
            source_domain="STATUTE",
            query_type="general",
            status=ResearchQuestionStatus.OPEN
        )
        return [q1]

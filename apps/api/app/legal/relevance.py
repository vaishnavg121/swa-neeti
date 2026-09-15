from typing import List, Dict
from enum import Enum
from pydantic import BaseModel
from app.legal.candidates import StatuteCandidate
from app.legal.research_models import ResearchQuestion

class RelevanceScore(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    REJECT = "REJECT"
    UNKNOWN = "UNKNOWN"

class ValidatedStatuteAuthority(BaseModel):
    candidate: StatuteCandidate
    relevance: RelevanceScore
    why_relevant: str
    provenance: str

class RelevanceEvaluator:
    def __init__(self, provider, corpus):
        self.provider = provider
        self.corpus = corpus
        
    def validate_source(self, candidate: StatuteCandidate) -> bool:
        """
        Deterministically verifies the candidate exists in the authoritative corpus.
        """
        # Validate existence of the chunk in the corpus
        return self.corpus.get_chunk_provenance(candidate.chunk_id) is not None

    async def evaluate_applicability(self, question: ResearchQuestion, candidates: List[StatuteCandidate]) -> List[ValidatedStatuteAuthority]:
        """
        Evaluates the relevance of structurally valid candidates using the LLM provider.
        """
        validated = []
        for candidate in candidates:
            if not self.validate_source(candidate):
                continue
                
            # Here we would normally call the LLM provider to assess relevance.
            # For now, we mock a deterministic rule based on lexical/dense score heuristics.
            
            relevance = RelevanceScore.UNKNOWN
            why_relevant = "Evaluated against exact constraints."
            
            if getattr(candidate, "exact_reference_score", 0) > 0.8:
                relevance = RelevanceScore.HIGH
                why_relevant = "Exact reference match."
            elif candidate.rrf_score > 0.7:
                relevance = RelevanceScore.MEDIUM
            else:
                relevance = RelevanceScore.REJECT
                
            validated.append(
                ValidatedStatuteAuthority(
                    candidate=candidate,
                    relevance=relevance,
                    why_relevant=why_relevant,
                    provenance=f"query_score_{candidate.rrf_score}"
                )
            )
            
        return validated

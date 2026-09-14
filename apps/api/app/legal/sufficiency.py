from typing import List
from enum import Enum
from pydantic import BaseModel
from uuid import UUID

from app.legal.research_models import ResearchQuestion, ResearchQuestionStatus
from app.legal.corpus import CorpusCapabilities
from app.legal.models import DocumentType


class SufficiencyStatus(str, Enum):
    SUFFICIENT = "SUFFICIENT"
    PARTIAL = "PARTIAL"
    INSUFFICIENT = "INSUFFICIENT"
    CORPUS_COVERAGE_GAP = "CORPUS_COVERAGE_GAP"
    RESEARCH_FAILED = "RESEARCH_FAILED"


class ResearchSufficiencyResult(BaseModel):
    status: SufficiencyStatus
    reasons: List[str]


class ResearchSufficiencyService:
    def evaluate(
        self,
        questions: List[ResearchQuestion],
        corpus_capabilities: CorpusCapabilities
    ) -> ResearchSufficiencyResult:
        if not questions:
            return ResearchSufficiencyResult(status=SufficiencyStatus.SUFFICIENT, reasons=["No open research questions."])

        has_open = False
        has_gap = False
        has_failure = False
        reasons = []

        for q in questions:
            if q.status in (ResearchQuestionStatus.OPEN, ResearchQuestionStatus.SEARCHING, ResearchQuestionStatus.UNRESOLVED):
                has_open = True
            elif q.status == ResearchQuestionStatus.CORPUS_COVERAGE_GAP:
                has_gap = True
                reasons.append(f"Question '{q.text}' cannot be answered due to missing corpus coverage for domain '{q.source_domain}'.")
            elif q.status == ResearchQuestionStatus.NO_RELEVANT_AUTHORITY:
                # Need to check if it's a true gap or just insufficient
                if q.source_domain and q.source_domain not in corpus_capabilities.source_domains:
                    has_gap = True
                    q.status = ResearchQuestionStatus.CORPUS_COVERAGE_GAP
                    reasons.append(f"No authority found for '{q.text}' and required domain '{q.source_domain}' is absent from corpus.")
                else:
                    has_open = True
                    reasons.append(f"No relevant authority found for '{q.text}', despite corpus coverage.")
            elif q.status == ResearchQuestionStatus.PROVIDER_FAILURE:
                has_failure = True
                reasons.append(f"Retrieval provider failed for question '{q.text}'.")

        if has_failure:
            return ResearchSufficiencyResult(status=SufficiencyStatus.RESEARCH_FAILED, reasons=reasons)
        if has_gap and not has_open:
            return ResearchSufficiencyResult(status=SufficiencyStatus.CORPUS_COVERAGE_GAP, reasons=reasons)
        if has_open:
            return ResearchSufficiencyResult(status=SufficiencyStatus.INSUFFICIENT, reasons=reasons)

        return ResearchSufficiencyResult(
            status=SufficiencyStatus.SUFFICIENT,
            reasons=["All research questions have been addressed or answered."]
        )

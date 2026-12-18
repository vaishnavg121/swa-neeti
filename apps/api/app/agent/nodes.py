from contextvars import ContextVar
from uuid import UUID

from pydantic import BaseModel, Field

from app.agent.prompts import case_intake, issue_spotting, missing_facts
from app.domain.models import CaseEvent, EvidenceItem, LegalIssue, MaterialFact, MissingFact, Party
from app.providers.base import LLMProvider


class IntakeExtraction(BaseModel):
    case_title: str | None = None
    case_summary: str
    parties: list[Party] = Field(default_factory=list)
    events: list[CaseEvent] = Field(default_factory=list)
    established_facts: list[MaterialFact] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class MissingFactsOutput(BaseModel):
    missing_facts: list[MissingFact] = Field(default_factory=list)


class SpottedIssue(LegalIssue):
    # Keyword queries for the statute and judgment search, written with the issue so research
    # can start without a separate planning call. Kept off ``LegalIssue`` (the API model).
    search_queries: list[str] = Field(default_factory=list)


class IssueSpottingOutput(BaseModel):
    legal_issues: list[SpottedIssue] = Field(default_factory=list)


# Text of the documents the user uploaded for the case being analysed. Set per analysis run or
# follow-up (contextvars are task-local), read by the prompts that weigh documents.
CASE_DOCUMENTS: ContextVar[str] = ContextVar("case_documents", default="")

_DOCUMENT_BUDGET = 6000


def case_documents_text(evidence_repository: object | None, case_id: UUID, budget: int = _DOCUMENT_BUDGET) -> str:
    """Quoted text of the case's uploaded documents, bounded so prompts stay small."""
    if evidence_repository is None:
        return ""
    try:
        documents = {doc.document_id: doc.original_filename for doc in evidence_repository.list_documents(case_id)}
        if not documents:
            return ""
        chunks = sorted((c for c in evidence_repository.list_chunks(case_id) if c.document_id in documents), key=lambda c: (str(c.document_id), c.sequence))
    except Exception:  # noqa: BLE001 - documents are optional context, never a reason to fail
        return ""
    parts: list[str] = []
    used = 0
    current = None
    for chunk in chunks:
        if chunk.document_id != current:
            current = chunk.document_id
            header = f"\n[Document: {documents[current]}]\n"
            parts.append(header)
            used += len(header)
        text = chunk.exact_text.replace("\r\n", "\n").strip()
        if used + len(text) > budget:
            parts.append(text[: max(0, budget - used)] + " [...]")
            break
        parts.append(text + "\n")
        used += len(text) + 1
    return "".join(parts).strip()


def documents_section(title: str = "UPLOADED DOCUMENTS") -> str:
    text = CASE_DOCUMENTS.get()
    if not text:
        return ""
    return f"\n\n{title} (exact text supplied by the user; it shows what the document says, not that it is true):\n{text}"


def case_prompt(raw_intake: str) -> str:
    return f"CASE DESCRIPTION:\n{raw_intake}{documents_section()}"


async def run_case_intake(provider: LLMProvider, raw_intake: str) -> IntakeExtraction:
    # Intake records the user's own account only; document content is linked to facts later
    # and must never be relabelled as something the user said.
    return await provider.structured(system_prompt=case_intake.SYSTEM_PROMPT, user_prompt=f"CASE DESCRIPTION:\n{raw_intake}", schema=IntakeExtraction)


async def run_missing_fact_analysis(provider: LLMProvider, raw_intake: str) -> MissingFactsOutput:
    return await provider.structured(system_prompt=missing_facts.SYSTEM_PROMPT, user_prompt=case_prompt(raw_intake), schema=MissingFactsOutput)


async def run_issue_spotting(provider: LLMProvider, raw_intake: str) -> IssueSpottingOutput:
    return await provider.structured(system_prompt=issue_spotting.SYSTEM_PROMPT, user_prompt=case_prompt(raw_intake), schema=IssueSpottingOutput)


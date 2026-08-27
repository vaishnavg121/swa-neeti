from pydantic import BaseModel, Field

from app.agent.prompts import case_intake, issue_spotting, missing_facts
from app.domain.models import CaseEvent, EvidenceItem, LegalIssue, MaterialFact, MissingFact, Party
from app.providers.base import LLMProvider


class IntakeExtraction(BaseModel):
    case_summary: str
    parties: list[Party] = Field(default_factory=list)
    events: list[CaseEvent] = Field(default_factory=list)
    established_facts: list[MaterialFact] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class MissingFactsOutput(BaseModel):
    missing_facts: list[MissingFact] = Field(default_factory=list)


class IssueSpottingOutput(BaseModel):
    legal_issues: list[LegalIssue] = Field(default_factory=list)


def case_prompt(raw_intake: str) -> str:
    return f"CASE DESCRIPTION:\n{raw_intake}"


async def run_case_intake(provider: LLMProvider, raw_intake: str) -> IntakeExtraction:
    return await provider.structured(system_prompt=case_intake.SYSTEM_PROMPT, user_prompt=case_prompt(raw_intake), schema=IntakeExtraction)


async def run_missing_fact_analysis(provider: LLMProvider, raw_intake: str) -> MissingFactsOutput:
    return await provider.structured(system_prompt=missing_facts.SYSTEM_PROMPT, user_prompt=case_prompt(raw_intake), schema=MissingFactsOutput)


async def run_issue_spotting(provider: LLMProvider, raw_intake: str) -> IssueSpottingOutput:
    return await provider.structured(system_prompt=issue_spotting.SYSTEM_PROMPT, user_prompt=case_prompt(raw_intake), schema=IssueSpottingOutput)


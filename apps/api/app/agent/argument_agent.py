from uuid import UUID
from typing import List, Optional
from pydantic import BaseModel, Field
from app.legal.reasoning_models import LegalArgument, ArgumentType, ArgumentStatus
from app.agent.argument_context import ArgumentContext
from app.legal.argument_validator import ArgumentValidator, ArgumentStatusResolver

class CandidateArgumentProposal(BaseModel):
    side: str
    argument_type: ArgumentType
    title: str
    conclusion: str
    rationale: str
    premise_fact_ids: List[UUID] = Field(default_factory=list)
    premise_requirement_ids: List[UUID] = Field(default_factory=list)
    legal_proposition_ids: List[UUID] = Field(default_factory=list)
    authority_ids: List[UUID] = Field(default_factory=list)
    conditional_fact_ids: List[UUID] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    
class PrimaryArgumentBuilder:
    @classmethod
    def generate(cls, context: ArgumentContext) -> List[LegalArgument]:
        # This would normally call an LLM with the context, asking it to yield CandidateArgumentProposal.
        # We enforce deterministic mappings here directly to represent the bounds.
        arguments = []
        # Return empty list in standard deterministic mode since the real generator uses an LLM wrapper.
        return arguments

class CounterArgumentBuilder:
    @classmethod
    def generate(cls, primary_arg: LegalArgument, context: ArgumentContext) -> List[LegalArgument]:
        return []

class RebuttalBuilder:
    @classmethod
    def generate(cls, primary_arg: LegalArgument, counter_arg: LegalArgument, context: ArgumentContext) -> List[LegalArgument]:
        return []

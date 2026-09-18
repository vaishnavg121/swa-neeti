from typing import TypeVar, Type, Any
from pydantic import BaseModel
from app.providers.base import LLMProvider
from app.agent.routing.router import ModelRouter
from app.agent.routing.models import ModelRole, StructuredOutputMode, FailureType
from app.agent.routing.provider import ProviderException

T = TypeVar("T", bound=BaseModel)

class RoleRoutedProvider(LLMProvider):
    def __init__(self, router: ModelRouter, default_role: ModelRole = ModelRole.PRELIMINARY_SYNTHESIS):
        self.router = router
        self.default_role = default_role

    async def structured(self, *, system_prompt: str, user_prompt: str, schema: Type[T]) -> T:
        prompt = f"{system_prompt}\n\n{user_prompt}"
        
        # Try to infer role from schema name or use default
        role = self.default_role
        schema_name = schema.__name__.lower()
        if "intake" in schema_name:
            role = ModelRole.ISSUE_SPOTTING
        elif "missing" in schema_name or "followup" in schema_name:
            role = ModelRole.FACT_EXTRACTION
        elif "issue" in schema_name or "analysis" in schema_name:
            role = ModelRole.PRELIMINARY_SYNTHESIS
        elif "rebuttal" in schema_name:
            role = ModelRole.REBUTTAL_GENERATION
        elif "requirement" in schema_name:
            role = ModelRole.REQUIREMENT_EXTRACTION
        elif "statute" in schema_name:
            role = ModelRole.STATUTE_RELEVANCE
        elif "precedent" in schema_name:
            role = ModelRole.PRECEDENT_RELEVANCE
        elif "proposition" in schema_name and "evidence" in schema_name:
            role = ModelRole.EVIDENCE_PROPOSITION_EXTRACTION
        elif "proposition" in schema_name:
            role = ModelRole.LEGAL_PROPOSITION_EXTRACTION
        elif "relation" in schema_name:
            role = ModelRole.EVIDENCE_RELATION_CLASSIFICATION
        elif "fact" in schema_name or "reconciliation" in schema_name:
            role = ModelRole.FACTUAL_RECONCILIATION
        elif "argument" in schema_name and "counter" in schema_name:
            role = ModelRole.COUNTERARGUMENT_GENERATION
        elif "argument" in schema_name:
            role = ModelRole.PRIMARY_ARGUMENT_GENERATION
        elif "rebuttal" in schema_name:
            role = ModelRole.REBUTTAL_GENERATION
            
        parsed, record = await self.router.execute_structured(role, prompt, schema)
        if parsed is None:
            raise ProviderException(FailureType.UNAVAILABLE, 'All model routing fallbacks exhausted.')
        return parsed
        

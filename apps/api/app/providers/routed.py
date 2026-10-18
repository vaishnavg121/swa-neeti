from typing import TypeVar, Type, Any, Optional
from pydantic import BaseModel
from app.providers.base import LLMProvider
from app.agent.routing.router import ModelRouter
from app.agent.routing.models import ModelRole, StructuredOutputMode, FailureType
from app.agent.routing.provider import ProviderException
from uuid import UUID

T = TypeVar("T", bound=BaseModel)

class RoleRoutedProvider(LLMProvider):
    def __init__(self, router: ModelRouter, default_role: ModelRole = ModelRole.PRELIMINARY_SYNTHESIS):
        self.router = router
        self.default_role = default_role
        self._analysis_run_id: Optional[UUID] = None

    def set_analysis_run_id(self, run_id: Optional[UUID]) -> None:
        self._analysis_run_id = run_id

    async def structured(self, *, system_prompt: str, user_prompt: str, schema: Type[T]) -> T:
        prompt = f"{system_prompt}\n\n{user_prompt}"
        
        # Try to infer role from schema name or use default
        role = self.default_role
        schema_name = schema.__name__.lower()
        if "intake" in schema_name:
            role = ModelRole.FACT_EXTRACTION
        elif "missing" in schema_name:
            role = ModelRole.FACT_EXTRACTION
        elif "spotting" in schema_name:
            role = ModelRole.ISSUE_SPOTTING
        elif "synthesis" in schema_name:
            role = ModelRole.PRELIMINARY_SYNTHESIS
        elif "plan" in schema_name or "requirement" in schema_name:
            role = ModelRole.REQUIREMENT_EXTRACTION
        elif "statute" in schema_name or "query" in schema_name or "queries" in schema_name:
            role = ModelRole.STATUTE_RELEVANCE
        elif "precedent" in schema_name:
            role = ModelRole.PRECEDENT_RELEVANCE
        elif "proposition" in schema_name and "evidence" in schema_name:
            role = ModelRole.EVIDENCE_PROPOSITION_EXTRACTION
        elif "proposition" in schema_name:
            role = ModelRole.LEGAL_PROPOSITION_EXTRACTION
        elif "relation" in schema_name:
            role = ModelRole.EVIDENCE_RELATION_CLASSIFICATION
        elif "sufficiency" in schema_name or "reconciliation" in schema_name:
            role = ModelRole.FACTUAL_RECONCILIATION
        elif "argument" in schema_name and "counter" in schema_name:
            role = ModelRole.COUNTERARGUMENT_GENERATION
        elif "argument" in schema_name or "analysis" in schema_name:
            role = ModelRole.PRIMARY_ARGUMENT_GENERATION
        elif "rebuttal" in schema_name:
            role = ModelRole.REBUTTAL_GENERATION
        elif "followup" in schema_name or "answer" in schema_name:
            role = ModelRole.FACT_EXTRACTION
            
        parsed, record = await self.router.execute_structured(role, prompt, schema, analysis_run_id=self._analysis_run_id)
        if parsed is None:
            err_msg = record.failure_reason or 'All model routing fallbacks exhausted.'
            raise ProviderException(FailureType.UNAVAILABLE, err_msg)
        return parsed

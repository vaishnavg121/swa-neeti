from typing import TypeVar, Type, Optional
from uuid import UUID

from pydantic import BaseModel

from app.providers.base import LLMProvider
from app.agent.routing.router import ModelRouter, bind_call_sink
from app.agent.routing.models import ModelRole, FailureType
from app.agent.routing.provider import ProviderException

T = TypeVar("T", bound=BaseModel)

# Explicit schema -> role routing. Inference from schema names is kept only as a fallback
# for callers that do not pass a role.
_SCHEMA_ROLES = {
    "IntakeExtraction": ModelRole.FACT_EXTRACTION,
    "MissingFactsOutput": ModelRole.FACT_EXTRACTION,
    "IssueSpottingOutput": ModelRole.ISSUE_SPOTTING,
    "ResearchPlan": ModelRole.REQUIREMENT_EXTRACTION,
    "SearchQueries": ModelRole.STATUTE_RELEVANCE,
    "IssueAnalysis": ModelRole.PRIMARY_ARGUMENT_GENERATION,
    "ResearchSufficiency": ModelRole.FACTUAL_RECONCILIATION,
    "PreliminarySynthesisOutput": ModelRole.PRELIMINARY_SYNTHESIS,
    "FollowUpAnswerOutput": ModelRole.FOLLOW_UP_RESPONSE,
}


def infer_role(schema: type, default: ModelRole) -> ModelRole:
    if schema.__name__ in _SCHEMA_ROLES:
        return _SCHEMA_ROLES[schema.__name__]
    name = schema.__name__.lower()
    if "intake" in name or "missing" in name:
        return ModelRole.FACT_EXTRACTION
    if "spotting" in name:
        return ModelRole.ISSUE_SPOTTING
    if "synthesis" in name:
        return ModelRole.PRELIMINARY_SYNTHESIS
    if "followup" in name or "answer" in name:
        return ModelRole.FOLLOW_UP_RESPONSE
    if "plan" in name or "requirement" in name:
        return ModelRole.REQUIREMENT_EXTRACTION
    if "statute" in name or "query" in name or "queries" in name:
        return ModelRole.STATUTE_RELEVANCE
    if "precedent" in name:
        return ModelRole.PRECEDENT_RELEVANCE
    if "proposition" in name and "evidence" in name:
        return ModelRole.EVIDENCE_PROPOSITION_EXTRACTION
    if "proposition" in name:
        return ModelRole.LEGAL_PROPOSITION_EXTRACTION
    if "relation" in name:
        return ModelRole.EVIDENCE_RELATION_CLASSIFICATION
    if "sufficiency" in name or "reconciliation" in name:
        return ModelRole.FACTUAL_RECONCILIATION
    if "argument" in name and "counter" in name:
        return ModelRole.COUNTERARGUMENT_GENERATION
    if "rebuttal" in name:
        return ModelRole.REBUTTAL_GENERATION
    if "argument" in name or "analysis" in name:
        return ModelRole.PRIMARY_ARGUMENT_GENERATION
    return default


class RoleRoutedProvider(LLMProvider):
    def __init__(self, router: ModelRouter, default_role: ModelRole = ModelRole.PRELIMINARY_SYNTHESIS):
        self.router = router
        self.default_role = default_role
        self._analysis_run_id: Optional[UUID] = None

    def set_analysis_run_id(self, run_id: Optional[UUID]) -> None:
        # Retained for compatibility; per-task run ids are bound with bind_call_sink.
        self._analysis_run_id = run_id

    async def structured(self, *, system_prompt: str, user_prompt: str, schema: Type[T], role: ModelRole | None = None) -> T:
        resolved = role or infer_role(schema, self.default_role)
        if resolved not in self.router.policies:
            resolved = self.default_role
        parsed, record = await self.router.execute_structured(resolved, user_prompt, schema, analysis_run_id=self._analysis_run_id, system_prompt=system_prompt)
        if parsed is None:
            failure = FailureType(record.failure_type) if record.failure_type in FailureType._value2member_map_ else FailureType.UNAVAILABLE
            raise ProviderException(failure, record.failure_reason or "All model routing fallbacks exhausted.")
        return parsed


__all__ = ["RoleRoutedProvider", "bind_call_sink", "infer_role"]

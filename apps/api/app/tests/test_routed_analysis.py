import pytest
import asyncio
from uuid import uuid4
from app.agent.routing.router import ModelRouter
from app.agent.routing.models import ModelRole, ModelProfile, RoleModelPolicy, StructuredOutputMode, CostClass
from app.providers.routed import RoleRoutedProvider
from app.agent.routing.adapters import NvidiaProvider
from app.agent.graph import execute_analysis
from app.domain.models import CaseState
from app.agent.nodes import IntakeExtraction, MissingFactsOutput

class MockRoutedProvider(NvidiaProvider):
    def __init__(self):
        super().__init__("mock_key")
        self.mock_responses = {
            "IntakeExtraction": {
                "case_summary": "Mock summary", "established_facts": [{"id": "123e4567-e89b-12d3-a456-426614174000", "statement": "Mock fact", "source_text": "Mock fact source"}],
                "parties": []
            },
            "MissingFactsOutput": {
                "is_complete": True,
                "missing_facts": []
            },
            "IssueSpottingOutput": {
                "issues": []
            },
            "PreliminaryAssessment": {
                "summary": "Mock summary",
                "supporting_points": [],
                "weakening_points": [],
                "relevant_law": [],
                "relevant_precedent": [],
                "research_gaps": [],
                "confidence_score": 8,
                "needs_clarification": False,
                "clarification_questions": []
            }
        }
        
    async def generate_structured(self, profile, prompt, schema):
        from app.agent.routing.models import ProviderResponse
        import json
        data = self.mock_responses.get(schema.__name__, {})
        return ProviderResponse(
            raw_content=json.dumps(data),
            structured_data=data,
            latency_ms=10,
            attempt_count=1,
            provider_id="mock",
            model_id="mock_model"
        )

@pytest.mark.asyncio
async def test_routed_analysis_contract():
    mock_provider = MockRoutedProvider()
    providers = {"nvidia": mock_provider}
    profiles = {
        "mock_model": ModelProfile(
            profile_id="mock_model", provider="nvidia", model_id="mock_model",
            structured_output_mode=StructuredOutputMode.JSON_OBJECT, cost_class=CostClass.FREE, enabled=True
        )
    }
    policies = {
        role: RoleModelPolicy(role=role, primary_profile_id="mock_model", fallback_profile_ids=[])
        for role in ModelRole
    }
    router = ModelRouter(providers=providers, profiles=profiles, policies=policies)
    routed_provider = RoleRoutedProvider(router=router)

    state = CaseState(
        case_id=uuid4(),
        case_revision=1,
        raw_intake="Test intake",
        status="analyzing",
        research_status="incomplete",
        created_at="2026-09-18T00:00:00Z",
        updated_at="2026-09-18T00:00:00Z"
    )
    
    events = []
    async for event in execute_analysis(state, routed_provider):
        events.append(event)
        
    assert len(state.established_facts) == 1
    assert state.established_facts[0].statement == "Mock fact"
    
    # Verify ModelCallRecord was generated
    assert len(router.call_records) > 0
    record = router.call_records[0]
    assert record.status == "SUCCESS"
    assert record.role == ModelRole.FACT_EXTRACTION  # Intake extraction routes to FACT_EXTRACTION
    
    # ModelCallRecord MUST NOT contain structured_data
    assert not hasattr(record, "structured_data")


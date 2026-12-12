import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.domain.models import FactStatus
from app.providers.base import LLMProviderError
from app.providers.deterministic import DeterministicProvider
from app.repositories.cases import InMemoryCaseRepository
from app.schemas.cases import CreateCaseRequest
from app.schemas.events import StreamEventType
from app.services.cases import CaseService
from app.main import app
from app.api.routes import get_case_service


SAMPLE = "I transferred Rs 3 lakh to my friend after he said he would return it in three months. It has been eight months and he refuses. I have bank transfer records and WhatsApp messages."


@pytest.mark.asyncio
async def test_intake_is_structured_and_attributable() -> None:
    service = CaseService(InMemoryCaseRepository(), DeterministicProvider())
    case = await service.create(SAMPLE)
    result = await service.analyze(case.case_id)
    assert result.established_facts
    assert all(fact.source_text for fact in result.established_facts)
    assert result.evidence


@pytest.mark.asyncio
async def test_missing_facts_are_not_established_facts() -> None:
    service = CaseService(InMemoryCaseRepository(), DeterministicProvider())
    case = await service.create("I gave money to a friend and they have not paid it back.")
    result = await service.analyze(case.case_id)
    assert result.missing_facts
    assert all(item.status == FactStatus.MISSING for item in result.missing_facts)
    assert not any("What city" in fact.statement for fact in result.established_facts)


@pytest.mark.asyncio
async def test_issues_always_remain_preliminary() -> None:
    service = CaseService(InMemoryCaseRepository(), DeterministicProvider())
    case = await service.create(SAMPLE)
    result = await service.analyze(case.case_id)
    assert result.legal_issues
    assert all(issue.preliminary and issue.requires_authoritative_research for issue in result.legal_issues)


@pytest.mark.asyncio
async def test_stream_sequence_is_valid_and_reaches_terminal_state() -> None:
    service = CaseService(InMemoryCaseRepository(), DeterministicProvider())
    case = await service.create(SAMPLE)
    events = [event async for event in service.analyze_stream(case.case_id)]
    types = [event.type for event in events]
    assert types[0] == StreamEventType.CASE_CREATED
    assert StreamEventType.FACTS_EXTRACTED in types
    assert types[-1] == StreamEventType.ANALYSIS_COMPLETED
    assert (await service.get(case.case_id)).status.value in {"analyzed", "needs_clarification"}


@pytest.mark.asyncio
async def test_provider_failure_is_controlled() -> None:
    class BrokenProvider:
        async def structured(self, **_: object) -> object:
            raise LLMProviderError("unavailable")
    service = CaseService(InMemoryCaseRepository(), BrokenProvider())  # type: ignore[arg-type]
    case = await service.create(SAMPLE)
    events = [event async for event in service.analyze_stream(case.case_id)]
    assert events[-1].type == StreamEventType.ERROR
    assert (await service.get(case.case_id)).status.value == "failed"


def test_empty_case_input_is_rejected() -> None:
    with pytest.raises(ValidationError):
        CreateCaseRequest(intake="  ")


def test_http_sse_endpoint_emits_terminal_event() -> None:
    service = CaseService(InMemoryCaseRepository(), DeterministicProvider())
    app.dependency_overrides[get_case_service] = lambda: service
    client = TestClient(app)
    created = client.post("/api/cases", json={"intake": SAMPLE})
    assert created.status_code == 201
    with client.stream("POST", f"/api/cases/{created.json()['case_id']}/analyze/stream") as response:
        body = "".join(response.iter_text())
    assert response.status_code == 200
    assert "event: facts_extracted" in body
    assert "event: analysis_completed" in body
    app.dependency_overrides.clear()

def _preflight(origin: str):
    return TestClient(app).options(
        "/api/cases",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Content-Type"},
    )


def test_cors_preflight_allows_local_frontend_origins() -> None:
    for origin in ("http://localhost:3000", "http://127.0.0.1:3001"):
        response = _preflight(origin)
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == origin


def test_cors_preflight_rejects_untrusted_origin() -> None:
    response = _preflight("https://evil.example.com")
    assert response.headers.get("access-control-allow-origin") is None

import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_case_service
from app.main import app
from app.providers.deterministic import DeterministicProvider
from app.repositories.cases import InMemoryCaseRepository
from app.services.cases import CaseService

SAMPLE = "I gave money to a friend and they have not paid it back. I have WhatsApp messages about it."


async def _analyze(service: CaseService) -> str:
    case = await service.create(SAMPLE)
    await service.analyze(case.case_id)
    return str(case.case_id)


@pytest.fixture()
def client() -> TestClient:
    service = CaseService(InMemoryCaseRepository(), DeterministicProvider())
    app.dependency_overrides[get_case_service] = lambda: service
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
async def analyzed_case_id(client: TestClient) -> str:  # noqa: ARG001 - client wires the override
    service: CaseService = app.dependency_overrides[get_case_service]()
    return await _analyze(service)


def test_clarification_answer_is_bound_to_question_id(client: TestClient, analyzed_case_id: str) -> None:
    case = client.get(f"/api/cases/{analyzed_case_id}").json()["case"]
    question = case["missing_facts"][0]

    response = client.post(
        f"/api/cases/{analyzed_case_id}/clarify",
        json={"question_id": question["id"], "answer": "The transfer happened in March 2024 in Hyderabad."},
    )
    assert response.status_code == 200
    updated = response.json()["case"]

    records = [item for item in updated["clarifications"] if item["question_id"] == question["id"]]
    assert len(records) == 1
    assert records[0]["source_type"] == "user_clarification"
    assert records[0]["question"] == question["question"]
    assert records[0]["answered_at"]

    assert all(item["id"] != question["id"] for item in updated["missing_facts"])
    assert any("Clarification provided by the user" in updated["raw_intake"] for _ in [0])
    assert updated["analysis_stale"] is True
    assert any("user clarification" in fact["statement"].lower() for fact in updated["established_facts"])


def test_clarification_rejects_unknown_question_id(client: TestClient, analyzed_case_id: str) -> None:
    response = client.post(
        f"/api/cases/{analyzed_case_id}/clarify",
        json={"question_id": "does-not-exist", "answer": "Some answer"},
    )
    assert response.status_code == 404


def test_clarification_requires_analysis_first(client: TestClient) -> None:
    created = client.post("/api/cases", json={"intake": SAMPLE})
    case_id = created.json()["case_id"]
    response = client.post(
        f"/api/cases/{case_id}/clarify",
        json={"question_id": "missing-date", "answer": "March 2024"},
    )
    assert response.status_code == 409


def test_clarification_rejects_empty_answer(client: TestClient, analyzed_case_id: str) -> None:
    case = client.get(f"/api/cases/{analyzed_case_id}").json()["case"]
    question = case["missing_facts"][0]
    response = client.post(
        f"/api/cases/{analyzed_case_id}/clarify",
        json={"question_id": question["id"], "answer": "   "},
    )
    assert response.status_code == 422


def test_followup_returns_grounded_exchange(client: TestClient, analyzed_case_id: str) -> None:
    response = client.post(
        f"/api/cases/{analyzed_case_id}/followup",
        json={"question": "What information is still missing for this case?"},
    )
    assert response.status_code == 200
    updated = response.json()["case"]
    assert len(updated["follow_ups"]) == 1
    exchange = updated["follow_ups"][0]
    assert exchange["question"] == "What information is still missing for this case?"
    assert exchange["answer"].strip()
    assert exchange["id"].startswith("followup-")
    # Authority IDs must only reference authorities actually present in the case.
    authority_ids = {item["id"] for item in updated["retrieved_authorities"]}
    assert all(item in authority_ids or not item for item in exchange["authority_ids"])


def test_followup_requires_analysis_first(client: TestClient) -> None:
    created = client.post("/api/cases", json={"intake": SAMPLE})
    case_id = created.json()["case_id"]
    response = client.post(f"/api/cases/{case_id}/followup", json={"question": "Is this a contract?"})
    assert response.status_code == 409

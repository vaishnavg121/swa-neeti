import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.cases import CreateCaseRequest

client = TestClient(app)

def test_api_contract_create_case_and_get():
    # Create
    resp = client.post("/api/cases", json={"intake": "This is a long enough test contract case intake text", "jurisdiction": "IN"})
    assert resp.status_code == 201
    data = resp.json()
    assert "case_id" in data
    case_id = data["case_id"]
    
    # Get Case (One Case GET Contract)
    resp = client.get(f"/api/cases/{case_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert "case" in data
    assert "raw_intake" in data["case"]
    assert "This is a long enough test contract case intake text" in data["case"]["raw_intake"]
    # Verify no raw unbounded SSE history or large DB arrays
    assert "raw_sse_history" not in data
    assert "analysis_runs" not in data

def test_api_contract_error_envelope():
    # 404 Not Found
    resp = client.get(f"/api/cases/{uuid4()}")
    assert resp.status_code == 404
    assert "detail" in resp.json()

    # 422 Unprocessable Entity
    resp = client.post("/api/cases", json={"invalid": "payload"})
    assert resp.status_code == 422
    assert "detail" in resp.json()

def test_api_contract_enum_serialization():
    # Verify enums are serialized as strings
    resp = client.post("/api/cases", json={"intake": "This is another test enums intake string text", "jurisdiction": "IN"})
    case_id = resp.json()["case_id"]
    
    resp = client.get(f"/api/cases/{case_id}")
    case = resp.json()["case"]
    assert isinstance(case["status"], str)  # Should be string, not int or object
    assert case["status"] in ["analyzing", "analyzed", "new", "draft", "failed", "pending"]


import pytest
from httpx import AsyncClient, ASGITransport
import os
import shutil
import tempfile
from app.main import app
from app.core.config import get_settings

@pytest.fixture(autouse=True)
def setup_teardown(monkeypatch):
    temp_dir = tempfile.mkdtemp()
    monkeypatch.setenv("SWANEETI_DATA_DIR", temp_dir)
    # mock config for testing
    settings = get_settings()
    from pathlib import Path
    settings.swaneeti_data_dir = Path(temp_dir)
    
    from app.providers.deterministic import DeterministicProvider
    from app.api.routes import get_case_service
    from app.services.cases_v2 import CaseApplicationService
    from app.domain.repositories_v2 import SqliteCanonicalCaseRepository
    from app.domain.db_v2 import get_v2_connection, apply_migrations

    def mock_get_case_service():
        conn = get_v2_connection()
        apply_migrations(conn)
        repo = SqliteCanonicalCaseRepository(conn)
        return CaseApplicationService(repo, DeterministicProvider(), None, None, None, None, None)

    app.dependency_overrides[get_case_service] = mock_get_case_service
    
    yield
    
    app.dependency_overrides.clear()
    shutil.rmtree(temp_dir, ignore_errors=True)

@pytest.mark.asyncio
async def test_case_creation_and_listing():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Create case
        response = await ac.post("/api/cases", json={"intake": "This is a test case with a lot of details about a property dispute in Delhi."})
        assert response.status_code == 201
        data = response.json()
        assert "case_id" in data
        case_id = data["case_id"]

        # List cases
        list_resp = await ac.get("/api/cases")
        assert list_resp.status_code == 200
        cases = list_resp.json()
        assert len(cases) == 1
        assert cases[0]["case_id"] == case_id
        assert cases[0]["status"].lower() == "draft"
        assert cases[0].get("title", "") == "New Case" or "property dispute" in cases[0].get("title", "")

        # Get case detail
        detail_resp = await ac.get(f"/api/cases/{case_id}")
        assert detail_resp.status_code == 200
        assert "property dispute" in detail_resp.json()["case"]["raw_intake"]
        assert detail_resp.json()["case"]["analysis_stale"] is False

@pytest.mark.asyncio
async def test_analysis_run_and_stale_tracking():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Create case
        create_resp = await ac.post("/api/cases", json={"intake": "Second test case for analysis."})
        case_id = create_resp.json()["case_id"]

        # Analysis now runs as a background job: the endpoint answers 202 immediately.
        analyze_resp = await ac.post(f"/api/cases/{case_id}/analyze")
        assert analyze_resp.status_code == 202
        assert analyze_resp.json()["case"]["status"].lower() in ("analyzing", "analyzed", "needs_clarification")

        import asyncio
        terminal = {"analyzed", "needs_clarification", "partial", "failed", "interrupted"}
        status = ""
        for _ in range(200):
            detail = (await ac.get(f"/api/cases/{case_id}")).json()
            status = detail["case"]["status"].lower()
            if status in terminal:
                break
            await asyncio.sleep(0.05)
        assert status in ("analyzed", "needs_clarification"), status
        assert detail["case"]["run"]["status"].lower() == "completed"

        list_resp = await ac.get("/api/cases")
        assert list_resp.json()[0]["status"].lower() == status

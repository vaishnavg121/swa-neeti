"""Sign-in, private cases, limits and account deletion, through the real HTTP API.

Runs on SQLite always, and on PostgreSQL too when SWANEETI_TEST_DATABASE_URL names an empty
test database (its ``swaneeti`` schema is dropped and created again).
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.core import auth
from app.core.config import Settings, get_settings
from app.domain.accounts import purge_expired
from app.domain.db_v2 import get_v2_connection
from app.runtime import get_runtime, reset_runtime
from app.services.analysis_jobs import reset_job_manager

TEST_DATABASE = os.environ.get("SWANEETI_TEST_DATABASE_URL", "")
ISSUER = "https://project.example/auth/v1"
KEY = ec.generate_private_key(ec.SECP256R1())
STORY = "I paid a security deposit of Rs 60,000 to my landlord in Pune. He refuses to return it after I vacated."


def token(user_id: str, key=KEY, **changes) -> str:
    claims = {"sub": user_id, "aud": "authenticated", "iss": ISSUER, "exp": int(time.time()) + 600, "email": f"{user_id[:6]}@example.com",
              "app_metadata": {"provider": "google", "providers": ["google"]}, "user_metadata": {"full_name": "Test Person"}, **changes}
    return jwt.encode(claims, key, algorithm="ES256")


def bearer(user_id: str, **changes) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(user_id, **changes)}"}


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=pytest.mark.skipif(not TEST_DATABASE, reason="no test database"))])
def api(request, monkeypatch, tmp_path):
    if request.param == "postgres":
        import psycopg
        with psycopg.connect(TEST_DATABASE, autocommit=True) as connection:
            connection.execute("DROP SCHEMA IF EXISTS swaneeti CASCADE")
        monkeypatch.setenv("DATABASE_URL", TEST_DATABASE)
    monkeypatch.setenv("SUPABASE_URL", "https://project.example")
    monkeypatch.setenv("SWANEETI_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SWANEETI_E2E_MODE", "deterministic")
    monkeypatch.setenv("LEGAL_EMBEDDING_PROFILE", "deterministic")
    monkeypatch.setenv("SWANEETI_CORPUS_PATH", str(tmp_path / "none.sqlite3"))
    monkeypatch.setattr(auth, "_keys", lambda issuer: SimpleNamespace(get_signing_key_from_jwt=lambda _: SimpleNamespace(key=KEY.public_key())))
    get_settings.cache_clear()
    reset_runtime()
    reset_job_manager()
    from app.main import app
    with TestClient(app) as client:
        yield client
    reset_runtime()
    reset_job_manager()
    get_settings.cache_clear()


def new_case(api, user: str) -> str:
    response = api.post("/api/cases", json={"intake": STORY}, headers=bearer(user))
    assert response.status_code == 201, response.text
    return response.json()["case_id"]


def upload(api, user: str, case_id: str, name="agreement.txt", content=b"The deposit of Rs 60,000 shall be refunded within one month. We agreed to this on 1 January."):
    return api.post(f"/api/cases/{case_id}/documents", content=content, headers={**bearer(user), "X-Filename": name, "Content-Type": "text/plain"})


def analyse(api, user: str, case_id: str):
    response = api.post(f"/api/cases/{case_id}/analyze/stream", headers=bearer(user))
    assert response.status_code == 200, response.text
    return api.get(f"/api/cases/{case_id}", headers=bearer(user)).json()["case"]


def private_requests(case_id: str, document_id: str) -> list[tuple[str, str, dict]]:
    base = f"/api/cases/{case_id}"
    answer = {"question_id": "q-1", "answer": "Yes, by bank transfer."}
    return [
        ("GET", base, {}), ("PATCH", base, {"json": {"title": "Taken over"}}), ("DELETE", base, {}),
        ("GET", f"{base}/retrieval", {}), ("GET", f"{base}/analysis/activity", {}), ("GET", f"{base}/analysis/events", {}), ("GET", f"{base}/analysis/diagnostics", {}),
        ("POST", f"{base}/analyze", {}), ("POST", f"{base}/analyze/stream", {}),
        ("POST", f"{base}/clarify", {"json": answer}), ("POST", f"{base}/clarify/batch", {"json": {"answers": [answer]}}),
        ("POST", f"{base}/followup", {"json": {"text": "What is the strongest argument?"}}),
        ("POST", f"{base}/followup", {"json": {"text": "Correction: it was Rs 1.", "intent": "correct_fact"}}),
        ("POST", f"{base}/followup", {"json": {"text": "What if I had no agreement?", "intent": "hypothetical"}}),
        ("POST", f"{base}/documents", {"content": b"A planted document that says something.", "headers": {"X-Filename": "x.txt", "Content-Type": "text/plain"}}),
        ("GET", f"{base}/documents", {}), ("GET", f"{base}/documents/{document_id}/source", {}), ("GET", f"{base}/documents/{document_id}/file", {}), ("DELETE", f"{base}/documents/{document_id}", {}),
        ("GET", f"{base}/evidence", {}), ("GET", f"{base}/reasoning-graph", {}), ("GET", f"{base}/issues/issue-1/support", {}), ("GET", f"{base}/issues/issue-1/graph", {}), ("GET", f"{base}/provenance/issue:issue-1", {}),
    ]


def test_every_case_route_is_covered_by_the_cross_user_test(api):
    covered = {(method, path.replace("CASE", "{case_id}").replace("DOC", "{document_id}").replace("issues/issue-1", "issues/{issue_id}").replace("provenance/issue:issue-1", "provenance/{node_id}"))
               for method, path, _ in private_requests("CASE", "DOC")}
    actual = {(method, path) for path, item in api.app.openapi()["paths"].items() if "{case_id}" in path for method in map(str.upper, item)}
    assert actual == covered


def test_another_person_cannot_reach_a_case_even_with_its_id(api):
    owner, other = str(uuid4()), str(uuid4())
    case_id = new_case(api, owner)
    document_id = upload(api, owner, case_id).json()["document_id"]
    analyse(api, owner, case_id)
    before = api.get(f"/api/cases/{case_id}", headers=bearer(owner)).json()
    new_case(api, other)

    for method, path, options in private_requests(case_id, document_id):
        headers = {**options.get("headers", {}), **bearer(other)}
        response = api.request(method, path, **{**options, "headers": headers})
        assert response.status_code == 404, (method, path, response.status_code, response.text[:200])
        assert "60,000" not in response.text
        unsigned = api.request(method, path, **options)
        assert unsigned.status_code == 401, (method, path)

    assert api.get(f"/api/cases/{case_id}", headers=bearer(owner)).json() == before
    assert len(api.get(f"/api/cases/{case_id}/documents", headers=bearer(owner)).json()["documents"]) == 1
    assert case_id not in api.get("/api/cases", headers=bearer(other)).text
    assert [item["case_id"] for item in api.get("/api/cases", headers=bearer(owner)).json()] == [case_id]


def test_a_document_of_one_case_cannot_be_read_through_another_case(api):
    owner, other = str(uuid4()), str(uuid4())
    document_id = upload(api, owner, new_case(api, owner)).json()["document_id"]
    own_case = new_case(api, other)
    for path in ("source", "file"):
        assert api.get(f"/api/cases/{own_case}/documents/{document_id}/{path}", headers=bearer(other)).status_code == 404
    assert api.delete(f"/api/cases/{own_case}/documents/{document_id}", headers=bearer(other)).status_code == 404


def test_retry_keys_are_private(api):
    first, second = str(uuid4()), str(uuid4())

    def make(user: str) -> str:
        return api.post("/api/cases", json={"intake": STORY}, headers={**bearer(user), "Idempotency-Key": "same-key"}).json()["case_id"]

    mine = make(first)
    assert make(first) == mine
    assert make(second) != mine


@pytest.mark.parametrize("change", [
    {"exp": int(time.time()) - 120}, {"aud": "anon"}, {"iss": "https://elsewhere.example/auth/v1"}, {"sub": "not-an-id"},
    {"key": ec.generate_private_key(ec.SECP256R1())},
], ids=["expired", "audience", "issuer", "subject", "signature"])
def test_invalid_tokens_are_refused(api, change):
    others = {name: value for name, value in change.items() if name != "sub"}
    assert api.get("/api/cases", headers=bearer(change.get("sub", str(uuid4())), **others)).status_code == 401


def test_unsigned_and_symmetric_tokens_are_refused(api):
    claims = {"sub": str(uuid4()), "aud": "authenticated", "iss": ISSUER, "exp": int(time.time()) + 600}
    for forged in (jwt.encode(claims, None, algorithm="none"), jwt.encode(claims, "x" * 40, algorithm="HS256")):
        assert api.get("/api/cases", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_only_enabled_sign_in_methods_work(api):
    user = str(uuid4())
    for metadata in ({"provider": "email", "providers": ["email"]}, {"provider": "phone", "providers": ["phone"]}, {}):
        assert api.get("/api/account", headers=bearer(user, app_metadata=metadata)).status_code == 403
    assert api.get("/api/account", headers=bearer(user, is_anonymous=True)).status_code == 403
    options = api.get("/api/sign-in-options").json()
    assert options["required"] and options["google"] and not options["phone"]


def test_invitations_limit_who_can_use_a_preview(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "swaneeti_allowed_emails", "Friend@Example.com, ")
    assert api.get("/api/account", headers=bearer(str(uuid4()), email="stranger@example.com")).json()["detail"]["error"] == "NOT_INVITED"
    assert api.get("/api/account", headers=bearer(str(uuid4()), email="friend@example.com")).status_code == 200


def test_daily_limits_count_finished_work_only(api, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "analyses_per_user_per_day", 1)
    monkeypatch.setattr(settings, "uploads_per_user_per_day", 1)
    monkeypatch.setattr(settings, "max_cases_per_user", 1)
    user = str(uuid4())
    case_id = new_case(api, user)
    refused = api.post("/api/cases", json={"intake": STORY}, headers=bearer(user))
    assert refused.status_code == 429 and refused.json()["detail"]["error"] == "LIMIT_REACHED"
    assert upload(api, user, case_id, content=b"").status_code == 422  # a refused file is not counted
    assert upload(api, user, case_id).status_code == 201
    assert upload(api, user, case_id, name="second.txt", content=b"Another document with enough text.").status_code == 429
    analyse(api, user, case_id)
    assert api.post(f"/api/cases/{case_id}/analyze/stream", headers=bearer(user)).status_code == 429
    assert {item["kind"]: item["used"] for item in api.get("/api/account", headers=bearer(user)).json()["usage"]} == {"analysis": 1, "upload": 1}


def test_shared_daily_capacity_counts_everyone(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "analyses_per_day", 1)
    first, second = str(uuid4()), str(uuid4())
    analyse(api, first, new_case(api, first))
    case_id = new_case(api, second)
    assert "capacity" in api.post(f"/api/cases/{case_id}/analyze/stream", headers=bearer(second)).json()["detail"]["message"]


def test_concurrent_analysis_reservations_cannot_exceed_shared_allowance(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "analyses_per_day", 1)
    users = [str(uuid4()), str(uuid4())]
    cases = [new_case(api, user) for user in users]
    barrier = Barrier(2, timeout=5)

    def start(user, case_id):
        barrier.wait()
        return api.post(f"/api/cases/{case_id}/analyze/stream", headers=bearer(user))

    with ThreadPoolExecutor(max_workers=2) as workers:
        first, second = list(workers.map(start, users, cases))
    assert sorted([first.status_code, second.status_code]) == [200, 429]
    refused = first if first.status_code == 429 else second
    assert "free research capacity" in refused.json()["detail"]["message"]


def test_duplicate_analysis_start_replays_terminal_result_without_charging_again(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "analyses_per_user_per_day", 1)
    user = str(uuid4())
    case_id = new_case(api, user)
    url = f"/api/cases/{case_id}/analyze/stream"
    headers = {**bearer(user), "Idempotency-Key": f"analysis-start:{case_id}:first:1"}

    first = api.post(url, headers=headers)
    replay = api.post(url, headers=headers)
    assert first.status_code == replay.status_code == 200
    assert "event: analysis_completed" in first.text
    assert replay.text == first.text
    assert api.get("/api/account", headers=bearer(user)).json()["usage"] == [
        {"kind": "analysis", "limit": 1, "used": 1}
    ]


def test_failed_run_insert_releases_the_analysis_allowance(api, monkeypatch):
    from app.domain.repositories_v2 import SqliteCanonicalCaseRepository

    monkeypatch.setattr(get_settings(), "analyses_per_user_per_day", 1)
    monkeypatch.setattr(get_settings(), "analyses_per_day", 1)
    user = str(uuid4())
    case_id = new_case(api, user)

    def fail_insert(*args, **kwargs):
        raise RuntimeError("Injected failure after the usage reservation")

    with monkeypatch.context() as patch:
        patch.setattr(SqliteCanonicalCaseRepository, "begin_analysis_run", fail_insert)
        with pytest.raises(RuntimeError, match="Injected failure"):
            api.post(f"/api/cases/{case_id}/analyze", headers=bearer(user))
    assert api.get("/api/account", headers=bearer(user)).json()["usage"][0]["used"] == 0
    assert analyse(api, user, case_id)["run"]["status"] in ("COMPLETED", "PARTIAL")


def test_uploads_are_limited_and_checked(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    user = str(uuid4())
    case_id = new_case(api, user)
    assert upload(api, user, case_id, content=b"x" * (1024 * 1024 + 1)).status_code == 413
    assert upload(api, user, case_id, name="run.exe").status_code == 415
    assert upload(api, user, case_id, name="fake.pdf").status_code == 422
    stored = upload(api, user, case_id, name="..%2F..%2F%3Cb%3Eagreement.txt").json()
    assert stored["document"]["display_name"] == "<b>agreement.txt"
    file = api.get(f"/api/cases/{case_id}/documents/{stored['document_id']}/file", headers=bearer(user))
    assert file.content.startswith(b"The deposit")
    assert file.headers["content-disposition"].startswith("attachment") and file.headers["x-content-type-options"] == "nosniff"


def test_workspace_features_work_for_a_signed_in_person(api):
    user = str(uuid4())
    case_id = new_case(api, user)
    upload(api, user, case_id)
    state = analyse(api, user, case_id)
    assert state["run"]["status"] in ("COMPLETED", "PARTIAL")
    state = api.post(f"/api/cases/{case_id}/followup", json={"text": "I have the bank receipt for the deposit.", "intent": "add_fact"}, headers=bearer(user)).json()["case"]
    assert state["analysis_stale"] and any("bank receipt" in item["statement"] for item in state["established_facts"])
    api.patch(f"/api/cases/{case_id}", json={"title": "Deposit", "pinned": True}, headers=bearer(user))
    row = api.get("/api/cases", headers=bearer(user)).json()[0]
    assert (row["title"], row["pinned"], row["stale"], row["follow_up_count"]) == ("Deposit", True, True, 1)
    assert row["issue_count"] == len(state["legal_issues"])
    assert analyse(api, user, case_id)["original_description"] == STORY


def test_deleting_a_case_and_an_account_removes_the_data(api, monkeypatch, tmp_path):
    removed = []

    async def fake_delete(settings, user_id):
        removed.append(user_id)

    monkeypatch.setattr("app.api.account_routes.delete_sign_in", fake_delete)
    user, other = str(uuid4()), str(uuid4())
    kept = new_case(api, other)
    upload(api, other, kept)
    first, second = new_case(api, user), new_case(api, user)
    for case_id in (first, second):
        upload(api, user, case_id)

    def files() -> int:
        return sum(path.is_file() for path in (tmp_path / "documents" / user).rglob("*"))

    assert files() == 2
    assert api.delete(f"/api/cases/{first}", headers=bearer(user)).status_code == 204
    assert api.get(f"/api/cases/{first}", headers=bearer(user)).status_code == 404
    assert files() == 1

    assert api.patch("/api/account", json={"display_name": "  Asha   Rao "}, headers=bearer(user)).json()["display_name"] == "Asha Rao"
    assert api.delete("/api/account", headers=bearer(user)).status_code == 204
    assert removed == [user] and files() == 0
    # The old token is still within its hour, but it can no longer create anything.
    assert api.get("/api/cases", headers=bearer(user)).json() == []
    assert api.post("/api/cases", json={"intake": STORY}, headers=bearer(user)).status_code == 401
    assert api.get("/api/account", headers=bearer(user)).json()["detail"]["error"] == "ACCOUNT_DELETED"
    assert len(api.get(f"/api/cases/{kept}/documents", headers=bearer(other)).json()["documents"]) == 1

    database = get_runtime().database() or get_v2_connection()
    for table, column in (("cases", "owner_id"), ("profiles", "user_id"), ("usage_events", "owner_id"), ("idempotency_records", "owner_id")):
        assert database.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} = ?", (user,)).fetchone()[0] == 0
    purge_expired(database)


def test_row_level_security_holds_without_the_application_checks(api):
    database = get_runtime().database()
    if database is None:
        pytest.skip("SQLite has no row level security")
    import psycopg
    owner, other = str(uuid4()), str(uuid4())
    case_id = new_case(api, owner)
    upload(api, owner, case_id)
    analyse(api, owner, case_id)
    new_case(api, other)
    intruder = database.for_user(other)
    for table in ("cases", "assertions", "analysis_runs", "evidence_records"):
        assert database.execute(f"SELECT COUNT(*) FROM {table} WHERE case_id = ?", (case_id,)).fetchone()[0] > 0
        assert intruder.execute(f"SELECT COUNT(*) FROM {table} WHERE case_id = ?", (case_id,)).fetchone()[0] == 0
        assert intruder.execute(f"DELETE FROM {table} WHERE case_id = ?", (case_id,)).rowcount == 0
    assert intruder.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 1
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        intruder.execute("UPDATE cases SET owner_id = ?", (owner,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        intruder.execute("INSERT INTO assertions (assertion_id, case_id, source, lifecycle, provenance_json, created_at) VALUES (?, ?, 'USER', 'ACTIVE', '[]', CURRENT_TIMESTAMP)", (str(uuid4()), case_id))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        intruder.execute("SELECT * FROM schema_migrations")
    assert database.for_user(str(uuid4())).execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 0
    unprotected = database.execute("SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'swaneeti' AND c.relkind = 'r' AND NOT c.relrowsecurity").fetchall()
    assert unprotected == []


def test_a_production_server_refuses_to_start_unprotected(monkeypatch):
    monkeypatch.delenv("SWANEETI_E2E_MODE", raising=False)
    bare = Settings(_env_file=None, swaneeti_env="production", supabase_url=None, database_url=None, supabase_secret_key=None, swaneeti_cors_origins=None)
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        auth.check_production(bare)
    complete = dict(swaneeti_env="production", supabase_url="https://p.example", database_url="postgresql://x", supabase_secret_key="k", legal_agent_provider="cloudflare")
    with pytest.raises(RuntimeError, match="testing only"):
        auth.check_production(Settings(_env_file=None, **{**complete, "legal_agent_provider": "auto"}, swaneeti_cors_origins="https://swaneeti.example"))
    with pytest.raises(RuntimeError, match="exact"):
        auth.check_production(Settings(_env_file=None, **complete, swaneeti_cors_origins="*"))
    production = Settings(_env_file=None, **complete, swaneeti_cors_origins="https://swaneeti.example")
    auth.check_production(production)
    with pytest.raises(RuntimeError, match="Deterministic inference"):
        auth.check_production(production.model_copy(update={"legal_agent_provider": "deterministic"}))
    monkeypatch.setenv("SWANEETI_E2E_MODE", "deterministic")
    with pytest.raises(RuntimeError, match="Deterministic inference"):
        auth.check_production(production)

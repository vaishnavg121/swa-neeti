"""Bring your own NVIDIA key. NVIDIA is replaced by a local stand-in; every key here is invented."""
import io
import json
import logging
from uuid import uuid4

import httpx
import pytest
from cryptography.fernet import Fernet

from app.agent.routing.models import ModelRole
from app.core.config import Settings, get_settings
from app.core.log_privacy import KeyMaskingFilter, install
from app.domain.db_v2 import get_v2_connection
from app.providers.deterministic import DeterministicProvider
from app.runtime import get_runtime
from app.services import provider_keys
from app.services.provider_keys import ANALYSIS_WARNING, ANSWER_WARNING, OwnKeyProvider, build_own_key_provider
from app.tests.test_accounts import STORY, analyse, api, bearer, new_case  # noqa: F401 (api is a fixture, on both databases)

KEY = "nvapi-" + "Ab1_-" * 12 + "wxyz"
PATH = "/api/me/provider-key"


class Nvidia:
    """Answers like the model endpoint and remembers which key and model each request used."""

    def __init__(self):
        self.status = 200
        self.seen: list[tuple[str, dict]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append((request.headers["authorization"], json.loads(request.content)))
        if self.status != 200:
            return httpx.Response(self.status, json={"detail": f"refused {request.headers['authorization']}"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]})


@pytest.fixture
def nvidia(monkeypatch):
    server = Nvidia()
    real = provider_keys.NvidiaProvider
    monkeypatch.setattr(provider_keys, "NvidiaProvider", lambda api_key, base_url, transport=None: real(api_key, base_url, httpx.MockTransport(server)))
    return server


@pytest.fixture
def enabled(api, monkeypatch, nvidia):  # noqa: F811
    monkeypatch.setattr(get_settings(), "swaneeti_key_encryption_secret", Settings(_env_file=None, swaneeti_key_encryption_secret=Fernet.generate_key().decode()).swaneeti_key_encryption_secret)
    return api


def save(client, user, key=KEY, **body):
    return client.put(PATH, json={"api_key": key, "consent": True, **body}, headers=bearer(user))


def rows(user=None) -> list[tuple]:
    database = get_runtime().database() or get_v2_connection()
    found = database.execute("SELECT * FROM user_provider_keys").fetchall()
    return [row for row in found if user is None or str(row[0]) == user]


def test_the_feature_is_off_without_a_secret(api):  # noqa: F811
    user = bearer(str(uuid4()))
    for response in (api.get(PATH, headers=user), api.put(PATH, json={"api_key": KEY, "consent": True}, headers=user), api.delete(PATH, headers=user)):
        assert response.status_code == 503 and response.json()["detail"]["error"] == "NOT_ENABLED"
    assert rows() == []


def test_a_malformed_secret_keeps_the_feature_off(api, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "swaneeti_key_encryption_secret", Settings(_env_file=None, swaneeti_key_encryption_secret="not a key").swaneeti_key_encryption_secret)
    assert api.get(PATH, headers=bearer(str(uuid4()))).status_code == 503


def test_every_request_needs_sign_in(enabled):
    for method in ("GET", "PUT", "DELETE"):
        assert enabled.request(method, PATH, json={"api_key": KEY, "consent": True}).status_code == 401


def test_a_saved_key_is_encrypted_and_never_returned(enabled, nvidia):
    user = str(uuid4())
    assert enabled.get(PATH, headers=bearer(user)).json() is None
    saved = save(enabled, user, key=f"  {KEY}\n")
    assert saved.status_code == 200, saved.text
    assert set(saved.json()) == {"provider", "last4", "consented_at"} and saved.json()["last4"] == "wxyz"
    assert enabled.get(PATH, headers=bearer(user)).json() == saved.json()
    assert len(nvidia.seen) == 1 and nvidia.seen[0][0] == f"Bearer {KEY}" and nvidia.seen[0][1]["max_tokens"] == 1

    (row,) = rows(user)
    assert KEY not in repr(row) and KEY[6:20] not in repr(row)
    ciphertext = next(value for value in row if str(value).startswith("gAAAA"))
    for text in (saved.text, enabled.get(PATH, headers=bearer(user)).text, enabled.get("/api/account", headers=bearer(user)).text):
        assert KEY not in text and ciphertext not in text
    # It opens again for its owner, and for nobody else even if the row is copied.
    service = provider_keys.ProviderKeyService(type("Repository", (), {"user_id": user, "conn": None})(), get_settings())
    assert service._open(ciphertext) == KEY
    service.repository.user_id = str(uuid4())
    assert service._open(ciphertext) is None


def test_a_new_key_replaces_the_old_one(enabled):
    user = str(uuid4())
    save(enabled, user)
    assert save(enabled, user, key=KEY[:-4] + "9876").json()["last4"] == "9876"
    assert len(rows(user)) == 1


def test_keys_belong_to_one_person(enabled):
    owner, other = str(uuid4()), str(uuid4())
    save(enabled, owner)
    assert enabled.get(PATH, headers=bearer(other)).json() is None
    assert enabled.delete(PATH, headers=bearer(other)).status_code == 204
    assert enabled.get(PATH, headers=bearer(owner)).json()["last4"] == "wxyz"


@pytest.mark.parametrize("body", [
    {"api_key": KEY}, {"api_key": KEY, "consent": False}, {"api_key": KEY, "consent": "true"}, {"api_key": KEY, "consent": 1}, {"api_key": KEY, "consent": None},
    {"api_key": [KEY], "consent": True}, {"key": KEY, "consent": True}, [KEY], KEY,
], ids=["missing", "false", "text", "number", "null", "list-key", "wrong-name", "list", "string"])
def test_consent_and_shape_are_required_and_errors_do_not_echo_the_key(enabled, nvidia, body):
    user = str(uuid4())
    response = enabled.put(PATH, json=body, headers=bearer(user))
    assert response.status_code == 422 and "nvapi-Ab" not in response.text
    assert isinstance(response.json()["detail"]["message"], str)
    assert nvidia.seen == [] and rows(user) == []


@pytest.mark.parametrize("key", ["", "sk-1234567890123456789012345", "nvapi-short", KEY + " extra", KEY + "\r\nX-Header: 1", "nvapi-" + "a" * 500])
def test_a_key_in_the_wrong_format_is_refused_before_nvidia_is_asked(enabled, nvidia, key):
    user = str(uuid4())
    response = save(enabled, user, key=key)
    assert response.status_code == 422 and response.json()["detail"]["error"] == "KEY_FORMAT"
    assert nvidia.seen == [] and rows(user) == []


@pytest.mark.parametrize("status, answer", [(401, 422), (403, 422), (404, 422), (429, 503), (500, 503)])
def test_a_key_that_nvidia_does_not_accept_is_not_stored(enabled, nvidia, status, answer):
    user = str(uuid4())
    save(enabled, user, key=KEY[:-4] + "good")
    nvidia.status = status
    response = save(enabled, user)
    assert response.status_code == answer and KEY not in response.text and "refused" not in response.text
    assert enabled.get(PATH, headers=bearer(user)).json()["last4"] == "good"  # the working key is kept


def test_removing_the_key_and_deleting_the_account_delete_the_row(enabled, monkeypatch):
    async def fake_delete(settings, user_id):
        pass

    monkeypatch.setattr("app.api.account_routes.delete_sign_in", fake_delete)
    user = str(uuid4())
    save(enabled, user)
    assert enabled.delete(PATH, headers=bearer(user)).status_code == 204
    assert rows(user) == [] and enabled.get(PATH, headers=bearer(user)).json() is None
    save(enabled, user)
    assert enabled.delete("/api/account", headers=bearer(user)).status_code == 204
    assert rows(user) == []
    assert save(enabled, user).status_code == 401 and rows(user) == []  # an old token cannot bring it back


def test_account_deletion_removes_the_key_even_while_the_feature_is_off(enabled, monkeypatch):
    async def fake_delete(settings, user_id):
        pass

    monkeypatch.setattr("app.api.account_routes.delete_sign_in", fake_delete)
    user = str(uuid4())
    save(enabled, user)
    monkeypatch.setattr(get_settings(), "swaneeti_key_encryption_secret", None)
    assert enabled.delete("/api/account", headers=bearer(user)).status_code == 204
    assert rows(user) == []


def everything_about(client, user, case_id) -> str:
    base = f"/api/cases/{case_id}"
    return "".join(client.get(base + path, headers=bearer(user)).text for path in ("", "/analysis/activity", "/analysis/events", "/analysis/diagnostics", "/retrieval"))


def test_a_failing_key_falls_back_to_the_default_model_with_a_warning(enabled, nvidia):
    user = str(uuid4())
    plain = analyse(enabled, user, new_case(enabled, user))
    save(enabled, user)
    nvidia.seen.clear()
    nvidia.status = 401  # revoked after it was saved
    case_id = new_case(enabled, user)
    state = analyse(enabled, user, case_id)
    assert state["run"]["status"] == plain["run"]["status"]
    assert len(state["legal_issues"]) == len(plain["legal_issues"])
    assert state["research_warnings"][0] == ANALYSIS_WARNING and state["research_warnings"].count(ANALYSIS_WARNING) == 1
    assert ANALYSIS_WARNING not in plain["research_warnings"]
    assert {model["model"] for _, model in nvidia.seen} == {"nvidia/nemotron-3.5-super-vl-120b-a12b"}

    answered = enabled.post(f"/api/cases/{case_id}/followup", json={"text": "What is the strongest argument?"}, headers=bearer(user)).json()["case"]
    assert answered["follow_ups"][-1]["status"] == "answered" and ANSWER_WARNING in answered["follow_ups"][-1]["warnings"]

    text = everything_about(enabled, user, case_id)
    assert "nvapi-" not in text
    database = get_runtime().database() or get_v2_connection()
    for row in database.execute("SELECT * FROM analysis_runs").fetchall():
        assert "nvapi-" not in repr(row)


def test_a_key_that_can_no_longer_be_opened_falls_back_too(enabled, monkeypatch, nvidia):
    user = str(uuid4())
    save(enabled, user)
    nvidia.seen.clear()
    monkeypatch.setattr(get_settings(), "swaneeti_key_encryption_secret", Settings(_env_file=None, swaneeti_key_encryption_secret=Fernet.generate_key().decode()).swaneeti_key_encryption_secret)
    state = analyse(enabled, user, new_case(enabled, user))
    assert ANALYSIS_WARNING in state["research_warnings"] and nvidia.seen == []


def test_without_a_key_nothing_changes(enabled, nvidia, monkeypatch):
    user, other = str(uuid4()), str(uuid4())
    save(enabled, other)
    nvidia.seen.clear()
    monkeypatch.setattr(provider_keys, "build_own_key_provider", lambda *a, **k: pytest.fail("no own-key provider without a key"))
    case_id = new_case(enabled, user)
    state = analyse(enabled, user, case_id)
    enabled.post(f"/api/cases/{case_id}/followup", json={"text": "What is the strongest argument?"}, headers=bearer(user))
    assert nvidia.seen == [] and not any("NVIDIA key" in item for item in state["research_warnings"])


def ask(client, user, case_id, **choice):
    response = client.post(f"/api/cases/{case_id}/followup", json={"text": "What is the strongest argument?", **choice}, headers=bearer(user))
    assert response.status_code == 200, response.text
    return response.json()["case"]["follow_ups"][-1]


def run(client, user, case_id, query=""):
    assert client.post(f"/api/cases/{case_id}/analyze/stream{query}", headers=bearer(user)).status_code == 200
    return client.get(f"/api/cases/{case_id}", headers=bearer(user)).json()["case"]


@pytest.fixture
def own_key_works(monkeypatch):
    """The person's key gives working answers, without a network."""
    used = []

    class Own:
        async def structured(self, **request):
            used.append(request["schema"].__name__)
            return await DeterministicProvider().structured(**request)

    monkeypatch.setattr(provider_keys, "build_own_key_provider", lambda key, settings: Own())
    return used


def test_a_saved_key_is_used_unless_the_request_says_otherwise(enabled, own_key_works):
    user = str(uuid4())
    save(enabled, user)
    case_id = new_case(enabled, user)
    own = {"source": "own_nvidia_key", "fell_back": False}
    free = {"source": "free_model", "fell_back": False}
    assert run(enabled, user, case_id)["model_use"] == own and own_key_works
    assert ask(enabled, user, case_id)["model_use"] == own

    own_key_works.clear()
    assert run(enabled, user, case_id, "?use_own_key=false")["model_use"] == free
    assert ask(enabled, user, case_id, use_own_key=False)["model_use"] == free
    other = new_case(enabled, user)
    assert enabled.post(f"/api/cases/{other}/analyze?use_own_key=false", headers=bearer(user)).status_code == 202
    enabled.get(f"/api/cases/{other}/analysis/events", headers=bearer(user))  # ends with the analysis
    assert own_key_works == []
    assert run(enabled, user, case_id, "?use_own_key=true")["model_use"] == own and own_key_works


def test_choosing_the_own_key_without_one_uses_the_free_model(enabled, nvidia):
    user = str(uuid4())
    case_id = new_case(enabled, user)
    free = {"source": "free_model", "fell_back": False}
    state = run(enabled, user, case_id, "?use_own_key=true")
    assert state["model_use"] == free and not any("NVIDIA key" in item for item in state["research_warnings"])
    assert ask(enabled, user, case_id, use_own_key=True)["model_use"] == free
    assert nvidia.seen == []


def test_the_label_says_when_the_free_model_had_to_help(enabled, nvidia, monkeypatch):
    user = str(uuid4())
    save(enabled, user)
    nvidia.status = 401
    case_id = new_case(enabled, user)
    assert run(enabled, user, case_id)["model_use"] == {"source": "free_model", "fell_back": True}  # it did all the work

    class Sometimes:
        calls = 0

        async def structured(self, **request):
            Sometimes.calls += 1
            if Sometimes.calls == 2:
                raise provider_keys.ProviderException(provider_keys.FailureType.RATE_LIMIT, "busy")
            return await DeterministicProvider().structured(**request)

    monkeypatch.setattr(provider_keys, "build_own_key_provider", lambda key, settings: Sometimes())
    state = run(enabled, user, case_id)
    assert state["model_use"] == {"source": "own_nvidia_key", "fell_back": True} and state["research_warnings"][0] == ANALYSIS_WARNING


def test_sending_again_with_another_model_does_not_record_the_message_twice(enabled, own_key_works):
    user = str(uuid4())
    case_id = new_case(enabled, user)
    run(enabled, user, case_id)
    headers = {**bearer(user), "Idempotency-Key": "one-message"}
    for choice in (True, False):
        response = enabled.post(f"/api/cases/{case_id}/followup", json={"text": "What is the strongest argument?", "use_own_key": choice}, headers=headers)
        assert response.status_code == 200 and len(response.json()["case"]["follow_ups"]) == 1


def test_every_role_uses_super_vl_and_nothing_else():
    provider = build_own_key_provider(KEY, Settings(_env_file=None))
    assert set(provider.router.policies) == set(ModelRole)
    assert {(p.primary_profile_id, tuple(p.fallback_profile_ids)) for p in provider.router.policies.values()} == {("nemotron_3_5_super_vl", ())}


@pytest.mark.asyncio
async def test_only_the_failed_step_falls_back_when_the_key_still_works(nvidia):
    from app.agent.nodes import IntakeExtraction

    class Default:
        calls = 0

        async def structured(self, **request):
            self.calls += 1
            return await DeterministicProvider().structured(**request)

    default = Default()
    settings = Settings(_env_file=None)
    provider = OwnKeyProvider(build_own_key_provider(KEY, settings), default)
    request = {"system_prompt": "", "user_prompt": STORY, "schema": IntakeExtraction}
    nvidia.status = 400
    await provider.structured(**request)
    assert default.calls == 1 and provider.fell_back
    asked = len(nvidia.seen)
    nvidia.status = 429
    await provider.structured(**request)
    assert default.calls == 2 and len(nvidia.seen) > asked  # a busy key is tried again on the next step
    asked = len(nvidia.seen)
    nvidia.status = 401
    provider._own.router.breakers.clear()
    await provider.structured(**request)
    await provider.structured(**request)
    assert default.calls == 4 and len(nvidia.seen) == asked + 1  # a refused key is not


def logged(call) -> str:
    """What ``call`` writes through a logger that has its own handler, as uvicorn's loggers do."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger = logging.getLogger(f"test.{uuid4()}")
    logger.propagate = False
    logger.addHandler(handler)
    call(logger)
    return stream.getvalue()


class Holder:
    def __str__(self):
        return f"request with {KEY}"


def test_logs_never_show_a_key():
    install()

    def failing(logger):
        try:
            try:
                raise ValueError(f"inner {KEY}")
            except ValueError as exc:
                raise RuntimeError("outer") from exc
        except RuntimeError:
            logger.exception("it failed")

    for call in (lambda log: log.error(f"used {KEY}"), lambda log: log.error("used %s", KEY), lambda log: log.error("used %(key)s", {"key": KEY}),
                 lambda log: log.error("used %s", Holder()), lambda log: log.error("used %s", [KEY]), lambda log: log.error(Holder()), failing):
        text = logged(call)
        assert "nvapi-[hidden]" in text and KEY not in text and KEY[6:16] not in text, text
    assert "ValueError" in logged(failing) and "RuntimeError: outer" in logged(failing)


def test_logging_is_otherwise_unchanged():
    install()
    factory = logging.getLogRecordFactory()
    install()
    assert logging.getLogRecordFactory() is factory
    assert logged(lambda log: log.warning("%s %d", "plain", 3)) == "WARNING plain 3\n"
    access = logging.makeLogRecord({"msg": '%s - "%s %s HTTP/%s" %d', "args": ("1.1.1.1", "GET", f"/x?k={KEY}", "1.1", 200)})
    assert KeyMaskingFilter().filter(access) and len(access.args) == 5 and KEY not in access.getMessage()  # uvicorn reads the five arguments

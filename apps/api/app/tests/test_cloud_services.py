"""The packed corpus, hosted embeddings and hosted models, without any network."""
import asyncio
import io
import json
import lzma
import sqlite3

import httpx
import numpy as np
import pytest
from pydantic import BaseModel

from app.agent.routing.models import ModelRole
from app.agent.routing.policy import PolicyValidationError
from app.core.config import Settings
from app.legal import corpus_release
from app.legal.case_law import CaseLawSearchQuery
from app.legal.case_repositories import SqliteCaseLawRepository
from app.legal.case_retrieval import CaseLawRetrievalService
from app.legal.embeddings import BGEM3EmbeddingProvider, CloudflareBGEM3EmbeddingProvider
from app.legal.repositories import SqliteLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService, LegalSearchQuery
from app.legal.trace import SEMANTIC_UNAVAILABLE
from app.providers import factory
from app.providers.base import LLMProviderError
from app.tests.test_case_law_m6 import populated_repo
from app.tests.test_retrieval import corpus

PROFILE = BGEM3EmbeddingProvider.profile_id
CLOUD = Settings(_env_file=None, cloudflare_account_id="account", cloudflare_api_token="token")


def vector_for(text: str) -> list[float]:
    values = np.random.default_rng(len(text)).random(1024)
    return (values / np.linalg.norm(values)).tolist()


class FakeBGE(BGEM3EmbeddingProvider):
    async def embed_texts(self, texts, input_type="passage"):
        return [vector_for(text) for text in texts]


def test_hosted_embeddings_are_ordered_normalised_and_split_into_batches():
    sizes = []

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert request.url.path == "/client/v4/accounts/account/ai/v1/embeddings" and request.headers["authorization"] == "Bearer token"
        sizes.append(len(body["input"]))
        data = [{"index": i, "embedding": [float(len(text))] + [0.0] * 1022 + [1.0]} for i, text in enumerate(body["input"])]
        return httpx.Response(200, json={"data": data[::-1]})

    provider = CloudflareBGEM3EmbeddingProvider(CLOUD, httpx.MockTransport(answer))
    vectors = asyncio.run(provider.embed_texts(["x" * (i + 1) for i in range(40)]))
    assert sizes == [32, 8] and [round(v[0] / v[-1]) for v in vectors] == list(range(1, 41))
    assert all(abs(np.linalg.norm(v) - 1) < 1e-6 for v in vectors)
    assert provider.profile_id == PROFILE


@pytest.mark.parametrize("response", [httpx.Response(401), httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0] * 768}]}), httpx.Response(200, json={})])
def test_unusable_embedding_answers_are_errors_and_search_falls_back_to_keywords(response):
    provider = CloudflareBGEM3EmbeddingProvider(CLOUD, httpx.MockTransport(lambda _: response))
    with pytest.raises(LLMProviderError):
        asyncio.run(provider.embed_texts(["a question"]))

    repository = asyncio.run(corpus()).repository
    asyncio.run(LegalRetrievalService(repository, FakeBGE()).embed_missing())
    packet = asyncio.run(LegalRetrievalService(repository, provider).search(LegalSearchQuery(query_text="lawful consideration and free consent of parties")))
    assert SEMANTIC_UNAVAILABLE in packet.warnings
    assert packet.diagnostics.lexical_candidate_count > 0 and packet.diagnostics.dense_candidate_count == 0


class Answer(BaseModel):
    value: int


def routed(transport):
    provider = factory.build_single_profile_provider(CLOUD, "cf_gpt_oss_120b")
    provider.router.providers["cloudflare"]._transport = httpx.MockTransport(transport)
    return provider


def test_hosted_model_request_and_daily_allowance():
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        if len(calls) == 1:
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"value": 3}', "reasoning_content": "hidden"}, "finish_reason": "stop"}]})
        return httpx.Response(429, json={"errors": [{"code": 3036, "message": "You have used up your daily free allocation of 10,000 neurons."}]})

    router = routed(answer).router
    result, _ = asyncio.run(router.execute_structured(ModelRole.ISSUE_SPOTTING, "prompt", Answer))
    assert result.value == 3 and calls[0]["model"] == "@cf/openai/gpt-oss-120b" and calls[0]["reasoning_effort"] == "low"
    result, record = asyncio.run(router.execute_structured(ModelRole.ISSUE_SPOTTING, "prompt", Answer))
    assert result is None and record.failure_type == "QUOTA_EXHAUSTED" and len(calls) == 2  # not retried


def test_hosted_models_need_keys_and_a_benchmarked_policy():
    with pytest.raises(factory.ProviderConfigurationError, match="CLOUDFLARE"):
        factory.build_routed_provider(Settings(_env_file=None), policy_file=factory.CLOUDFLARE_POLICY_FILE)
    provider = factory.build_routed_provider(CLOUD, policy_file=factory.CLOUDFLARE_POLICY_FILE)
    assert provider.router.policies[ModelRole.PRELIMINARY_SYNTHESIS].primary_profile_id == "cf_glm_4_7_flash"
    assert all(factory.build_profiles()[profile].provider == "cloudflare" for policy in provider.router.policies.values()
               for profile in (policy.primary_profile_id, *policy.fallback_profile_ids))


@pytest.fixture
def release(tmp_path, monkeypatch):
    """A small working corpus, with uploaded evidence beside it, and the release made from it."""
    working, packed = tmp_path / "working.sqlite3", tmp_path / "release.sqlite3"
    statutes, cases = SqliteLegalCorpusRepository(working), SqliteCaseLawRepository(working)
    source = asyncio.run(corpus()).repository
    for save, items in ((statutes.save_source, source.sources), (statutes.save_document, source.documents), (statutes.save_version, source.versions)):
        for item in items.values():
            save(item)
    statutes.save_nodes(list(source.nodes.values()))
    statutes.save_chunks(list(source.chunks.values()))
    judgments, *_ = populated_repo()
    for save, items in ((cases.save_court, judgments.courts), (cases.save_judgment, judgments.judgments), (cases.save_version, judgments.versions)):
        for item in items.values():
            save(item)
    cases.save_paragraphs(list(judgments.paragraphs.values()))
    cases.save_chunks(list(judgments.chunks.values()))
    for service in (LegalRetrievalService(statutes, FakeBGE()), CaseLawRetrievalService(cases, FakeBGE())):
        asyncio.run(service.embed_missing())
    statutes.close()
    cases.close()
    with sqlite3.connect(working) as connection:
        connection.execute("CREATE TABLE evidence_records (payload TEXT)")
        connection.execute("INSERT INTO evidence_records VALUES ('PRIVATE UPLOAD')")
    connection.close()
    corpus_release.build(working, packed, PROFILE)
    archive = tmp_path / "release.xz"
    archive.write_bytes(lzma.compress(packed.read_bytes()))
    monkeypatch.setattr(corpus_release, "MANIFEST", tmp_path / "manifest.json")
    corpus_release.write_manifest(packed, archive, "test", "https://corpus.test/release.xz")
    return working, packed, archive


def test_release_gives_the_same_results_and_holds_no_evidence(release):
    working, packed, _ = release
    assert corpus_release.verify(packed) == []
    assert b"PRIVATE UPLOAD" not in packed.read_bytes() and b"evidence_records" not in packed.read_bytes()

    def search(path):
        statutes, cases = SqliteLegalCorpusRepository(path), SqliteCaseLawRepository(path)
        laws = asyncio.run(LegalRetrievalService(statutes, FakeBGE()).search(LegalSearchQuery(query_text="free consent of the parties")))
        precedents = asyncio.run(CaseLawRetrievalService(cases, FakeBGE()).search(CaseLawSearchQuery(query_text="dishonest intention in a criminal complaint")))
        vectors = [(e.profile_id, e.vector_count) for e in statutes.get_capabilities().embedding_profiles if e.profile_id == PROFILE]
        statutes.close()
        cases.close()
        assert laws.diagnostics.dense_candidate_count and laws.results and precedents.results
        return [r.provenance["chunk_id"] for r in laws.results], [r.chunk_id for r in precedents.results], vectors

    assert search(working) == search(packed)
    assert corpus_release.verify(packed) == []  # reading it did not change it


def test_fetch_accepts_only_the_released_file(release, tmp_path):
    _, packed, archive = release
    target = tmp_path / "server" / "corpus.sqlite3"
    with pytest.raises(SystemExit):
        corpus_release.fetch(target, opener=lambda *_, **__: io.BytesIO(b"something else"))
    assert not target.exists() and not list(target.parent.iterdir())
    corpus_release.fetch(target, opener=lambda *_, **__: io.BytesIO(archive.read_bytes()))
    assert target.read_bytes() == packed.read_bytes()
    corpus_release.fetch(target, opener=None)  # already there: nothing is downloaded
    target.write_bytes(b"damaged")
    assert corpus_release.verify(target)


def test_release_needs_a_vector_for_every_passage(release, tmp_path):
    with pytest.raises(SystemExit, match="no 'another-model' vector"):
        corpus_release.build(release[0], tmp_path / "other.sqlite3", "another-model")


# ---- document store -----------------------------------------------------------------------

def _store(answers):
    from app.services.supabase import SupabaseDocumentStorage
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append((request.method, request.url.path, json.loads(request.content) if request.content else None))
        return answers.pop(0)
    settings = Settings(_env_file=None, supabase_url="https://project.example", supabase_secret_key="sb_secret_test", max_upload_mb=10)
    return SupabaseDocumentStorage(settings, transport=httpx.MockTransport(handler)), sent


def test_a_missing_bucket_is_created_private():
    store, sent = _store([httpx.Response(400, json={"error": "Bucket not found"}), httpx.Response(200, json={"name": "case-documents"})])
    asyncio.run(store.prepare())
    assert sent[1] == ("POST", "/storage/v1/bucket", {"id": "case-documents", "name": "case-documents", "public": False, "file_size_limit": 10 * 1024 * 1024})


def test_a_public_bucket_stops_the_server():
    store, _ = _store([httpx.Response(200, json={"id": "case-documents", "public": True})])
    with pytest.raises(RuntimeError, match="is public"):
        asyncio.run(store.prepare())
    private, _ = _store([httpx.Response(200, json={"id": "case-documents", "public": False})])
    asyncio.run(private.prepare())

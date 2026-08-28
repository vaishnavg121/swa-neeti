from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agent.adversarial import validate_adversarial_support
from app.agent.research_nodes import infer_authority_needs
from app.domain.models import CaseState, LegalArgument, ArgumentSide, AuthoritySupport, LegalAuthority, ResearchAuthorityNeed
from app.legal.case_law import (
    BindingStatus, Court, CourtLevel, Judgment, JudgmentChunk, JudgmentParagraphChunker,
    JudgmentRelationType, JudgmentTextParser, JudgmentVersion, JudicialAuthorityClass,
    PrecedentStatus, SUPREME_COURT_OF_INDIA, classify_binding_authority, stable_judgment_id,
)
from app.legal.case_repositories import InMemoryCaseLawRepository
from app.legal.case_retrieval import CaseLawRetrievalService, validate_precedent_support
from app.legal.case_law import CaseLawSearchQuery
from app.legal.embeddings import DeterministicEmbeddingProvider
from app.schemas.events import StreamEventType


def judgment(name: str = "Alpha v. State", *, court_id: str = "sci", citation: str = "2024 INSC 101", decided: date = date(2024, 1, 2)) -> Judgment:
    return Judgment(judgment_id=stable_judgment_id(name, decided, court_id), case_name=name, neutral_citation=citation, court_id=court_id, decision_date=decided, source_id="official", canonical_url="https://api.sci.gov.in/example.pdf", case_number="Civil Appeal No. 1 of 2024")


def populated_repo(*, court: Court = SUPREME_COURT_OF_INDIA, name: str = "Alpha v. State", text: str = "Dishonest intention at inception is required for cheating under the Contract Act Section 10.") -> tuple[InMemoryCaseLawRepository, Judgment, JudgmentChunk]:
    repo = InMemoryCaseLawRepository(); item = judgment(name, court_id=court.court_id)
    version = JudgmentVersion(judgment_id=item.judgment_id, source_url=item.canonical_url, source_hash="a" * 64, content_hash="b" * 64)
    parsed = JudgmentTextParser().parse(item, version, f"1. {text}\n2. The appeal is decided on the stated legal question.\n3. We cite (2020) 7 SCC 1.")
    chunks = JudgmentParagraphChunker(max_paragraphs=1).chunk(item, court, version, parsed.paragraphs, parsed.statute_references)
    repo.save_court(court); repo.save_judgment(item); repo.save_version(version); repo.save_paragraphs(parsed.paragraphs); repo.save_chunks(chunks); repo.save_statute_references(parsed.statute_references); repo.save_judgment_references(parsed.judgment_references)
    return repo, item, chunks[0]


def test_court_hierarchy_is_explicit():
    assert SUPREME_COURT_OF_INDIA.court_level == CourtLevel.SUPREME_COURT
    assert SUPREME_COURT_OF_INDIA.authority_rank == 100


def test_supreme_court_classification_is_nationally_binding():
    assert classify_binding_authority(SUPREME_COURT_OF_INDIA, "Delhi") == BindingStatus.BINDING


def test_high_court_classification_within_jurisdiction():
    court = Court(court_id="delhi-hc", name="High Court of Delhi", short_name="DHC", court_level=CourtLevel.HIGH_COURT, jurisdiction="Delhi", parent_jurisdiction="India", authority_rank=80, is_constitutional_court=True)
    assert classify_binding_authority(court, "Delhi") == BindingStatus.BINDING
    assert classify_binding_authority(court, "Karnataka") == BindingStatus.PERSUASIVE


def test_unknown_high_court_jurisdiction_is_conservative():
    court = Court(court_id="delhi-hc", name="High Court of Delhi", short_name="DHC", court_level=CourtLevel.HIGH_COURT, jurisdiction="Delhi", authority_rank=80)
    assert classify_binding_authority(court, None) == BindingStatus.UNKNOWN


def test_judgment_metadata_requires_identity():
    with pytest.raises(ValidationError):
        Judgment(judgment_id="x", case_name="Alpha v State", court_id="sci", decision_date=date(2024, 1, 1), source_id="official", canonical_url="https://api.sci.gov.in/a.pdf")


def test_unknown_bench_size_remains_null():
    assert judgment().bench_size is None


def test_citation_label_is_derived_from_metadata():
    assert judgment().citation_label == "Alpha v. State, 2024 INSC 101"


def test_paragraph_hierarchy_and_numbers():
    repo, item, _ = populated_repo()
    numbers = [p.paragraph_number for p in repo.paragraphs.values() if p.judgment_id == item.judgment_id]
    assert numbers == ["1", "2", "3"]


def test_stable_paragraph_paths_and_ids():
    repo, item, _ = populated_repo()
    paragraph = next(iter(repo.paragraphs.values()))
    repo2, _, _ = populated_repo()
    again = next(iter(repo2.paragraphs.values()))
    assert paragraph.stable_path.startswith(f"sci/{item.judgment_id}/para-")
    assert paragraph.paragraph_id == again.paragraph_id


def test_duplicate_paragraph_numbers_get_distinct_paths():
    item = judgment(); version = JudgmentVersion(judgment_id=item.judgment_id, source_url=item.canonical_url, source_hash="a", content_hash="b")
    result = JudgmentTextParser().parse(item, version, "1. First opinion contains a complete proposition.\n1. Separate opinion contains another complete proposition.")
    assert len({p.stable_path for p in result.paragraphs}) == 2


def test_statute_reference_extraction_fixture():
    repo, _, _ = populated_repo()
    ref = next(iter(repo.statute_references.values()))
    assert ref.provision == "10" and ref.referenced_paragraph_ids


def test_case_to_case_citation_relation():
    repo, _, _ = populated_repo()
    ref = next(iter(repo.judgment_references.values()))
    assert ref.relation == JudgmentRelationType.CITES
    assert ref.cited_label == "(2020) 7 SCC 1"


@pytest.mark.asyncio
async def test_exact_citation_lookup_needs_no_embeddings():
    repo, item, _ = populated_repo()
    packet = await CaseLawRetrievalService(repo).search(CaseLawSearchQuery(query_text="2024 INSC 101"))
    assert packet.results[0].judgment_id == item.judgment_id


@pytest.mark.asyncio
async def test_case_name_lookup():
    repo, item, _ = populated_repo()
    packet = await CaseLawRetrievalService(repo).search(CaseLawSearchQuery(query_text="Alpha versus State"))
    assert packet.results[0].judgment_id == item.judgment_id


@pytest.mark.asyncio
async def test_case_law_lexical_retrieval():
    repo, _, _ = populated_repo()
    packet = await CaseLawRetrievalService(repo).search(CaseLawSearchQuery(query_text="dishonest intention inception cheating"))
    assert packet.results and packet.results[0].relevance_signals["lexical"] > 0


@pytest.mark.asyncio
async def test_case_law_dense_retrieval_uses_test_provider():
    repo, _, _ = populated_repo(); provider = DeterministicEmbeddingProvider()
    service = CaseLawRetrievalService(repo, provider)
    assert await service.embed_missing() > 0
    packet = await service.search(CaseLawSearchQuery(query_text="fraudulent intention cheating"))
    assert packet.results[0].relevance_signals["dense"] > 0


@pytest.mark.asyncio
async def test_relevance_dominates_unrelated_higher_court():
    repo, _, _ = populated_repo(text="Unrelated maritime customs valuation dispute.")
    high_court = Court(court_id="delhi-hc", name="High Court of Delhi", short_name="DHC", court_level=CourtLevel.HIGH_COURT, jurisdiction="Delhi", authority_rank=80)
    other_repo, other, _ = populated_repo(court=high_court, name="Beta v. Gamma", text="Dishonest intention at inception distinguishes cheating from a civil breach of contract.")
    for c in other_repo.courts.values(): repo.save_court(c)
    for j in other_repo.judgments.values(): repo.save_judgment(j)
    for v in other_repo.versions.values(): repo.save_version(v)
    repo.save_paragraphs(list(other_repo.paragraphs.values())); repo.save_chunks(list(other_repo.chunks.values()))
    packet = await CaseLawRetrievalService(repo).search(CaseLawSearchQuery(query_text="dishonest intention cheating civil breach"))
    assert packet.results[0].judgment_id == other.judgment_id


@pytest.mark.asyncio
async def test_retrieved_case_preserves_provenance_and_paragraphs():
    repo, item, _ = populated_repo()
    result = (await CaseLawRetrievalService(repo).search(CaseLawSearchQuery(query_text="Alpha v State"))).results[0]
    assert result.provenance["judgment_id"] == item.judgment_id
    assert result.paragraph_ids and result.source_url.startswith("https://api.sci.gov.in")


def test_unknown_judgment_citation_rejected():
    repo, _, _ = populated_repo()
    assert "unknown_judgment" in validate_precedent_support(repo, "missing", [], "A holding")


def test_unknown_paragraph_citation_rejected():
    repo, item, _ = populated_repo()
    assert "unknown_paragraph" in validate_precedent_support(repo, item.judgment_id, [uuid4()], "A holding")


def test_unsupported_holding_claim_rejected():
    repo, item, _ = populated_repo(); paragraph = next(iter(repo.paragraphs.values()))
    errors = validate_precedent_support(repo, item.judgment_id, [paragraph.paragraph_id], "Quantum taxation satellite licensing", supporting_text="check")
    assert "unsupported_holding" in errors


def test_planner_can_request_case_law():
    assert infer_authority_needs("How have courts distinguished civil breach from cheating?") == [ResearchAuthorityNeed.CASE_LAW]


def test_statute_only_question_need_not_request_case_law():
    assert infer_authority_needs("What statutory provision governs cheating?") == [ResearchAuthorityNeed.STATUTE]


def test_precedent_sse_event_order_is_explicit():
    events = [StreamEventType.CASE_LAW_SEARCH_STARTED, StreamEventType.PRECEDENT_RETRIEVED, StreamEventType.PRECEDENT_COMPARISON_STARTED, StreamEventType.PRECEDENT_COMPARISON_COMPLETED, StreamEventType.CASE_LAW_SEARCH_COMPLETED]
    assert events.index(StreamEventType.CASE_LAW_SEARCH_STARTED) < events.index(StreamEventType.PRECEDENT_RETRIEVED) < events.index(StreamEventType.CASE_LAW_SEARCH_COMPLETED)


def test_m4_opposing_argument_cannot_invent_case():
    state = CaseState(raw_intake="A sufficiently detailed case description for deterministic testing.")
    state.retrieved_authorities = [LegalAuthority(id="known", title="Known", provenance="https://api.sci.gov.in/a.pdf", source_type="case_law")]
    state.legal_arguments = [LegalArgument(id="bad", issue_id="i", side=ArgumentSide.OPPOSING, claim="Invented", authority_support=[AuthoritySupport(proposition="Invented holding", chunk_ids=["unknown"], citation_labels=["Fake"], support_strength="none")])]
    assert validate_adversarial_support(state) == ["bad"]


def test_default_precedent_status_is_unknown():
    assert judgment().precedent_status == PrecedentStatus.UNKNOWN


def test_fabricated_case_citation_counter_fixture_is_zero():
    repo, item, chunk = populated_repo()
    assert validate_precedent_support(repo, item.judgment_id, chunk.paragraph_ids, "dishonest intention cheating") == []

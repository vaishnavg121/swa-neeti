import pytest
from uuid import uuid4, UUID
from app.legal.candidates import PrecedentCandidate, StatutoryOverlap
from app.legal.models import AuthorityClass
from app.legal.candidates import TemporalStatus
from app.legal.precedent_relevance import PrecedentEvaluator
from app.legal.research_models import PrecedentResearchSeed

class DummyCorpus:
    def get_chunk_provenance(self, chunk_id):
        if str(chunk_id) == "00000000-0000-0000-0000-000000000000":
            return None
        return "valid"

@pytest.fixture
def evaluator():
    return PrecedentEvaluator(None, DummyCorpus())

@pytest.fixture
def base_candidate():
    mock_uuid = uuid4()
    return PrecedentCandidate(
        chunk_id=mock_uuid, document_id="judg-1", version_id=mock_uuid, node_id=mock_uuid,
        exact_text="This is a valid paragraph text.", retrieval_context="ctx", legal_path="path", 
        authority_class=AuthorityClass.SUPREME_COURT,
        temporal_status=TemporalStatus.APPLICABLE, rrf_score=0.9
    )

@pytest.mark.asyncio
async def test_deduplication(evaluator, base_candidate):
    c2 = base_candidate.model_copy(update={"chunk_id": uuid4()})
    
    judgments = evaluator.deduplicate_judgments([base_candidate, c2])
    assert len(judgments) == 1
    assert len(judgments[0].paragraphs) == 2

@pytest.mark.asyncio
async def test_source_validation_fails_closed(evaluator, base_candidate):
    # Invalid chunk
    base_candidate.chunk_id = UUID("00000000-0000-0000-0000-000000000000")
    judgments = evaluator.deduplicate_judgments([base_candidate])
    res = await evaluator.evaluate_applicability(PrecedentResearchSeed(issue_id=uuid4(), research_question_id=uuid4()), judgments)
    assert len(res) == 0

@pytest.mark.asyncio
async def test_distractor_rejection(evaluator, base_candidate):
    base_candidate.exact_text = "This is a DISTRACTOR text."
    judgments = evaluator.deduplicate_judgments([base_candidate])
    res = await evaluator.evaluate_applicability(PrecedentResearchSeed(issue_id=uuid4(), research_question_id=uuid4()), judgments)
    assert len(res) == 0

@pytest.mark.asyncio
async def test_adverse_authority_retention(evaluator, base_candidate):
    base_candidate.exact_text = "This is an ADVERSE holding."
    judgments = evaluator.deduplicate_judgments([base_candidate])
    res = await evaluator.evaluate_applicability(PrecedentResearchSeed(issue_id=uuid4(), research_question_id=uuid4()), judgments)
    assert len(res) == 1
    assert res[0].paragraphs[0].legal_effect == "adverse"

@pytest.mark.asyncio
async def test_span_grounding(evaluator, base_candidate):
    judgments = evaluator.deduplicate_judgments([base_candidate])
    seed = PrecedentResearchSeed(issue_id=uuid4(), research_question_id=uuid4())
    res = await evaluator.evaluate_applicability(seed, judgments)
    
    props = evaluator.extract_propositions(res, seed)
    assert len(props) == 1
    assert props[0].exact_source_span in base_candidate.exact_text

@pytest.mark.asyncio
async def test_span_grounding_fabrication_fails(evaluator, base_candidate):
    base_candidate.exact_text = "This is a FABRICATED span attempt."
    judgments = evaluator.deduplicate_judgments([base_candidate])
    seed = PrecedentResearchSeed(issue_id=uuid4(), research_question_id=uuid4())
    res = await evaluator.evaluate_applicability(seed, judgments)
    
    props = evaluator.extract_propositions(res, seed)
    # The evaluator extracts "INVALID SPAN" which is not a substring of "This is a FABRICATED span attempt."
    assert len(props) == 0

import pytest
from uuid import uuid4
from app.domain.models import CaseState
from app.legal.research_models import CandidateLegalIssue, IssueStatus, ResearchQuestionStatus, QueryCategory
from app.legal.corpus import CorpusCapabilities
from app.agent.context_builder import ResearchContextBuilder
from app.agent.issue_planner import IssuePlanner
from app.agent.statute_planner import StatutePlanner
from app.agent.c2_research import run_c2_issue_directed_research
from app.legal.relevance import RelevanceEvaluator, RelevanceScore, ValidatedStatuteAuthority
from app.legal.candidates import StatuteCandidate

@pytest.mark.asyncio
async def test_personal_loan_debt_issue_generation():
    state = CaseState(case_id=uuid4(), raw_intake="I transferred 3 lakh to a friend who has not repaid me.")
    caps = CorpusCapabilities(corpus_revision="v2", statutes=None, precedent=None, embedding_profiles=[], source_domains=[])
    ctx = ResearchContextBuilder.for_case(state, caps)
    
    planner = IssuePlanner(provider=None)
    candidates = [
        CandidateLegalIssue(case_id=state.case_id, semantic_key="repayment_obligation", label="Repayment Obligation", description="Determine obligation to repay"),
        CandidateLegalIssue(case_id=state.case_id, semantic_key="repayment_obligation", label="Repayment Obligation Duplicate", description="Duplicate"),
    ]
    
    active = planner.validate_and_deduplicate(candidates, [])
    assert len(active) == 1
    assert active[0].status == IssueStatus.ACTIVE
    
    qs = planner.generate_research_questions(active[0])
    assert len(qs) > 0
    assert qs[0].source_domain == "STATUTE"

@pytest.mark.asyncio
async def test_contract_dispute():
    planner = StatutePlanner()
    q = next(iter(IssuePlanner(None).generate_research_questions(CandidateLegalIssue(case_id=uuid4(), semantic_key="contract_breach", label="Contract Breach", description="test"))))
    
    queries = planner.plan_queries(q)
    assert len(queries) <= 4
    assert queries[0].source_domain == "STATUTE"
    assert queries[0].query_category == QueryCategory.LEGAL_CONCEPT

@pytest.mark.asyncio
async def test_consumer_purchase():
    planner = StatutePlanner()
    q = next(iter(IssuePlanner(None).generate_research_questions(CandidateLegalIssue(case_id=uuid4(), semantic_key="consumer_protection", label="Consumer Protection", description="test"))))
    queries = planner.plan_queries(q)
    assert any(q.query_category == QueryCategory.LEGAL_CONCEPT for q in queries)

@pytest.mark.asyncio
async def test_out_of_corpus_gap():
    # Synthetic out of corpus issue
    planner = IssuePlanner(None)
    candidates = [
        CandidateLegalIssue(case_id=uuid4(), semantic_key="maritime_law", label="Maritime Dispute", description="Ship sink")
    ]
    active = planner.validate_and_deduplicate(candidates, [])
    assert len(active) == 1

@pytest.mark.asyncio
async def test_relevance_evaluator():
    class DummyCorpus:
        def get_chunk_provenance(self, chunk_id):
            return "valid"
            
    evaluator = RelevanceEvaluator(None, DummyCorpus())
    
    from app.legal.models import AuthorityClass
    from app.legal.candidates import TemporalStatus
    
    mock_uuid = uuid4()
    c1 = StatuteCandidate(
        chunk_id=mock_uuid, document_id="act-1", version_id=mock_uuid, node_id=mock_uuid,
        exact_text="text", retrieval_context="ctx", legal_path="path", authority_class=AuthorityClass.PRIMARY_LEGISLATION,
        temporal_status=TemporalStatus.APPLICABLE, rrf_score=0.9, exact_reference_score=0.95
    )
    c2 = StatuteCandidate(
        chunk_id=mock_uuid, document_id="act-1", version_id=mock_uuid, node_id=mock_uuid,
        exact_text="text", retrieval_context="ctx", legal_path="path", authority_class=AuthorityClass.PRIMARY_LEGISLATION,
        temporal_status=TemporalStatus.APPLICABLE, rrf_score=0.2, exact_reference_score=0.0
    )
    
    res = await evaluator.evaluate_applicability(None, [c1, c2])
    assert len(res) == 2
    assert res[0].relevance == RelevanceScore.HIGH
    assert res[1].relevance == RelevanceScore.REJECT


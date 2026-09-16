import pytest
from uuid import uuid4
from app.legal.reasoning_models import (
    LegalRequirement, RequirementEvaluation, RequirementEvaluationStatus,
    IssueAnalysis, IssueAnalysisStatus, RequirementImportance, RequirementType
)
from app.legal.factual_models import DerivedFactualState, FactCandidate, EpistemicState
from app.legal.research_models import CandidateLegalProposition, ResearchGapType
from app.legal.reasoning_evaluator import RequirementEvaluator, IssueAnalyzer

def test_missing_authority_fixture():
    req_id = uuid4()
    req = LegalRequirement(
        requirement_id=req_id,
        issue_id=uuid4(),
        label="Must prove causation",
        description="",
        required_fact_proposition_ids=[uuid4()]
    )
    derived = DerivedFactualState(case_id=uuid4(), generated_from_case_revision=1)
    
    # Gap exists
    evaluation = RequirementEvaluator.evaluate(req, derived, [], ["CORPUS_COVERAGE_GAP"])
    
    assert evaluation.status == RequirementEvaluationStatus.INSUFFICIENT_RESEARCH
    assert "insufficient" in evaluation.rationale.lower()

def test_conflicting_fact_fixture():
    req_id = uuid4()
    fact_id = uuid4()
    req = LegalRequirement(
        requirement_id=req_id,
        issue_id=uuid4(),
        label="Date of performance",
        description="",
        required_fact_proposition_ids=[fact_id]
    )
    
    derived = DerivedFactualState(case_id=uuid4(), generated_from_case_revision=1)
    derived.disputed_facts.append(
        FactCandidate(case_id=uuid4(), proposition_id=fact_id, value="Date X", support_sources=[], contradiction_sources=[uuid4()], epistemic_state=EpistemicState.CONTRADICTED, provenance="user")
    )
    
    evaluation = RequirementEvaluator.evaluate(req, derived, [], [])
    
    assert evaluation.status == RequirementEvaluationStatus.DISPUTED
    assert fact_id in evaluation.conflicting_fact_ids

def test_adverse_authority_fixture():
    req_id = uuid4()
    fact_id = uuid4()
    req = LegalRequirement(
        requirement_id=req_id,
        issue_id=uuid4(),
        label="Legal interpretation of contract",
        description="",
        required_fact_proposition_ids=[fact_id],
        supporting_legal_proposition_ids=[uuid4()]
    )
    
    derived = DerivedFactualState(case_id=uuid4(), generated_from_case_revision=1)
    derived.active_facts.append(
        FactCandidate(case_id=uuid4(), proposition_id=fact_id, value="Written contract", support_sources=[uuid4()], contradiction_sources=[], epistemic_state=EpistemicState.SUPPORTED, provenance="user")
    )
    
    adverse_prop = uuid4()
    evaluation = RequirementEvaluator.evaluate(req, derived, [], [], adverse_legal_proposition_ids=[adverse_prop])
    
    assert evaluation.status == RequirementEvaluationStatus.UNCERTAIN
    assert evaluation.adverse_legal_proposition_ids == [adverse_prop]
    assert "adverse" in evaluation.rationale.lower()

def test_loan_limitation_fixture():
    issue_id = uuid4()
    fact_id = uuid4()
    req = LegalRequirement(
        requirement_id=uuid4(),
        issue_id=issue_id,
        label="Action filed within 3 years",
        description="",
        required_fact_proposition_ids=[fact_id],
        importance=RequirementImportance.REQUIRED
    )
    
    derived = DerivedFactualState(case_id=uuid4(), generated_from_case_revision=1)
    derived.disputed_facts.append(
        FactCandidate(case_id=uuid4(), proposition_id=fact_id, value="Default date", support_sources=[], contradiction_sources=[uuid4()], epistemic_state=EpistemicState.CONTRADICTED, provenance="user")
    )
    
    eval_res = RequirementEvaluator.evaluate(req, derived, [], [])
    assert eval_res.status == RequirementEvaluationStatus.DISPUTED
    
    analysis = IssueAnalyzer.analyze(issue_id, [eval_res], [req], [])
    assert analysis.status == IssueAnalysisStatus.MIXED

def test_contract_performance_fixture():
    issue_id = uuid4()
    fact_id = uuid4()
    req = LegalRequirement(
        requirement_id=uuid4(),
        issue_id=issue_id,
        label="Contract performed",
        description="",
        required_fact_proposition_ids=[fact_id],
        importance=RequirementImportance.REQUIRED
    )
    
    derived = DerivedFactualState(case_id=uuid4(), generated_from_case_revision=1)
    derived.active_facts.append(
        FactCandidate(case_id=uuid4(), proposition_id=fact_id, value="Performed", support_sources=[uuid4()], contradiction_sources=[], epistemic_state=EpistemicState.SUPPORTED, provenance="user")
    )
    
    eval_res = RequirementEvaluator.evaluate(req, derived, [], [])
    assert eval_res.status == RequirementEvaluationStatus.SATISFIED
    
    analysis = IssueAnalyzer.analyze(issue_id, [eval_res], [req], [])
    assert analysis.status == IssueAnalysisStatus.SUPPORTED

def test_hypothetical_fixture():
    issue_id = uuid4()
    fact_id = uuid4()
    req = LegalRequirement(
        requirement_id=uuid4(),
        issue_id=issue_id,
        label="Condition precedent met",
        description="",
        required_fact_proposition_ids=[fact_id],
        importance=RequirementImportance.REQUIRED
    )
    
    derived = DerivedFactualState(case_id=uuid4(), generated_from_case_revision=1)
    # The fact is unknown in the canonical state
    
    eval_res = RequirementEvaluator.evaluate(req, derived, [], [])
    assert eval_res.status == RequirementEvaluationStatus.UNCERTAIN
    
    analysis = IssueAnalyzer.analyze(issue_id, [eval_res], [req], [])
    assert analysis.status == IssueAnalysisStatus.UNCERTAIN
    
    # Conditional branch explicitly created without canonical mutation
    from app.legal.reasoning_models import ConditionalReasoningBranch
    branch = ConditionalReasoningBranch(
        fact_proposition_id=fact_id,
        assumed_value="Condition met",
        requirement_evaluations=[
            RequirementEvaluation(requirement_id=req.requirement_id, status=RequirementEvaluationStatus.SATISFIED, rationale="Hypothetical")
        ]
    )
    
    analysis.conditional_branches.append(branch)
    assert len(analysis.conditional_branches) == 1
    assert analysis.status == IssueAnalysisStatus.UNCERTAIN # Canonical remains uncertain!



def test_f1_manual_integration():
    from app.domain.models import CaseState, FactVersion, Correction
    from app.legal.factual_reconciliation import FactualStateResolver
    from app.legal.evidence import CandidateFactualProposition, FactEvidenceLink, EvidenceRelation
    from app.legal.corpus import CorpusCapabilities
    from app.agent.context_builder import ResearchContextBuilder
    
    case_id = uuid4()
    fact_id = str(uuid4())
    v1_id = uuid4()
    
    # 1. Create durable case & asserts
    v1 = FactVersion(version_id=v1_id, fact_id=fact_id, statement="Repayment due 30 June", semantic_key="repayment_date")
    state = CaseState(case_id=case_id, raw_intake="test", fact_versions=[v1])
    
    # 2. Upload agreement saying 15 July & Process evidence
    prop_id = uuid4()
    props = [CandidateFactualProposition(case_id=case_id, raw_intake="test", proposition_id=prop_id, normalized_proposition="Payment shall be made on or before 15 July.")]
    links = [FactEvidenceLink(case_id=case_id, raw_intake="test", target_proposition_id=fact_id, evidence_derived_proposition_id=prop_id, evidence_source_chunk_ids=[uuid4()], relation=EvidenceRelation.CONTRADICTS)]
    
    # 3. Factual reconciliation
    derived_state = FactualStateResolver.resolve(state, props, links)
    
    # 4. Issue planning & requirement generation
    issue_id = uuid4()
    req = LegalRequirement(
        requirement_id=uuid4(),
        issue_id=issue_id,
        label="Due Date",
        description="",
        required_fact_proposition_ids=[v1_id]
    )
    
    # 5. Requirement evaluation
    eval_res = RequirementEvaluator.evaluate(req, derived_state, [], [])
    assert eval_res.status == RequirementEvaluationStatus.DISPUTED
    
    # 6. IssueAnalysis
    analysis = IssueAnalyzer.analyze(issue_id, [eval_res], [req], [])
    assert analysis.status == IssueAnalysisStatus.MIXED
    
    # 7. Restart simulation (AnalysisRunResult persistence)
    from app.legal.reasoning_models import AnalysisRunResult
    result = AnalysisRunResult(
        case_revision=state.case_revision,
        derived_factual_state=derived_state.model_dump(),
        legal_requirements=[req],
        issue_analyses=[analysis]
    )
    
    # Stale analysis check
    assert result.case_revision == state.case_revision
    state.case_revision += 1
    assert result.case_revision != state.case_revision

import os
import sqlite3
import pytest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from app.domain.db_v2 import get_v2_db_path, get_v2_connection, apply_migrations, StaleCaseRevisionError
from app.domain.models_v2 import (
    Assertion, AssertionSource, CanonicalCase, ClarificationAnswer,
    ClarificationAnswerDisposition, ClarificationQuestion, Correction,
    ProvenanceRef, ScenarioOverlay, ScenarioType, Contradiction
)
from app.domain.repositories_v2 import SqliteCanonicalCaseRepository, AnalysisRunMetadata

@pytest.fixture
def temp_db_path(tmp_path):
    # Mock settings.swaneeti_data_dir to point to tmp_path
    db_path = tmp_path / "cases" / "cases_v2.sqlite3"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with patch("app.domain.db_v2.get_v2_db_path", return_value=db_path):
        yield db_path

@pytest.fixture
def repo(temp_db_path):
    conn = get_v2_connection()
    apply_migrations(conn)
    yield SqliteCanonicalCaseRepository(conn)
    conn.close()

def test_initial_case_creation_and_survival(repo, temp_db_path):
    case_id = uuid4()
    case = CanonicalCase(id=case_id)
    repo.create_case(case)
    
    # Close connection
    repo.conn.close()
    
    # Reopen
    conn = get_v2_connection()
    new_repo = SqliteCanonicalCaseRepository(conn)
    
    # Check case exists and revision is 1
    loaded = new_repo.get_case(case_id)
    assert loaded is not None
    assert loaded.id == case_id
    
    # Check case list
    cases = new_repo.list_cases()
    assert len(cases) == 1
    assert cases[0]["revision"] == 1
    
    conn.close()

def test_optimistic_concurrency_case_revision(repo):
    case_id = uuid4()
    repo.create_case(CanonicalCase(id=case_id))
    
    assertion = Assertion(case_id=case_id, source=AssertionSource.USER)
    
    # Successful mutation 1 -> 2
    repo.append_assertion(case_id, assertion, expected_revision=1)
    
    cases = repo.list_cases()
    assert cases[0]["revision"] == 2
    
    # Stale mutation (expected 1, actual 2)
    with pytest.raises(StaleCaseRevisionError):
        repo.append_assertion(case_id, assertion, expected_revision=1)
    
    # Failed transaction does not increment revision
    cases = repo.list_cases()
    assert cases[0]["revision"] == 2

def test_unknown_clarification_survives_restart_without_becoming_fact(repo, temp_db_path):
    case_id = uuid4()
    repo.create_case(CanonicalCase(id=case_id))
    
    question = ClarificationQuestion(
        case_id=case_id,
        semantic_key="loan.amount",
        current_wording="How much?",
        reason="Missing"
    )
    repo.store_clarification_question(question)
    
    answer = ClarificationAnswer(
        question_id=question.id,
        text="I don't know",
        disposition=ClarificationAnswerDisposition.UNKNOWN
    )
    repo.store_clarification_answer(case_id, answer, expected_revision=1)
    
    repo.conn.close()
    
    # Reopen
    conn = get_v2_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT disposition FROM clarification_answers WHERE answer_id = ?", (str(answer.id),))
    row = cursor.fetchone()
    assert row is not None
    assert row[0] == "UNKNOWN"
    
    # Ensure no facts were created
    cursor.execute("SELECT COUNT(*) FROM facts WHERE case_id = ?", (str(case_id),))
    assert cursor.fetchone()[0] == 0
    
    conn.close()

def test_clarification_question_wording_update_preserves_semantic_identity(repo):
    case_id = uuid4()
    repo.create_case(CanonicalCase(id=case_id))
    
    question = ClarificationQuestion(
        case_id=case_id,
        semantic_key="test_key",
        current_wording="Wording 1",
        reason="reason"
    )
    repo.store_clarification_question(question)
    
    # Second insert with same key should fail unique constraint
    with pytest.raises(sqlite3.IntegrityError):
        question2 = ClarificationQuestion(
            case_id=case_id,
            semantic_key="test_key",
            current_wording="Wording 2",
            reason="reason"
        )
        repo.store_clarification_question(question2)
    
    # But updating wording is fine
    repo.update_clarification_question_wording(question.id, "Wording 2")
    
    cursor = repo.conn.cursor()
    cursor.execute("SELECT current_wording FROM clarification_questions WHERE question_id = ?", (str(question.id),))
    assert cursor.fetchone()[0] == "Wording 2"

def test_accepted_correction_supersession_and_atomicity(repo):
    case_id = uuid4()
    repo.create_case(CanonicalCase(id=case_id))
    
    # Directly insert a fact and version for setup
    fact_id = uuid4()
    v1_id = uuid4()
    prop_id = uuid4()
    cursor = repo.conn.cursor()
    cursor.execute("INSERT INTO propositions (proposition_id, case_id, kind, text, support_state, provenance_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)", (str(prop_id), str(case_id), "FACTUAL", "test", "UNASSESSED", "[]"))
    cursor.execute("INSERT INTO facts (fact_id, case_id) VALUES (?, ?)", (str(fact_id), str(case_id)))
    cursor.execute("INSERT INTO fact_versions (version_id, fact_id, proposition_id, status, created_at) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)", (str(v1_id), str(fact_id), str(prop_id), "ACCEPTED"))
    
    proposed_prop_id = uuid4()
    cursor.execute("INSERT INTO propositions (proposition_id, case_id, kind, text, support_state, provenance_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)", (str(proposed_prop_id), str(case_id), "FACTUAL", "test2", "UNASSESSED", "[]"))

    # Apply correction
    correction = Correction(
        id=uuid4(),
        target_fact_id=fact_id,
        previous_version_id=v1_id,
        proposed_proposition_id=proposed_prop_id,
        provenance=ProvenanceRef(source_id="test", source_type="user")
    )
    
    repo.apply_correction(case_id, correction, expected_revision=1)
    
    # Validate supersession
    cursor.execute("SELECT superseded_by FROM fact_versions WHERE version_id = ?", (str(v1_id),))
    assert cursor.fetchone()[0] == str(correction.id)
    
    cursor.execute("SELECT status FROM fact_versions WHERE version_id = ?", (str(correction.id),))
    assert cursor.fetchone()[0] == "ACCEPTED"
    
    # Ensure active version uniqueness index holds
    cursor.execute("SELECT COUNT(*) FROM fact_versions WHERE fact_id = ? AND superseded_by IS NULL", (str(fact_id),))
    assert cursor.fetchone()[0] == 1
    
    proposed_prop_id2 = uuid4()
    cursor.execute("INSERT INTO propositions (proposition_id, case_id, kind, text, support_state, provenance_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)", (str(proposed_prop_id2), str(case_id), "FACTUAL", "test3", "UNASSESSED", "[]"))
    # Force a failure in correction to check rollback
    correction2 = Correction(
        id=uuid4(),
        target_fact_id=fact_id,
        previous_version_id=correction.id,
        proposed_proposition_id=proposed_prop_id2,
        provenance=ProvenanceRef(source_id="test", source_type="user")
    )
    # Using wrong expected_revision will raise error and rollback
    with pytest.raises(StaleCaseRevisionError):
        repo.apply_correction(case_id, correction2, expected_revision=1)
    
    # Ensure transaction rolled back - new version shouldn't exist, old version shouldn't be superseded
    cursor.execute("SELECT superseded_by FROM fact_versions WHERE version_id = ?", (str(correction.id),))
    assert cursor.fetchone()[0] is None
    
    cursor.execute("SELECT COUNT(*) FROM fact_versions WHERE version_id = ?", (str(correction2.id),))
    assert cursor.fetchone()[0] == 0

def test_contradiction_survives_restart_and_scenario_isolation(repo, temp_db_path):
    case_id = uuid4()
    repo.create_case(CanonicalCase(id=case_id))
    
    contradiction = Contradiction(
        case_id=case_id,
        proposition_ids=[uuid4(), uuid4()],
        description="test",
        status="OPEN"
    )
    repo.store_contradiction(case_id, contradiction, expected_revision=1)
    
    scenario = ScenarioOverlay(
        base_case_id=case_id,
        scenario_type=ScenarioType.HYPOTHETICAL,
        assumptions=[uuid4()]
    )
    repo.store_scenario(scenario)
    
    repo.conn.close()
    
    conn = get_v2_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM contradictions WHERE case_id = ?", (str(case_id),))
    assert cursor.fetchone()[0] == 1
    
    cursor.execute("SELECT COUNT(*) FROM scenarios WHERE base_case_id = ?", (str(case_id),))
    assert cursor.fetchone()[0] == 1
    
    # Canonical revision should be 2 (create + contradiction, scenario didn't increment)
    cursor.execute("SELECT case_revision FROM cases WHERE case_id = ?", (str(case_id),))
    assert cursor.fetchone()[0] == 2
    conn.close()

def test_analysis_run_semantics(repo):
    case_id = uuid4()
    repo.create_case(CanonicalCase(id=case_id))
    
    run_id = uuid4()
    run = AnalysisRunMetadata(
        analysis_run_id=run_id,
        case_id=case_id,
        input_case_revision=1,
        status="PENDING"
    )
    repo.begin_analysis_run(run)
    
    repo.complete_analysis_run(run_id, "FAILED")
    
    cursor = repo.conn.cursor()
    cursor.execute("SELECT status FROM analysis_runs WHERE analysis_run_id = ?", (str(run_id),))
    assert cursor.fetchone()[0] == "FAILED"
    
    # Case itself is NOT failed
    cursor.execute("SELECT lifecycle_status FROM cases WHERE case_id = ?", (str(case_id),))
    assert cursor.fetchone()[0] != "FAILED"
    
    # Increment case revision
    repo.append_assertion(case_id, Assertion(case_id=case_id, source=AssertionSource.USER), expected_revision=1)
    
    # Stale analysis check
    cursor.execute("SELECT input_case_revision FROM analysis_runs WHERE analysis_run_id = ?", (str(run_id),))
    input_rev = cursor.fetchone()[0]
    cursor.execute("SELECT case_revision FROM cases WHERE case_id = ?", (str(case_id),))
    current_rev = cursor.fetchone()[0]
    assert input_rev < current_rev # Detects stale run

def test_data_path_independent_of_cwd(monkeypatch):
    from app.core.config import get_settings
    import tempfile
    
    settings = get_settings()
    path1 = settings.swaneeti_data_dir
    
    # Change working directory
    with tempfile.TemporaryDirectory() as td:
        old_cwd = os.getcwd()
        os.chdir(td)
        try:
            # Re-read settings
            settings_new = get_settings()
            path2 = settings_new.swaneeti_data_dir
            assert path1 == path2
        finally:
            os.chdir(old_cwd)

def test_foreign_cross_case_reference_fails_closed(repo):
    # Attempting to insert assertion for non-existent case fails
    assertion = Assertion(case_id=uuid4(), source=AssertionSource.USER)
    with pytest.raises(ValueError, match="Case not found"):
        repo.append_assertion(assertion.case_id, assertion, expected_revision=1)

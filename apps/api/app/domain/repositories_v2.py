import json
import sqlite3
from typing import Protocol, Optional, List
from uuid import UUID

from app.domain.models_v2 import (
    Assertion, CanonicalCase, ClarificationAnswer, ClarificationQuestion,
    Contradiction, Correction, Fact, FactVersion, Proposition, ScenarioOverlay,
    ProvenanceRef, AssertionSource, AssertionLifecycle
)
from app.domain.db_v2 import StaleCaseRevisionError


class AnalysisRunMetadata:
    def __init__(self, analysis_run_id: UUID, case_id: UUID, input_case_revision: int, status: str, provider: str = None, model: str = None, failure_type: str = None, research_status: str = None, started_at: str = None, completed_at: str = None, result_snapshot: str = None):
        self.analysis_run_id = analysis_run_id
        self.case_id = case_id
        self.input_case_revision = input_case_revision
        self.status = status
        self.provider = provider
        self.model = model
        self.failure_type = failure_type
        self.research_status = research_status
        self.started_at = started_at
        self.completed_at = completed_at
        self.result_snapshot = result_snapshot


class CanonicalCaseRepository(Protocol):
    def create_case(self, case: CanonicalCase) -> None: ...
    def get_case(self, case_id: UUID) -> Optional[CanonicalCase]: ...
    def list_cases(self) -> List[dict]: ...
    def append_assertion(self, case_id: UUID, assertion: Assertion, expected_revision: int) -> None: ...
    def apply_correction(self, case_id: UUID, correction: Correction, expected_revision: int) -> None: ...
    def store_clarification_question(self, question: ClarificationQuestion) -> None: ...
    def store_clarification_answer(self, case_id: UUID, answer: ClarificationAnswer, expected_revision: int) -> None: ...
    def store_contradiction(self, case_id: UUID, contradiction: Contradiction, expected_revision: int) -> None: ...
    def store_scenario(self, scenario: ScenarioOverlay) -> None: ...
    def begin_analysis_run(self, run: AnalysisRunMetadata) -> None: ...
    def complete_analysis_run(self, run_id: UUID, status: str, result_snapshot: str = None) -> None: ...
    def get_latest_analysis_run(self, case_id: UUID) -> Optional[AnalysisRunMetadata]: ...


class SqliteCanonicalCaseRepository(CanonicalCaseRepository):
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _increment_revision(self, cursor: sqlite3.Cursor, case_id: UUID, expected_revision: int) -> None:
        cursor.execute(
            "UPDATE cases SET case_revision = case_revision + 1 WHERE case_id = ? AND case_revision = ?",
            (str(case_id), expected_revision)
        )
        if cursor.rowcount == 0:
            # Check if case exists at all
            cursor.execute("SELECT case_revision FROM cases WHERE case_id = ?", (str(case_id),))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Case not found")
            raise StaleCaseRevisionError(f"Expected revision {expected_revision}, but got {row[0]}")

    def create_case(self, case: CanonicalCase) -> None:
        # Atomic creation transaction
        with self.conn:
            cursor = self.conn.cursor()
            
            cursor.execute("""
                INSERT INTO cases (case_id, title, lifecycle_status, created_at, updated_at, case_revision)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)
            """, (str(case.id), "New Case", "DRAFT"))
            
            # Persist assertions
            for assertion in case.assertions:
                cursor.execute("""
                    INSERT INTO assertions (assertion_id, case_id, source, lifecycle, provenance_json, created_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (str(assertion.id), str(case.id), assertion.source.value, assertion.lifecycle.value,
                      json.dumps([p.model_dump(mode='json') for p in assertion.provenance])))

    def get_case(self, case_id: UUID) -> Optional[CanonicalCase]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT case_id, case_revision FROM cases WHERE case_id = ?", (str(case_id),))
        row = cursor.fetchone()
        if not row:
            return None
            
        case = CanonicalCase(id=case_id)
        # We need case_revision for staleness check
        case.revision = row[1] # We can attach it directly to the model later or use it here
        
        # Hydrate assertions
        cursor.execute("SELECT assertion_id, source, lifecycle, provenance_json FROM assertions WHERE case_id = ?", (str(case_id),))
        for a_row in cursor.fetchall():
            prov_list = [ProvenanceRef(**p) for p in json.loads(a_row[3])]
            case.assertions.append(Assertion(
                id=UUID(a_row[0]),
                case_id=case_id,
                source=AssertionSource(a_row[1]),
                lifecycle=AssertionLifecycle(a_row[2]),
                provenance=prov_list
            ))
        
        return case

    def list_cases(self) -> List[dict]:
        # Lightweight summary
        cursor = self.conn.cursor()
        cursor.execute("SELECT case_id, title, lifecycle_status, case_revision, created_at FROM cases ORDER BY created_at DESC")
        return [
            {"case_id": row[0], "title": row[1], "status": row[2], "revision": row[3], "created_at": row[4]}
            for row in cursor.fetchall()
        ]

    def append_assertion(self, case_id: UUID, assertion: Assertion, expected_revision: int) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            self._increment_revision(cursor, case_id, expected_revision)
            
            cursor.execute("""
                INSERT INTO assertions (assertion_id, case_id, source, lifecycle, provenance_json, created_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (str(assertion.id), str(case_id), assertion.source.value, assertion.lifecycle.value,
                  json.dumps([p.model_dump(mode='json') for p in assertion.provenance])))

    def apply_correction(self, case_id: UUID, correction: Correction, expected_revision: int) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            self._increment_revision(cursor, case_id, expected_revision)
            
            # Supersede old version
            cursor.execute("""
                UPDATE fact_versions SET superseded_by = ? WHERE version_id = ?
            """, (str(correction.id), str(correction.previous_version_id)))

            # Create new version
            cursor.execute("""
                INSERT INTO fact_versions (version_id, fact_id, proposition_id, status, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (str(correction.id), str(correction.target_fact_id), str(correction.proposed_proposition_id), "ACCEPTED"))
            
            # Record correction
            cursor.execute("""
                INSERT INTO corrections (correction_id, case_id, target_fact_id, previous_version_id, proposed_proposition_id, provenance_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (str(correction.id), str(case_id), str(correction.target_fact_id), str(correction.previous_version_id), str(correction.proposed_proposition_id), correction.provenance.model_dump_json()))

    def store_clarification_question(self, question: ClarificationQuestion) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            # Does not increment case_revision since it's a derived/system-side query initially? Or maybe it does. Let's not increment here for now.
            cursor.execute("""
                INSERT INTO clarification_questions (question_id, case_id, semantic_key, current_wording, reason, status, resolution_ref_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (str(question.id), str(question.case_id), question.semantic_key, question.current_wording, question.reason, question.status.value, question.resolution_ref.model_dump_json() if question.resolution_ref else None))

    def update_clarification_question_wording(self, question_id: UUID, new_wording: str) -> None:
        with self.conn:
            self.conn.execute("UPDATE clarification_questions SET current_wording = ?, updated_at = CURRENT_TIMESTAMP WHERE question_id = ?", (new_wording, str(question_id)))

    def store_clarification_answer(self, case_id: UUID, answer: ClarificationAnswer, expected_revision: int) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            self._increment_revision(cursor, case_id, expected_revision)
            
            cursor.execute("""
                INSERT INTO clarification_answers (answer_id, question_id, case_id, text, disposition, timestamp)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (str(answer.id), str(answer.question_id), str(case_id), answer.text, answer.disposition.value))
            
            # Update question status
            cursor.execute("""
                UPDATE clarification_questions SET status = 'ANSWERED', updated_at = CURRENT_TIMESTAMP WHERE question_id = ?
            """, (str(answer.question_id),))

    def store_contradiction(self, case_id: UUID, contradiction: Contradiction, expected_revision: int) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            self._increment_revision(cursor, case_id, expected_revision)
            cursor.execute("""
                INSERT INTO contradictions (contradiction_id, case_id, description, status)
                VALUES (?, ?, ?, ?)
            """, (str(contradiction.id), str(case_id), contradiction.description, contradiction.status))

    def store_scenario(self, scenario: ScenarioOverlay) -> None:
        with self.conn:
            # Scenarios do not mutate canonical facts, they don't increment revision
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO scenarios (scenario_id, base_case_id, scenario_type)
                VALUES (?, ?, ?)
            """, (str(scenario.id), str(scenario.base_case_id), scenario.scenario_type.value))

    def begin_analysis_run(self, run: AnalysisRunMetadata) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO analysis_runs (analysis_run_id, case_id, input_case_revision, status, provider, model, failure_type, research_status, started_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (str(run.analysis_run_id), str(run.case_id), run.input_case_revision, run.status, run.provider, run.model, run.failure_type, run.research_status))

    def complete_analysis_run(self, run_id: UUID, status: str, result_snapshot: str = None) -> None:
        with self.conn:
            cursor = self.conn.cursor()
            if result_snapshot:
                cursor.execute("""
                    UPDATE analysis_runs SET status = ?, completed_at = CURRENT_TIMESTAMP, result_snapshot = ? WHERE analysis_run_id = ?
                """, (status, result_snapshot, str(run_id)))
            else:
                cursor.execute("""
                    UPDATE analysis_runs SET status = ?, completed_at = CURRENT_TIMESTAMP WHERE analysis_run_id = ?
                """, (status, str(run_id)))

    def get_latest_analysis_run(self, case_id: UUID) -> Optional[AnalysisRunMetadata]:
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT analysis_run_id, input_case_revision, status, provider, model, failure_type, research_status, started_at, completed_at, result_snapshot
            FROM analysis_runs
            WHERE case_id = ?
            ORDER BY started_at DESC, rowid DESC LIMIT 1
        """, (str(case_id),))
        row = cursor.fetchone()
        if not row:
            return None
        return AnalysisRunMetadata(
            analysis_run_id=UUID(row[0]),
            case_id=case_id,
            input_case_revision=row[1],
            status=row[2],
            provider=row[3],
            model=row[4],
            failure_type=row[5],
            research_status=row[6],
            started_at=row[7],
            completed_at=row[8],
            result_snapshot=row[9]
        )


class IdempotencyRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_record(self, key: str) -> dict | None:
        cursor = self.conn.execute("SELECT * FROM idempotency_records WHERE key = ?", (key,))
        row = cursor.fetchone()
        if not row: return None
        return dict(zip([column[0] for column in cursor.description], row))
        
    def acquire_lock(self, key: str, operation: str, fingerprint: str) -> bool:
        try:
            self.conn.execute(
                "INSERT INTO idempotency_records (key, operation, request_fingerprint) VALUES (?, ?, ?)",
                (key, operation, fingerprint)
            )
            return True
        except sqlite3.IntegrityError:
            return False
            
    def complete_record(self, key: str, status: int, payload: str) -> None:
        self.conn.execute(
            "UPDATE idempotency_records SET response_status = ?, response_payload = ?, completed_at = CURRENT_TIMESTAMP WHERE key = ?",
            (status, payload, key)
        )


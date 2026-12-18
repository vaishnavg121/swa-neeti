import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Protocol, Optional, List
from uuid import UUID

from app.domain.models_v2 import (
    Assertion, CanonicalCase, ClarificationAnswer, ClarificationQuestion,
    Contradiction, Correction, Fact, FactVersion, Proposition, ScenarioOverlay,
    ProvenanceRef, AssertionSource, AssertionLifecycle
)
from app.domain.db_v2 import StaleCaseRevisionError
from app.domain.postgres import PostgresDatabase

# Owner of everything on an installation without accounts.
LOCAL_OWNER = "local"
ANALYSIS_LEASE_SECONDS = 45


@contextmanager
def transaction(conn, *, immediate: bool = False):
    """All-or-nothing write on either database. SQLite runs in autocommit mode, so BEGIN is explicit."""
    if hasattr(conn, "transaction"):
        with conn.transaction():
            yield
        return
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
    with conn:
        yield


def _overview(result_snapshot: str) -> str:
    """The few values the case library shows, taken from a full result."""
    data = json.loads(result_snapshot)
    missing = data.get("missing_facts") or []
    return json.dumps({
        "case_summary": data.get("case_summary"),
        "needs_input": any(str(f.get("status", "")).lower() == "missing" for f in missing),
        "open_questions": len(missing),
        "issue_count": len(data.get("legal_issues") or []),
        "authority_count": len(data.get("retrieved_authorities") or []),
        "follow_up_count": len(data.get("follow_ups") or []),
    })


class AnalysisRunMetadata:
    def __init__(self, analysis_run_id: UUID, case_id: UUID, input_case_revision: int, status: str, provider: str = None, model: str = None, failure_type: str = None, research_status: str = None, started_at: str = None, completed_at: str = None, result_snapshot: str = None, failure_detail: str = None, events_json: str = None, diagnostics_json: str = None, retrieval_json: str = None, lease_expires_at: str | None = None):
        self.retrieval_json = retrieval_json
        self.failure_detail = failure_detail
        self.events_json = events_json
        self.diagnostics_json = diagnostics_json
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
        self.lease_expires_at = lease_expires_at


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


def _library_status(run_status: Optional[str], overview: dict) -> str:
    """Same mapping the case detail uses, so the library never disagrees with the workspace."""
    if not run_status:
        return "draft"
    if run_status == "COMPLETED":
        return "needs_clarification" if overview.get("needs_input") else "analyzed"
    return {"RUNNING": "analyzing", "FAILED": "failed", "PARTIAL": "partial", "INTERRUPTED": "interrupted"}.get(run_status, "draft")


class SqliteCanonicalCaseRepository(CanonicalCaseRepository):
    """One person's cases. Works on SQLite and, through PostgresDatabase, on PostgreSQL.

    Every lookup by case id also requires the owner, so a case that belongs to someone else
    looks exactly like a case that does not exist.
    """

    def __init__(self, conn, owner_id: str = LOCAL_OWNER):
        self.conn = conn
        self.owner_id = owner_id

    def _transaction(self):
        return transaction(self.conn)

    @contextmanager
    def lock_case(self, case_id: UUID):
        """Hold the case row across the active-run check and any new run insertion."""
        with transaction(self.conn, immediate=True):
            suffix = " FOR UPDATE" if isinstance(self.conn, PostgresDatabase) else ""
            self.conn.execute(
                f"SELECT case_revision FROM cases WHERE case_id = ? AND owner_id = ?{suffix}",
                (str(case_id), self.owner_id),
            )
            yield

    def _increment_revision(self, cursor, case_id: UUID, expected_revision: int) -> None:
        cursor.execute(
            "UPDATE cases SET case_revision = case_revision + 1 WHERE case_id = ? AND owner_id = ? AND case_revision = ?",
            (str(case_id), self.owner_id, expected_revision)
        )
        if cursor.rowcount == 0:
            # Check if case exists at all
            cursor.execute("SELECT case_revision FROM cases WHERE case_id = ? AND owner_id = ?", (str(case_id), self.owner_id))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Case not found")
            raise StaleCaseRevisionError(f"Expected revision {expected_revision}, but got {row[0]}")

    def create_case(self, case: CanonicalCase) -> None:
        # Atomic creation transaction
        with self._transaction():
            cursor = self.conn.cursor()
            
            cursor.execute("""
                INSERT INTO cases (case_id, owner_id, title, lifecycle_status, created_at, updated_at, case_revision)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)
            """, (str(case.id), self.owner_id, "New Case", "DRAFT"))
            
            # Persist assertions
            for assertion in case.assertions:
                cursor.execute("""
                    INSERT INTO assertions (assertion_id, case_id, source, lifecycle, provenance_json, created_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (str(assertion.id), str(case.id), assertion.source.value, assertion.lifecycle.value,
                      json.dumps([p.model_dump(mode='json') for p in assertion.provenance])))

    def get_case(self, case_id: UUID) -> Optional[CanonicalCase]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT case_id, case_revision FROM cases WHERE case_id = ? AND owner_id = ?", (str(case_id), self.owner_id))
        row = cursor.fetchone()
        if not row:
            return None
            
        case = CanonicalCase(id=case_id)
        # We need case_revision for staleness check
        case.revision = row[1] # We can attach it directly to the model later or use it here
        
        # Hydrate assertions
        cursor.execute("SELECT assertion_id, source, lifecycle, provenance_json FROM assertions WHERE case_id = ? ORDER BY rowid", (str(case_id),))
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
        """Case library rows: title, short description, latest run status, counts from current results."""
        rows = self.conn.execute("""
            SELECT c.case_id, c.title, c.lifecycle_status, c.case_revision, c.created_at, c.updated_at, c.summary, c.pinned, c.archived,
                   (SELECT status FROM analysis_runs r WHERE r.case_id = c.case_id ORDER BY rowid DESC LIMIT 1) AS run_status,
                   (SELECT overview_json FROM analysis_runs r WHERE r.case_id = c.case_id AND result_snapshot IS NOT NULL ORDER BY (status IN ('COMPLETED', 'PARTIAL')) DESC, rowid DESC LIMIT 1) AS overview,
                   (SELECT input_case_revision FROM analysis_runs r WHERE r.case_id = c.case_id AND result_snapshot IS NOT NULL ORDER BY (status IN ('COMPLETED', 'PARTIAL')) DESC, rowid DESC LIMIT 1) AS shown_revision,
                   (SELECT provenance_json FROM assertions a WHERE a.case_id = c.case_id AND a.source = 'USER' ORDER BY rowid ASC LIMIT 1) AS intake
            FROM cases c WHERE c.owner_id = ? ORDER BY c.pinned DESC, COALESCE(c.updated_at, c.created_at) DESC, c.rowid DESC
        """, (self.owner_id,)).fetchall()
        result = []
        for row in rows:
            overview = json.loads(row[10]) if row[10] else {}
            if not overview and row[11] is not None:  # results saved before overviews existed
                run = self.get_latest_snapshot_run(UUID(row[0]))
                try:
                    overview = json.loads(_overview(run.result_snapshot)) if run else {}
                except ValueError:
                    overview = {}
            intake = ""
            if row[12]:
                try:
                    intake = (json.loads(row[12]) or [{}])[0].get("exact_text") or ""
                except (ValueError, IndexError, AttributeError):
                    intake = ""
            result.append({
                "case_id": row[0],
                "title": row[1] if row[1] and row[1] != "New Case" else None,
                "pinned": bool(row[7]),
                "archived": bool(row[8]),
                "status": _library_status(row[9], overview),
                "revision": row[3],
                "created_at": row[4],
                "updated_at": row[5],
                "summary": row[6] or overview.get("case_summary"),
                "run_status": row[9],
                "intake_snippet": intake[:240],
                "open_questions": overview.get("open_questions", 0),
                "issue_count": overview.get("issue_count", 0),
                "authority_count": overview.get("authority_count", 0),
                "follow_up_count": overview.get("follow_up_count", 0),
                "stale": bool(row[11] is not None and row[11] < row[3]),
            })
        return result

    def append_assertion(self, case_id: UUID, assertion: Assertion, expected_revision: int) -> None:
        self.record_user_input(case_id, [assertion], expected_revision)

    def record_user_input(self, case_id: UUID, assertions: list[Assertion], expected_revision: int, run_id: UUID | None = None, result_snapshot: str | None = None) -> None:
        """Append assertions (one revision step) and, optionally, the matching workspace snapshot.

        Everything happens in one transaction, so a batch of answers is either saved completely
        or not at all, and the workspace can never show an answer the case record lacks.
        """
        with self._transaction():
            cursor = self.conn.cursor()
            if assertions:
                self._increment_revision(cursor, case_id, expected_revision)
            cursor.execute("UPDATE cases SET updated_at = CURRENT_TIMESTAMP WHERE case_id = ? AND owner_id = ?", (str(case_id), self.owner_id))
            for assertion in assertions:
                cursor.execute("""
                    INSERT INTO assertions (assertion_id, case_id, source, lifecycle, provenance_json, created_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (str(assertion.id), str(case_id), assertion.source.value, assertion.lifecycle.value,
                      json.dumps([p.model_dump(mode='json') for p in assertion.provenance])))
            if run_id is not None and result_snapshot is not None:
                cursor.execute("UPDATE analysis_runs SET result_snapshot = ?, overview_json = ? WHERE analysis_run_id = ? AND case_id = ?", (result_snapshot, _overview(result_snapshot), str(run_id), str(case_id)))

    def apply_correction(self, case_id: UUID, correction: Correction, expected_revision: int) -> None:
        with self._transaction():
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
        with self._transaction():
            cursor = self.conn.cursor()
            # Does not increment case_revision since it's a derived/system-side query initially? Or maybe it does. Let's not increment here for now.
            cursor.execute("""
                INSERT INTO clarification_questions (question_id, case_id, semantic_key, current_wording, reason, status, resolution_ref_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (str(question.id), str(question.case_id), question.semantic_key, question.current_wording, question.reason, question.status.value, question.resolution_ref.model_dump_json() if question.resolution_ref else None))

    def update_clarification_question_wording(self, question_id: UUID, new_wording: str) -> None:
        with self._transaction():
            self.conn.execute("UPDATE clarification_questions SET current_wording = ?, updated_at = CURRENT_TIMESTAMP WHERE question_id = ?", (new_wording, str(question_id)))

    def store_clarification_answer(self, case_id: UUID, answer: ClarificationAnswer, expected_revision: int) -> None:
        with self._transaction():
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
        with self._transaction():
            cursor = self.conn.cursor()
            self._increment_revision(cursor, case_id, expected_revision)
            cursor.execute("""
                INSERT INTO contradictions (contradiction_id, case_id, description, status)
                VALUES (?, ?, ?, ?)
            """, (str(contradiction.id), str(case_id), contradiction.description, contradiction.status))

    def store_scenario(self, scenario: ScenarioOverlay) -> None:
        with self._transaction():
            # Scenarios do not mutate canonical facts, they don't increment revision
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO scenarios (scenario_id, base_case_id, scenario_type)
                VALUES (?, ?, ?)
            """, (str(scenario.id), str(scenario.base_case_id), scenario.scenario_type.value))

    def begin_analysis_run(self, run: AnalysisRunMetadata, *, leased: bool = False, usage_event_id: str | None = None, start_key: str | None = None) -> None:
        with self._transaction():
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO analysis_runs (analysis_run_id, case_id, input_case_revision, status, provider, model, failure_type, research_status, started_at, lease_expires_at, usage_event_id, start_key)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?, ?, ?)
            """, (
                str(run.analysis_run_id), str(run.case_id), run.input_case_revision, run.status,
                run.provider, run.model, run.failure_type, run.research_status,
                self._new_lease_expiration() if leased else None, usage_event_id, start_key,
            ))

    def complete_analysis_run(self, run_id: UUID, status: str, result_snapshot: str = None, failure_type: str = None, failure_detail: str = None, events_json: str = None, diagnostics_json: str = None, research_status: str = None, retrieval_json: str = None) -> bool:
        """Settle an unfinished run once and return its unused quota in the same transaction."""
        sets = ["status = ?", "completed_at = CURRENT_TIMESTAMP"]
        params: list = [status]
        for column, value in (("result_snapshot", result_snapshot), ("overview_json", _overview(result_snapshot) if result_snapshot else None), ("failure_type", failure_type), ("failure_detail", failure_detail),
                              ("events_json", events_json), ("diagnostics_json", diagnostics_json), ("research_status", research_status), ("retrieval_json", retrieval_json)):
            if value is not None:
                sets.append(f"{column} = ?")
                params.append(value)
        params.append(str(run_id))
        with self._transaction():
            rows = self.conn.execute(
                f"""UPDATE analysis_runs SET {', '.join(sets)}
                    WHERE analysis_run_id = ? AND status IN ('RUNNING', 'PENDING', 'PLANNED')
                    RETURNING usage_event_id""",
                params,
            ).fetchall()
            if status in ("FAILED", "INTERRUPTED"):
                self._refund_analysis_usage(rows)
            return bool(rows)

    def checkpoint_analysis_run(self, run_id: UUID, result_snapshot: str, events_json: str | None = None, retrieval_json: str | None = None) -> bool:
        """Persist validated partial results of a still-running analysis."""
        with self._transaction():
            cursor = self.conn.execute(
                "UPDATE analysis_runs SET result_snapshot = ?, overview_json = ?, events_json = COALESCE(?, events_json), retrieval_json = COALESCE(?, retrieval_json) WHERE analysis_run_id = ? AND status = 'RUNNING'",
                (result_snapshot, _overview(result_snapshot), events_json, retrieval_json, str(run_id)),
            )
            return cursor.rowcount > 0

    def update_run_retrieval(self, run_id: UUID, retrieval_json: str) -> None:
        with self._transaction():
            self.conn.execute("UPDATE analysis_runs SET retrieval_json = ? WHERE analysis_run_id = ?", (retrieval_json, str(run_id)))

    def update_run_snapshot(self, run_id: UUID, result_snapshot: str) -> None:
        """Workspace updates (follow-ups, clarifications) on the run that owns the current results."""
        with self._transaction():
            self.conn.execute("UPDATE analysis_runs SET result_snapshot = ?, overview_json = ? WHERE analysis_run_id = ?", (result_snapshot, _overview(result_snapshot), str(run_id)))

    @staticmethod
    def _new_lease_expiration() -> str:
        return (datetime.now(timezone.utc) + timedelta(seconds=ANALYSIS_LEASE_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")

    def renew_analysis_lease(self, run_id: UUID) -> bool:
        with self._transaction():
            cursor = self.conn.execute(
                "UPDATE analysis_runs SET lease_expires_at = ? WHERE analysis_run_id = ? AND status = 'RUNNING' AND lease_expires_at > CURRENT_TIMESTAMP",
                (self._new_lease_expiration(), str(run_id)),
            )
            return cursor.rowcount > 0

    def _refund_analysis_usage(self, rows: list) -> None:
        receipts = [(event_id,) for (event_id,) in rows if event_id]
        for receipt in receipts:
            self.conn.execute("DELETE FROM usage_events WHERE event_id = ? AND kind = 'analysis'", receipt)

    def interrupt_orphaned_runs(self, case_id: UUID | None = None) -> int:
        """Recover expired leases without interrupting another deployment's live runs."""
        case_filter = " AND case_id = ?" if case_id is not None else ""
        with self._transaction():
            rows = self.conn.execute(
                f"""UPDATE analysis_runs
                    SET status = 'INTERRUPTED', failure_type = COALESCE(failure_type, 'PROCESS_RESTART'), completed_at = CURRENT_TIMESTAMP
                    WHERE status IN ('RUNNING', 'PENDING', 'PLANNED')
                      AND (lease_expires_at <= CURRENT_TIMESTAMP OR lease_expires_at IS NULL){case_filter}
                    RETURNING usage_event_id""",
                (str(case_id),) if case_id is not None else (),
            ).fetchall()
            self._refund_analysis_usage(rows)
            return len(rows)

    _RUN_COLUMNS = "analysis_run_id, input_case_revision, status, provider, model, failure_type, research_status, started_at, completed_at, result_snapshot, failure_detail, events_json, diagnostics_json, retrieval_json, lease_expires_at"

    def _run_from_row(self, case_id: UUID, row) -> AnalysisRunMetadata:
        return AnalysisRunMetadata(
            analysis_run_id=UUID(row[0]), case_id=case_id, input_case_revision=row[1], status=row[2], provider=row[3], model=row[4],
            failure_type=row[5], research_status=row[6], started_at=row[7], completed_at=row[8], result_snapshot=row[9],
            failure_detail=row[10], events_json=row[11], diagnostics_json=row[12], retrieval_json=row[13], lease_expires_at=row[14],
        )

    def get_latest_analysis_run(self, case_id: UUID) -> Optional[AnalysisRunMetadata]:
        # rowid is monotonic insertion order; timestamps have one-second resolution and
        # previously let a failed run shadow a retry created in the same second.
        row = self.conn.execute(f"SELECT {self._RUN_COLUMNS} FROM analysis_runs WHERE case_id = ? ORDER BY rowid DESC LIMIT 1", (str(case_id),)).fetchone()
        return self._run_from_row(case_id, row) if row else None

    def get_unfinished_analysis_run(self, case_id: UUID) -> Optional[AnalysisRunMetadata]:
        row = self.conn.execute(
            f"SELECT {self._RUN_COLUMNS} FROM analysis_runs WHERE case_id = ? AND status IN ('RUNNING', 'PENDING', 'PLANNED') ORDER BY rowid DESC LIMIT 1",
            (str(case_id),),
        ).fetchone()
        return self._run_from_row(case_id, row) if row else None

    def get_analysis_run_by_start_key(self, case_id: UUID, start_key: str) -> Optional[AnalysisRunMetadata]:
        row = self.conn.execute(
            f"SELECT {self._RUN_COLUMNS} FROM analysis_runs WHERE case_id = ? AND start_key = ?",
            (str(case_id), start_key),
        ).fetchone()
        return self._run_from_row(case_id, row) if row else None

    def get_analysis_run(self, case_id: UUID, run_id: UUID) -> Optional[AnalysisRunMetadata]:
        row = self.conn.execute(f"SELECT {self._RUN_COLUMNS} FROM analysis_runs WHERE case_id = ? AND analysis_run_id = ?", (str(case_id), str(run_id))).fetchone()
        return self._run_from_row(case_id, row) if row else None

    def get_latest_snapshot_run(self, case_id: UUID) -> Optional[AnalysisRunMetadata]:
        """The run whose results the workspace shows.

        Prefer the newest run that finished (COMPLETED or PARTIAL): a re-run in progress, or one
        interrupted part-way, must not replace the last complete results with a half-built
        checkpoint. Only when no run ever finished is the newest checkpoint used.
        """
        row = self.conn.execute(f"SELECT {self._RUN_COLUMNS} FROM analysis_runs WHERE case_id = ? AND result_snapshot IS NOT NULL AND status IN ('COMPLETED', 'PARTIAL') ORDER BY rowid DESC LIMIT 1", (str(case_id),)).fetchone()
        if row is None:
            row = self.conn.execute(f"SELECT {self._RUN_COLUMNS} FROM analysis_runs WHERE case_id = ? AND result_snapshot IS NOT NULL ORDER BY rowid DESC LIMIT 1", (str(case_id),)).fetchone()
        return self._run_from_row(case_id, row) if row else None

    def set_case_summary(self, case_id: UUID, summary: str | None, title: str | None = None, *, expected_revision: int | None = None) -> None:
        """Store derived text. A title the user chose is never replaced by a derived one."""
        with self._transaction():
            self.conn.execute("""
                UPDATE cases SET summary = ?, title = CASE WHEN ? IS NOT NULL AND title_source != 'user' THEN ? ELSE title END,
                                 updated_at = CURRENT_TIMESTAMP WHERE case_id = ? AND owner_id = ?
                                 AND case_revision = COALESCE(?, case_revision)
            """, (summary, title, title, str(case_id), self.owner_id, expected_revision))

    def get_case_controls(self, case_id: UUID) -> dict:
        row = self.conn.execute("SELECT title, pinned, archived FROM cases WHERE case_id = ? AND owner_id = ?", (str(case_id), self.owner_id)).fetchone()
        if not row:
            return {"title": None, "pinned": False, "archived": False}
        return {"title": row[0] if row[0] != "New Case" else None, "pinned": bool(row[1]), "archived": bool(row[2])}

    def update_case_controls(self, case_id: UUID, title: str | None = None, pinned: bool | None = None, archived: bool | None = None) -> None:
        """Library settings only: the case revision and its recency are untouched."""
        sets: list[str] = []
        params: list = []
        if title is not None:
            sets += ["title = ?", "title_source = 'user'"]
            params.append(title)
        if pinned is not None:
            sets.append("pinned = ?")
            params.append(int(pinned))
        if archived is not None:
            sets.append("archived = ?")
            params.append(int(archived))
        if sets:
            with self._transaction():
                self.conn.execute(f"UPDATE cases SET {', '.join(sets)} WHERE case_id = ? AND owner_id = ?", [*params, str(case_id), self.owner_id])

    def delete_case(self, case_id: UUID) -> bool:
        """Permanently remove a case and everything stored for it in this database."""
        key = str(case_id)
        owned = "SELECT {column} FROM {table} WHERE case_id = ?"
        with self._transaction():
            cursor = self.conn.cursor()
            cursor.execute("SELECT 1 FROM cases WHERE case_id = ? AND owner_id = ?", (key, self.owner_id))
            if not cursor.fetchone():
                return False
            cursor.execute("DELETE FROM contradiction_propositions WHERE contradiction_id IN (" + owned.format(column="contradiction_id", table="contradictions") + ")", (key,))
            cursor.execute("DELETE FROM scenario_assumptions WHERE scenario_id IN (SELECT scenario_id FROM scenarios WHERE base_case_id = ?)", (key,))
            cursor.execute("DELETE FROM scenarios WHERE base_case_id = ?", (key,))
            cursor.execute("DELETE FROM assertion_propositions WHERE assertion_id IN (" + owned.format(column="assertion_id", table="assertions") + ")", (key,))
            cursor.execute("DELETE FROM corrections WHERE case_id = ?", (key,))
            cursor.execute("DELETE FROM fact_versions WHERE fact_id IN (" + owned.format(column="fact_id", table="facts") + ")", (key,))
            for table in ("clarification_answers", "clarification_questions", "contradictions", "facts", "propositions", "assertions", "analysis_runs"):
                cursor.execute(f"DELETE FROM {table} WHERE case_id = ?", (key,))
            # Saved responses used for retry protection contain case text.
            cursor.execute("DELETE FROM idempotency_records WHERE response_payload LIKE ?", (f"%{key}%",))
            cursor.execute("DELETE FROM cases WHERE case_id = ?", (key,))
            return cursor.rowcount > 0

    def touch_case(self, case_id: UUID) -> None:
        with self._transaction():
            self.conn.execute("UPDATE cases SET updated_at = CURRENT_TIMESTAMP WHERE case_id = ? AND owner_id = ?", (str(case_id), self.owner_id))


class IdempotencyRepository:
    """Remembers finished requests so a retry is not carried out twice. Keys are private to their owner."""

    def __init__(self, conn, owner_id: str = LOCAL_OWNER):
        self.conn = conn
        self.owner_id = owner_id

    def _key(self, key: str) -> str:
        return key if self.owner_id == LOCAL_OWNER else f"{self.owner_id}:{key}"

    def get_record(self, key: str) -> dict | None:
        cursor = self.conn.execute("SELECT * FROM idempotency_records WHERE key = ?", (self._key(key),))
        row = cursor.fetchone()
        return dict(zip([column[0] for column in cursor.description], row)) if row else None

    def acquire_lock(self, key: str, operation: str, fingerprint: str) -> bool:
        with transaction(self.conn):
            cursor = self.conn.execute(
                "INSERT INTO idempotency_records (key, owner_id, operation, request_fingerprint) VALUES (?, ?, ?, ?) ON CONFLICT (key) DO NOTHING",
                (self._key(key), self.owner_id, operation, fingerprint),
            )
            return cursor.rowcount == 1

    def release(self, key: str) -> None:
        """Forget an unfinished key so the client can retry after a failed request."""
        with transaction(self.conn):
            self.conn.execute("DELETE FROM idempotency_records WHERE key = ? AND response_payload IS NULL", (self._key(key),))

    def complete_record(self, key: str, status: int, payload: str) -> None:
        with transaction(self.conn):
            self.conn.execute(
                "UPDATE idempotency_records SET response_status = ?, response_payload = ?, completed_at = CURRENT_TIMESTAMP WHERE key = ?",
                (status, payload, self._key(key)),
            )

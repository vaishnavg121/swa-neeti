"""Case application service: the only code that mutates canonical case state.

Canonical truth is the append-only assertion log in ``cases_v2.sqlite3`` (what the user said,
when, and in what capacity). Derived research is stored as a snapshot on an AnalysisRun.
Workspace interactions that do not change canonical truth (answers to questions,
hypotheticals) are recorded on the run that owns the current results; interactions that do
(new facts, corrections, clarification answers) append an assertion, bump the case
revision and mark the derived analysis stale.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from app.agent.graph import IntakeFailedError, event, execute_analysis
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.nodes import CASE_DOCUMENTS, case_documents_text
from app.agent.research_nodes import LLMBasedFollowUpAnswerer
from app.agent.adversarial import AdversarialReasoningService
from app.agent.routing.router import bind_call_sink
from app.core.config import get_settings
from app.domain.accounts import UsageLimitError
from app.domain.execution import run_database
from app.domain.models import (
    AnalysisRunInfo, CaseState, CaseStatus, ClarificationRecord, Correction, FactStatus, FactVersion,
    FollowUpExchange, LegalAuthority, MaterialFact,
)
from app.domain.models_v2 import Assertion, AssertionLifecycle, AssertionSource, CanonicalCase, ProvenanceRef
from app.domain.repositories_v2 import AnalysisRunMetadata, SqliteCanonicalCaseRepository
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler
from app.providers.base import LLMProvider, LLMProviderError
from app.agent.routing.provider import ProviderException
from app.schemas.events import AgentStreamEvent, StreamEventType
from app.services.analysis_jobs import AnalysisJob, get_job_manager
from app.services.provider_keys import ANALYSIS_WARNING, ANSWER_WARNING, ProviderKeyService, model_use
from app.services.cases import CaseNotFoundError, CaseNotReadyError, ClarificationQuestionNotFoundError

logger = logging.getLogger("app.services.cases_v2")

UNKNOWN_ANSWERS = {"i don't know", "i dont know", "i do not know", "don't know", "dont know", "not sure", "unknown", "no idea", "unsure", "can't remember", "cannot remember", "i don't remember"}
DECLINED_ANSWERS = {"prefer not to say", "decline", "declined", "i decline", "skip", "i'd rather not say", "rather not say"}

FAILURE_MESSAGES = {
    "TIMEOUT": "The research model did not respond in time.",
    "DEADLINE_EXCEEDED": "The analysis exceeded its time limit.",
    "RATE_LIMIT": "The research provider is rate limiting requests.",
    "AUTHENTICATION": "The inference provider rejected the configured API key.",
    "MODEL_UNAVAILABLE": "The configured research models are not available at the provider.",
    "UNAVAILABLE": "The research provider is temporarily unavailable.",
    "MALFORMED_OUTPUT": "The research model returned output that could not be validated.",
    "SCHEMA_VALIDATION_FAILURE": "The research model returned output that could not be validated.",
    "TRUNCATED": "The research model's answer was cut off before completion.",
    "QUOTA_EXHAUSTED": "Swa.Neeti has used its free research capacity for today. It renews at 5:30 AM India time.",
    "PROCESS_RESTART": "The analysis was interrupted because the server restarted.",
}


class AnalysisInProgressError(RuntimeError):
    pass


class AnalysisLeaseLost(RuntimeError):
    pass


class QuestionClosedError(ClarificationQuestionNotFoundError):
    """One or more answers refer to questions that are no longer open."""

    def __init__(self, question_ids: list[str]):
        super().__init__(", ".join(question_ids))
        self.question_ids = question_ids


_SNAPSHOT_EXCLUDE = {"case_id", "raw_intake", "original_description", "run", "title", "pinned", "archived", "suggested_title"}


def _merge_side_conversation(state: CaseState, exchanges: list[FollowUpExchange], authorities: list[LegalAuthority]) -> CaseState:
    """A copy of ``state`` that also holds exchanges recorded elsewhere (no duplicates)."""
    known_exchanges = {item.id for item in state.follow_ups}
    known_authorities = {item.id for item in state.retrieved_authorities}
    new_exchanges = [item for item in exchanges if item.id not in known_exchanges]
    new_authorities = [item for item in authorities if item.id not in known_authorities]
    if not new_exchanges and not new_authorities:
        return state
    return state.model_copy(update={"follow_ups": state.follow_ups + new_exchanges, "retrieved_authorities": state.retrieved_authorities + new_authorities})


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower().replace("’", "'"))


def classify_follow_up(text: str) -> str:
    """Deterministic routing of free text when the user did not choose an intent.

    Conservative: anything phrased as a question is answered read-only; only explicit
    corrections and statements mutate the case; "what if" never does.
    """
    t = _norm(text)
    if t.rstrip(".!") in UNKNOWN_ANSWERS or t.rstrip(".!") in DECLINED_ANSWERS:
        return "unknown_answer"
    if re.match(r"^(what if|suppose|supposing|hypothetically|imagine|assume|assuming|if the)\b", t) or "hypothetically" in t:
        return "hypothetical"
    if re.match(r"^(correction|correct:|actually|to correct|i made a mistake|small correction|update:)", t) or re.search(r"\b(not|instead of)\s+(rs\.?|₹|inr)?\s?[\d,]+", t):
        return "correct_fact"
    if t.endswith("?") or re.match(r"^(why|what|how|which|who|when|where|is|are|can|could|should|would|does|do|did|will|explain|tell me|summari[sz]e|list)\b", t):
        if any(w in t for w in ("section", "provision", "act", "statute")):
            return "statute_question"
        if any(w in t for w in ("judgment", "precedent", "court", "case law", "ruling")):
            return "precedent_question"
        if any(w in t for w in ("evidence", "document", "receipt", "invoice", "proof")):
            return "evidence_question"
        if any(w in t for w in ("missing", "need from me", "else do you need", "information")):
            return "missing_information"
        return "case_assessment"
    return "add_fact"


MUTATING_INTENTS = {"add_fact", "correct_fact"}


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text) if len(n.replace(",", "")) >= 2}


def _words(text: str) -> set[str]:
    stop = {"the", "a", "an", "was", "were", "is", "and", "of", "to", "for", "not", "rs", "inr", "by", "on", "in", "my", "his", "her", "their", "correction", "actually", "that", "it"}
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in stop}


def find_correction_target(text: str, facts: list[MaterialFact]) -> MaterialFact | None:
    """Pick the active fact a correction most plausibly replaces, or None when unclear."""
    candidates = [f for f in facts if f.status != FactStatus.SUPERSEDED]
    nums, words = _numbers(text), _words(text)
    best, best_score = None, 0.0
    for fact in candidates:
        shared_nums = len(nums & _numbers(fact.statement))
        shared_words = len(words & _words(fact.statement))
        score = shared_nums * 3 + shared_words
        if score > best_score:
            best, best_score = fact, score
    # Require a numeric anchor or substantial wording overlap; otherwise do not guess.
    if best is None:
        return None
    if len(nums & _numbers(best.statement)) >= 1 or best_score >= 4:
        return best
    return None


def _assertion_text(assertion: Assertion) -> tuple[str, str] | None:
    for p in assertion.provenance:
        if p.exact_text:
            return p.source_type, p.exact_text
    return None


def compose_intake(canonical_case: CanonicalCase) -> tuple[str, str]:
    """The original description, and the same text followed by later updates in chronological order."""
    original: list[str] = []
    updates: list[str] = []
    for assertion in canonical_case.assertions:
        if assertion.source != AssertionSource.USER or assertion.lifecycle != AssertionLifecycle.ACTIVE:
            continue
        item = _assertion_text(assertion)
        if not item:
            continue
        source_type, text = item
        if source_type == "user":
            if text.startswith("Intent: "):  # legacy follow-up format
                updates.append(text.replace("Intent: ", "").replace("\nText: ", ": "))
            else:
                original.append(text)
        else:
            updates.append(text)
    body = description = "\n\n".join(original) or "No intake found."
    if updates:
        body += "\n\nLATER UPDATES FROM THE USER (these take precedence over the description above where they conflict):\n" + "\n".join(f"- {u}" for u in updates)
    return description, body


class CaseApplicationService:
    def __init__(self, repository: SqliteCanonicalCaseRepository, provider: LLMProvider, retrieval_tool: RestrictedLegalRetrievalTool | None = None, adversarial_service: AdversarialReasoningService | None = None, reasoning_graph_builder: CaseReasoningGraphBuilder | None = None, graph_validator: CaseReasoningGraphValidator | None = None, fact_reconciler: DocumentFactReconciler | None = None, analysis_deadline_seconds: float = 600.0, usage=None, provider_keys: ProviderKeyService | None = None):
        self.usage = usage
        self.provider_keys = provider_keys
        self.repository = repository
        self.provider = provider
        self.retrieval_tool = retrieval_tool
        self.adversarial_service = adversarial_service
        self.reasoning_graph_builder = reasoning_graph_builder
        self.graph_validator = graph_validator
        self.fact_reconciler = fact_reconciler
        self.analysis_deadline_seconds = analysis_deadline_seconds
        self.jobs = get_job_manager()

    async def _provider_for_run(self, use_own_key: bool) -> LLMProvider:
        """The person's own key for this one run if they saved one and chose it, otherwise the shared provider."""
        return await self.provider_keys.provider_for_run(self.provider) if use_own_key and self.provider_keys else self.provider

    # ---- reading -----------------------------------------------------------------------
    @property
    def _offload_io(self) -> bool:
        return callable(getattr(self.repository.conn, "run", None))

    async def _io(self, fn, *args, **kwargs):
        return await run_database(self.repository.conn, fn, *args, **kwargs)

    def _require_case(self, case_id: UUID) -> CanonicalCase:
        canonical_case = self.repository.get_case(case_id)
        if not canonical_case:
            raise CaseNotFoundError(str(case_id))
        return canonical_case

    def _state_from(self, canonical_case: CanonicalCase, snapshot_run: Optional[AnalysisRunMetadata]) -> CaseState:
        description, raw_intake = compose_intake(canonical_case)
        if snapshot_run and snapshot_run.result_snapshot:
            derived = json.loads(snapshot_run.result_snapshot)
            derived["case_id"] = str(canonical_case.id)
            derived["raw_intake"], derived["original_description"] = raw_intake, description
            derived.pop("run", None)
            return CaseState.model_validate(derived)
        return CaseState(case_id=canonical_case.id, raw_intake=raw_intake, original_description=description)

    async def get(self, case_id: UUID) -> CaseState:
        return await self._io(self._get_sync, case_id)

    def _get_sync(self, case_id: UUID) -> CaseState:
        if self._offload_io:
            # One connection checkout and one commit for all the reads instead of one per statement.
            with self.repository._transaction():
                return self._read_case(case_id)
        return self._read_case(case_id)

    def _read_case(self, case_id: UUID) -> CaseState:
        canonical_case = self._require_case(case_id)
        latest = self.repository.get_latest_analysis_run(case_id)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        if latest and latest.status == "RUNNING" and latest.lease_expires_at and latest.lease_expires_at <= now:
            self.repository.interrupt_orphaned_runs(case_id)
            latest = self.repository.get_latest_analysis_run(case_id)
        snapshot_run = latest
        if latest and (latest.status not in {"COMPLETED", "PARTIAL"} or not latest.result_snapshot):
            snapshot_run = self.repository.get_latest_snapshot_run(case_id)
        state = self._state_from(canonical_case, snapshot_run)
        state.case_revision = canonical_case.revision
        controls = self.repository.get_case_controls(case_id)
        state.title, state.pinned, state.archived = controls["title"], controls["pinned"], controls["archived"]

        if latest is None:
            state.status = CaseStatus.DRAFT
            state.run = None
            return state

        status = latest.status
        if status == "RUNNING" and latest.lease_expires_at is None:
            # Local rows made before leases were introduced cannot have a live owner.
            status = "INTERRUPTED"
        state.run = AnalysisRunInfo(
            run_id=str(latest.analysis_run_id), status=status, input_revision=latest.input_case_revision,
            current_revision=canonical_case.revision, started_at=latest.started_at, completed_at=latest.completed_at,
            failure_type=latest.failure_type, failure_message=latest.failure_detail or FAILURE_MESSAGES.get(latest.failure_type or "", None),
            results_from_run_id=str(snapshot_run.analysis_run_id) if snapshot_run else None,
        )
        results_revision = snapshot_run.input_case_revision if snapshot_run else 0
        state.analysis_stale = bool(snapshot_run) and results_revision < canonical_case.revision
        if status == "RUNNING":
            state.status = CaseStatus.ANALYZING
        elif status == "FAILED":
            state.status = CaseStatus.FAILED
        elif status == "INTERRUPTED":
            state.status = CaseStatus.INTERRUPTED
        elif status == "PARTIAL":
            state.status = CaseStatus.PARTIAL
        elif status == "COMPLETED":
            state.status = CaseStatus.NEEDS_CLARIFICATION if any(f.status == FactStatus.MISSING for f in state.missing_facts) else CaseStatus.ANALYZED
        return state

    # ---- creation ----------------------------------------------------------------------
    async def create(self, intake: str, jurisdiction: str | None = None) -> CaseState:
        return await self._io(self._create, intake)

    def _create(self, intake: str) -> CaseState:
        case = CanonicalCase(id=uuid4())
        case.assertions.append(Assertion(
            id=uuid4(), case_id=case.id, source=AssertionSource.USER, lifecycle=AssertionLifecycle.ACTIVE,
            provenance=[ProvenanceRef(source_id="user_input", source_type="user", exact_text=intake)],
        ))
        snippet = re.sub(r"\s+", " ", intake).strip()
        title = (snippet[:72].rsplit(" ", 1)[0] + "…") if len(snippet) > 72 else snippet
        with self.repository._transaction():
            self.repository.create_case(case)
            self.repository.set_case_summary(case.id, None, title=title)
        state = self._state_from(case, None)
        state.case_revision = case.revision
        state.title = title if title != "New Case" else None
        return state

    # ---- analysis ----------------------------------------------------------------------
    async def start_analysis(self, case_id: UUID, start_key: str | None = None, use_own_key: bool = True) -> tuple[AnalysisJob, bool]:
        """Start (or attach to) the background analysis for the case's current revision."""
        key_digest = hashlib.sha256(start_key.encode()).hexdigest() if start_key else None

        async def reserve(at_capacity: bool) -> tuple[AnalysisJob, bool]:
            job, created = await self._io(self._reserve_analysis, case_id, at_capacity, key_digest)
            job.use_own_key = use_own_key
            return job, created

        return await self.jobs.start(case_id, self.repository.owner_id, reserve, self._run_job, get_settings().max_running_analyses)

    def _reserve_analysis(self, case_id: UUID, at_capacity: bool, start_key: str | None) -> tuple[AnalysisJob, bool]:
        with self.repository.lock_case(case_id):
            canonical_case = self._require_case(case_id)
            self.repository.interrupt_orphaned_runs(case_id)
            if start_key and (existing := self.repository.get_analysis_run_by_start_key(case_id, start_key)):
                return self._replay_job(existing), False
            active = self.repository.get_unfinished_analysis_run(case_id)
            if active:
                return self._replay_job(active), False
            if at_capacity:
                raise UsageLimitError("Swa.Neeti is busy with other analyses. Your case is saved. Please try again in a few minutes.", retry_after=5)
            previous = self.repository.get_latest_snapshot_run(case_id)
            receipt = self.usage.consume("analysis") if self.usage else None
            run_id = uuid4()
            self.repository.begin_analysis_run(
                AnalysisRunMetadata(analysis_run_id=run_id, case_id=case_id, input_case_revision=canonical_case.revision, status="RUNNING"),
                leased=True, usage_event_id=receipt, start_key=start_key,
            )
            return AnalysisJob(
                case_id=case_id, run_id=run_id, input_revision=canonical_case.revision,
                owner_id=self.repository.owner_id, input_case=canonical_case, previous_run=previous,
            ), True

    @staticmethod
    def _replay_job(run: AnalysisRunMetadata) -> AnalysisJob:
        return AnalysisJob(
            case_id=run.case_id, run_id=run.analysis_run_id, input_revision=run.input_case_revision,
            events=json.loads(run.events_json) if run.events_json else [], done=True,
        )

    def _new_analysis_state(self, job: AnalysisJob) -> CaseState:
        saved = self._state_from(job.input_case, job.previous_run)
        # Start with the new revision's intake and carry conversation and correction
        # history. Old legal conclusions stay on their own run.
        return CaseState(
            case_id=saved.case_id, case_revision=job.input_revision, raw_intake=saved.raw_intake,
            original_description=saved.original_description, jurisdiction=saved.jurisdiction,
            missing_facts=saved.missing_facts, clarifications=saved.clarifications,
            fact_versions=saved.fact_versions, corrections=saved.corrections, follow_ups=saved.follow_ups,
            established_facts=[fact for fact in saved.established_facts if fact.status == FactStatus.SUPERSEDED],
            created_at=saved.created_at,
        )

    def _snapshot_with_conversation(self, case_id: UUID, state: CaseState) -> str:
        prior = self.repository.get_latest_snapshot_run(case_id)
        if prior and prior.result_snapshot:
            data = json.loads(prior.result_snapshot)
            exchanges = [FollowUpExchange.model_validate(item) for item in data.get("follow_ups", [])]
            sources = {source for exchange in exchanges for source in exchange.authority_ids}
            authorities = [
                LegalAuthority.model_validate(item) for item in data.get("retrieved_authorities", [])
                if item.get("id") in sources
            ]
            state = _merge_side_conversation(state, exchanges, authorities)
        return state.model_dump_json(exclude=_SNAPSHOT_EXCLUDE)

    def _checkpoint_analysis(self, job: AnalysisJob, state: CaseState, events_json: str, retrieval_json: str) -> bool:
        with self.repository.lock_case(job.case_id):
            return self.repository.checkpoint_analysis_run(
                job.run_id, self._snapshot_with_conversation(job.case_id, state), events_json, retrieval_json,
            )

    def _finish_analysis(self, job: AnalysisJob, outcome: str, state: CaseState | None, **details) -> bool:
        with self.repository.lock_case(job.case_id):
            snapshot = self._snapshot_with_conversation(job.case_id, state) if state is not None else None
            settled = self.repository.complete_analysis_run(job.run_id, outcome, snapshot, **details)
            if settled and state is not None and state.case_summary:
                self.repository.set_case_summary(
                    job.case_id, state.case_summary, title=state.suggested_title, expected_revision=job.input_revision,
                )
            return settled

    async def _renew_analysis_lease(self, job: AnalysisJob) -> None:
        while True:
            await asyncio.sleep(10)
            try:
                if not await self._io(self.repository.renew_analysis_lease, job.run_id):
                    return
            except Exception as exc:
                logger.warning("[ANALYSIS_LEASE_RENEWAL_FAILED] run_id=%s error=%s", job.run_id, type(exc).__name__)

    async def _run_job(self, job: AnalysisJob) -> None:
        case_id, run_id = job.case_id, job.run_id
        state = CaseState(case_id=case_id, raw_intake="")
        calls: list = []
        bind_call_sink(calls, run_id)
        timeline: list[dict] = []
        checkpoint_saved = False
        provider = self.provider
        started = time.monotonic()
        started_at = datetime.now(timezone.utc).isoformat()
        heartbeat = asyncio.create_task(self._renew_analysis_lease(job))

        def retrieval() -> str:
            return json.dumps([item.model_dump(mode="json") for item in state._retrieval_traces])

        def note_model() -> None:
            state.model_use = model_use(provider)
            if getattr(provider, "fell_back", False) and ANALYSIS_WARNING not in state.research_warnings:
                state.research_warnings.insert(0, ANALYSIS_WARNING)

        async def checkpoint(_: CaseState) -> None:
            nonlocal checkpoint_saved
            note_model()
            if not await self._io(self._checkpoint_analysis, job, state, job.events_json(), retrieval()):
                raise AnalysisLeaseLost
            checkpoint_saved = bool(state.current_facts)

        def diagnostics(outcome: str) -> str:
            return json.dumps({
                "run_id": str(run_id), "outcome": outcome, "started_at": started_at,
                "duration_ms": int((time.monotonic() - started) * 1000), "queue_ms": job.queue_ms,
                "stage_timeline": timeline,
                "degraded_stages": state.degraded_stages,
                "counts": {"facts": len(state.established_facts), "missing": len(state.missing_facts), "issues": len(state.legal_issues), "authorities": len(state.retrieved_authorities), "analyses": len(state.issue_analyses), "arguments": len(state.legal_arguments)},
                "model_calls": [record.model_dump(mode="json", exclude={"repair_policy"}) for record in calls],
            }, default=str)

        job.publish(event(StreamEventType.RUN_STARTED, "run", "Analysis started", "Research is running in the background; you can leave this page and come back.", run_id=str(run_id)))
        try:
            state = self._new_analysis_state(job)
            provider = await self._provider_for_run(job.use_own_key)
            async with asyncio.timeout(self.analysis_deadline_seconds):
                async for item in execute_analysis(state, provider, self.retrieval_tool, self.adversarial_service, self.reasoning_graph_builder, self.graph_validator, self.fact_reconciler, checkpoint=checkpoint):
                    if item.type == StreamEventType.STAGE_STATUS:
                        timeline.append({"stage": item.stage, "status": item.metadata.get("stage_status"), "elapsed_ms": item.metadata.get("elapsed_ms")})
                    if item.type == StreamEventType.ANALYSIS_COMPLETED:
                        continue  # published below, after persistence
                    job.publish(item)
            note_model()
            outcome = "PARTIAL" if state.degraded_stages else "COMPLETED"
            status = CaseStatus.PARTIAL if outcome == "PARTIAL" else (
                CaseStatus.NEEDS_CLARIFICATION if any(f.status == FactStatus.MISSING for f in state.missing_facts) else CaseStatus.ANALYZED
            )
            terminal = event(
                StreamEventType.ANALYSIS_COMPLETED, "complete",
                "Analysis finished" if outcome == "COMPLETED" else "Analysis finished with gaps",
                "Preliminary research support, not legal advice." if outcome == "COMPLETED" else "Some stages could not be completed; validated results are shown.",
                status=status.value, run_status=outcome, degraded_stages=list(state.degraded_stages),
            )
            if await self._io(self._finish_analysis, job, outcome, state, research_status=state.research_status.value, events_json=job.events_json(terminal), diagnostics_json=diagnostics(outcome), retrieval_json=retrieval()):
                job.publish(terminal)
        except AnalysisLeaseLost:
            logger.warning("[ANALYSIS_LEASE_LOST] run_id=%s", run_id)
        except (TimeoutError, asyncio.TimeoutError):
            state.degraded_stages.append("deadline")
            logger.error("[ANALYSIS_DEADLINE] run_id=%s", run_id)
            await self._settle_analysis_failure(job, "DEADLINE_EXCEEDED", checkpoint_saved, diagnostics)
        except asyncio.CancelledError:
            terminal = event(
                StreamEventType.ANALYSIS_FAILED, "complete", "Research was interrupted", FAILURE_MESSAGES["PROCESS_RESTART"],
                run_status="INTERRUPTED", failure_type="PROCESS_RESTART",
            )
            if await self._io(
                self._finish_analysis, job, "INTERRUPTED", None, failure_type="PROCESS_RESTART",
                failure_detail=FAILURE_MESSAGES["PROCESS_RESTART"], events_json=job.events_json(terminal), diagnostics_json=diagnostics("INTERRUPTED"),
            ):
                job.publish(terminal)
            raise
        except Exception as exc:
            failure_type = exc.failure_type if isinstance(exc, IntakeFailedError) else getattr(getattr(exc, "failure_type", None), "value", type(exc).__name__)
            logger.error("[ANALYSIS_FAILED] case_id=%s run_id=%s failure_type=%s", case_id, run_id, failure_type)
            if checkpoint_saved:
                state.degraded_stages.append("unexpected_error")
            await self._settle_analysis_failure(job, failure_type, checkpoint_saved, diagnostics)
        finally:
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)
            bind_call_sink(None)

    async def _settle_analysis_failure(self, job: AnalysisJob, failure_type: str, checkpoint_saved: bool, diagnostics) -> None:
        outcome = "PARTIAL" if checkpoint_saved else "FAILED"
        message = FAILURE_MESSAGES.get(failure_type, "An unexpected error stopped the analysis.")
        terminal = event(
            StreamEventType.ANALYSIS_COMPLETED if checkpoint_saved else StreamEventType.ANALYSIS_FAILED, "complete",
            "Analysis finished with gaps" if checkpoint_saved else "Research could not be completed",
            message, run_status=outcome, failure_type=failure_type,
        )
        # Leave the last committed checkpoint untouched. In-memory state may contain
        # half-applied changes from the stage that failed.
        if await self._io(
            self._finish_analysis, job, outcome, None, failure_type=failure_type, failure_detail=message,
            events_json=job.events_json(terminal), diagnostics_json=diagnostics(outcome),
        ):
            job.publish(terminal)

    async def analyze_stream(self, case_id: UUID, after: int = -1) -> AsyncIterator[dict]:
        """Start or attach to the case's analysis and stream its events (replay + live)."""
        job, _ = await self.start_analysis(case_id)
        async for payload in self.jobs.subscribe(job, after=after):
            yield payload

    async def follow_stream(self, case_id: UUID, after: int = -1) -> AsyncIterator[dict]:
        """Attach to an active analysis without starting one."""
        job = await self._io(self._follow_job, case_id)
        if job is None:
            return
        async for payload in self.jobs.subscribe(job, after=after):
            yield payload

    def _follow_job(self, case_id: UUID) -> AnalysisJob | None:
        with self.repository._transaction():
            self._require_case(case_id)
            latest = self.repository.get_latest_analysis_run(case_id)
        job = self.jobs.active(case_id)
        if job and latest and job.run_id == latest.analysis_run_id:
            return job
        return self._replay_job(latest) if latest else None

    async def analyze(self, case_id: UUID) -> CaseState:
        async for _ in self.analyze_stream(case_id):
            pass
        return await self.get(case_id)

    def run_diagnostics(self, case_id: UUID) -> dict:
        self._require_case(case_id)
        latest = self.repository.get_latest_analysis_run(case_id)
        if not latest:
            return {"run": None}
        return {
            "run": {"run_id": str(latest.analysis_run_id), "status": latest.status, "failure_type": latest.failure_type, "started_at": latest.started_at, "completed_at": latest.completed_at, "input_revision": latest.input_case_revision},
            "diagnostics": json.loads(latest.diagnostics_json) if latest.diagnostics_json else None,
        }

    def retrieval_record(self, case_id: UUID) -> dict:
        """Searches behind the results shown in the workspace."""
        run = self._results_run(case_id)
        return {
            "run_id": str(run.analysis_run_id) if run else None,
            "input_revision": run.input_case_revision if run else None,
            "searches": json.loads(run.retrieval_json) if run and run.retrieval_json else [],
            # Runs made before searches were recorded have results but no record.
            "recorded": bool(run and run.retrieval_json is not None),
        }

    def activity_record(self, case_id: UUID) -> dict:
        """Progress events of the latest run, kept so the timeline survives a refresh."""
        self._require_case(case_id)
        job = self.jobs.active(case_id)
        if job:
            return {"run_id": str(job.run_id), "status": "RUNNING", "events": list(job.events)}
        latest = self.repository.get_latest_analysis_run(case_id)
        if not latest:
            return {"run_id": None, "status": None, "events": []}
        return {"run_id": str(latest.analysis_run_id), "status": latest.status, "events": json.loads(latest.events_json) if latest.events_json else []}

    def _results_run(self, case_id: UUID) -> AnalysisRunMetadata | None:
        self._require_case(case_id)
        return self.repository.get_latest_snapshot_run(case_id)

    # ---- library controls ----------------------------------------------------------------
    async def update_controls(self, case_id: UUID, title: str | None = None, pinned: bool | None = None, archived: bool | None = None) -> CaseState:
        def update() -> CaseState:
            with self.repository._transaction():
                self.repository.update_case_controls(case_id, title=title, pinned=pinned, archived=archived)
                return self._get_sync(case_id)

        return await self._io(update)

    async def delete(self, case_id: UUID) -> None:
        """Permanently delete the case, its analysis runs, conversation and uploaded documents."""
        await self._io(self._require_case, case_id)
        await self.jobs.cancel(case_id)
        await self._io(self._delete, case_id)

    def _delete(self, case_id: UUID) -> None:
        evidence = getattr(self.reasoning_graph_builder, "evidence_repository", None)
        with self.repository.lock_case(case_id):
            if evidence is not None:
                for document in evidence.list_documents(case_id):
                    evidence.delete_document(case_id, document.document_id)
            self.repository.delete_case(case_id)

    # ---- workspace mutations -----------------------------------------------------------
    def _workspace(self, case_id: UUID) -> tuple[CanonicalCase, AnalysisRunMetadata, CaseState]:
        canonical_case = self._require_case(case_id)
        latest = self.repository.get_latest_analysis_run(case_id)
        if latest and latest.status == "RUNNING":
            raise AnalysisInProgressError("Analysis is running for this case. Wait for it to finish, then try again.")
        snapshot_run = self.repository.get_latest_snapshot_run(case_id)
        if snapshot_run is None:
            raise CaseNotReadyError("Run the initial analysis before using the workspace conversation.")
        state = self._state_from(canonical_case, snapshot_run)
        return canonical_case, snapshot_run, state

    @staticmethod
    def _user_assertion(case_id: UUID, source_type: str, text: str, source_id: str) -> Assertion:
        return Assertion(id=uuid4(), case_id=case_id, source=AssertionSource.USER, lifecycle=AssertionLifecycle.ACTIVE,
                         provenance=[ProvenanceRef(source_id=source_id, source_type=source_type, exact_text=text)])

    def _record(self, canonical_case: CanonicalCase, assertions: list[Assertion], run: AnalysisRunMetadata | None = None, state: CaseState | None = None) -> None:
        """Persist user input and the matching workspace state in one transaction."""
        self.repository.record_user_input(
            canonical_case.id, assertions, canonical_case.revision,
            run_id=run.analysis_run_id if run else None,
            result_snapshot=state.model_dump_json(exclude=_SNAPSHOT_EXCLUDE) if state else None,
        )

    def _append_exchange(self, case_id: UUID, exchange: FollowUpExchange, authorities: list[LegalAuthority], traces: list) -> None:
        """Add a finished exchange to the results currently shown.

        Answering takes seconds, during which an analysis may have started or finished, so the
        snapshot is read again here instead of writing back the one the answer began with.
        """
        with self.repository.lock_case(case_id):
            canonical_case = self._require_case(case_id)
            job = self.jobs.active(case_id)
            run = self.repository.get_latest_snapshot_run(case_id)
            if run is not None:
                state = _merge_side_conversation(self._state_from(canonical_case, run), [exchange], authorities)
                self._record(canonical_case, [], run, state)
                if traces and not (job and job.run_id == run.analysis_run_id):
                    searches = json.loads(run.retrieval_json) if run.retrieval_json else []
                    searches.extend(item.model_copy(update={"purpose": "follow_up", "question": exchange.question}).model_dump(mode="json") for item in traces)
                    self.repository.update_run_retrieval(run.analysis_run_id, json.dumps(searches))
            if job:
                job.side_exchanges.append(exchange)
                job.side_authorities.extend(authorities)

    async def answer_clarification(self, case_id: UUID, question_id: str, answer: str) -> CaseState:
        return await self.answer_clarifications(case_id, [(question_id, answer)])

    async def answer_clarifications(self, case_id: UUID, answers: list[tuple[str, str]]) -> CaseState:
        return await self._io(self._answer_clarifications, case_id, answers)

    def _answer_clarifications(self, case_id: UUID, answers: list[tuple[str, str]]) -> CaseState:
        with self.repository.lock_case(case_id):
            self._record_clarifications(case_id, answers)
            return self._get_sync(case_id)

    def _record_clarifications(self, case_id: UUID, answers: list[tuple[str, str]]) -> None:
        """Record a batch of answers atomically (all question ids are validated first).

        "I don't know" / declined answers are recorded as such and never become facts or
        canonical assertions; the question stays visible as unresolved.
        """
        canonical_case, run, state = self._workspace(case_id)
        by_id = {fact.id: fact for fact in state.missing_facts}
        # "I don't know" can be replaced later by a real answer.
        closed = [question_id for question_id, _ in answers if question_id not in by_id or by_id[question_id].status not in (FactStatus.MISSING, FactStatus.UNKNOWN)]
        if closed:
            raise QuestionClosedError(closed)
        assertions: list[Assertion] = []
        for question_id, answer in dict(answers).items():
            question = by_id[question_id]
            normalized = _norm(answer).rstrip(".!")
            record = ClarificationRecord(id=f"clarification-{uuid4().hex[:8]}", question_id=question_id, question=question.question, answer=answer)
            state.clarifications.append(record)
            if normalized in UNKNOWN_ANSWERS or normalized in DECLINED_ANSWERS:
                if question.status == FactStatus.MISSING:
                    question.status = FactStatus.UNKNOWN
                    question.reason = f"{question.reason} (You answered: {answer})"
                continue
            assertions.append(self._user_assertion(case_id, "user_clarification", f'Answer to "{question.question}": {answer}', question_id))
            state.established_facts.append(MaterialFact(id=record.id, statement=f"{question.question} — {answer}", source_text=answer, origin="clarification"))
            state.missing_facts = [fact for fact in state.missing_facts if fact.id != question_id]
        if assertions:
            state.analysis_stale = True
        self._record(canonical_case, assertions, run, state)

    def _prepare_followup(self, case_id: UUID, text: str, intent: str) -> CaseState | tuple[CaseState, FollowUpExchange, list[str], str, str]:
        canonical_case = self._require_case(case_id)
        if intent in (None, "", "auto", "ask_question"):
            intent = classify_follow_up(text) if intent != "ask_question" else "case_assessment"
        if intent == "clarification_answer":
            intent = "add_fact"

        snapshot_run = self.repository.get_latest_snapshot_run(case_id)
        latest = self.repository.get_latest_analysis_run(case_id)
        running = latest and latest.status == "RUNNING"
        if running and intent in MUTATING_INTENTS:
            raise AnalysisInProgressError("This message would change your case while it is being analysed. Send it again when the analysis finishes. You can still ask questions now.")
        if snapshot_run is None:
            if running:
                raise AnalysisInProgressError("Your description is still being read. You can ask questions as soon as the first facts appear.")
            if intent in MUTATING_INTENTS:
                label = "Correction" if intent == "correct_fact" else "Additional fact"
                self._record(canonical_case, [self._user_assertion(case_id, "user_followup", f"{label}: {text}", "followup")])
                return self._get_sync(case_id)
            raise CaseNotReadyError("Run the initial analysis before asking questions about it.")
        state = self._state_from(canonical_case, snapshot_run)

        exchange = FollowUpExchange(id=f"followup-{uuid4().hex[:8]}", question=text, answer="", intent=intent)
        notes: list[str] = []

        if intent == "unknown_answer":
            # "I don't know" is acknowledged but never becomes a fact or a canonical assertion.
            exchange.status = "recorded"
            exchange.answer = ("Understood. That point stays open and nothing was added to your facts. "
                               "Where it matters, the analysis treats it as unknown rather than assuming either way.")
            self._append_exchange(case_id, exchange, [], [])
            return self._get_sync(case_id)

        # 1. Canonical mutation first, so a provider failure can never lose the user's update.
        if intent == "correct_fact":
            text = re.sub(r"^\s*(correction|correct|update)\s*[:\-]\s*", "", text, flags=re.I) or text
            target = find_correction_target(text, state.established_facts)
            new_fact = MaterialFact(id=f"fact-{uuid4().hex[:8]}", statement=text, source_text=text, origin="correction")
            if target:
                target.status = FactStatus.SUPERSEDED
                target.superseded_by_fact_id = new_fact.id
                new_fact.supersedes_fact_id = target.id
                previous_version = FactVersion(fact_id=target.id, statement=target.statement, source_type="user_assertion")
                new_version = FactVersion(fact_id=new_fact.id, statement=new_fact.statement, source_type="user_correction", supersedes_version_id=previous_version.version_id)
                state.fact_versions.extend([previous_version, new_version])
                state.corrections.append(Correction(target_fact_id=target.id, previous_version_id=previous_version.version_id, new_version_id=new_version.version_id))
                exchange.affected_fact_ids = [target.id, new_fact.id]
                notes.append(f'Recorded as a correction of the earlier statement "{target.statement}", which is kept in the correction history.')
            else:
                exchange.affected_fact_ids = [new_fact.id]
                notes.append("Recorded as a correction. No single earlier statement clearly matched it, so nothing was marked as replaced.")
            state.established_facts.append(new_fact)
            assertion = self._user_assertion(case_id, "user_correction", f"Correction: {text}", "followup")
        elif intent == "add_fact":
            new_fact = MaterialFact(id=f"fact-{uuid4().hex[:8]}", statement=text, source_text=text, origin="follow_up")
            state.established_facts.append(new_fact)
            exchange.affected_fact_ids = [new_fact.id]
            assertion = self._user_assertion(case_id, "user_followup", f"Additional fact: {text}", "followup")
            notes.append("Recorded as your statement (not verified evidence).")
        if intent in MUTATING_INTENTS:
            exchange.case_updated = True
            exchange.reanalysis_recommended = True
            state.analysis_stale = True
            self._record(canonical_case, [assertion], snapshot_run, state)

        return state, exchange, notes, text, intent

    async def answer_followup(self, case_id: UUID, text: str, intent: str = "auto", use_own_key: bool = True) -> CaseState:
        def prepare():
            with self.repository.lock_case(case_id):
                return self._prepare_followup(case_id, text, intent)

        prepared = await self._io(prepare)
        if isinstance(prepared, CaseState):
            return prepared
        state, exchange, notes, text, intent = prepared

        # 2. Grounding: retrieve authorities relevant to the message (statutes + precedent).
        fresh: list[LegalAuthority] = []
        traces: list = []
        if self.retrieval_tool is not None:
            from app.legal.retrieval import LegalSearchQuery
            from app.legal.case_law import CaseLawSearchQuery
            try:
                packet = await self.retrieval_tool.search_legal_authorities(LegalSearchQuery(query_text=text[:500], limit=3))
                traces += [packet.trace] if packet.trace else []
                for item in packet.results:
                    authority_id = str(item.provenance.get("chunk_id", ""))
                    if authority_id:
                        fresh.append(LegalAuthority(id=authority_id, title=item.citation_label, citation=item.citation_label, provenance=item.source_url, exact_text=item.exact_text))
                if intent in ("precedent_question", "case_assessment"):
                    case_packet = await self.retrieval_tool.search_case_law(CaseLawSearchQuery(query_text=text[:500], limit=2))
                    traces += [case_packet.trace] if case_packet.trace else []
                    for item in case_packet.results:
                        fresh.append(LegalAuthority(id=str(item.chunk_id), title=item.case_name, provenance=item.source_url, citation=item.citation_label, source_type="case_law", judgment_id=item.judgment_id, paragraph_ids=[str(v) for v in item.paragraph_ids], court=item.court.name, decision_date=item.decision_date.isoformat(), binding_status=item.binding_status.value, exact_text=item.exact_text))
            except Exception as exc:
                logger.warning("[FOLLOWUP_RETRIEVAL_FAILED] case_id=%s error=%s", case_id, type(exc).__name__)
                exchange.warnings.append("Additional legal search failed; the answer relies on the existing research.")

        # 3. Answer.
        try:
            evidence = getattr(self.reasoning_graph_builder, "evidence_repository", None)
            CASE_DOCUMENTS.set(await run_database(evidence, case_documents_text, evidence, case_id))
            provider = await self._provider_for_run(use_own_key)
            result = await LLMBasedFollowUpAnswerer(provider).answer(state, text, intent, fresh)
            exchange.model_use = model_use(provider)
            if exchange.model_use.fell_back:
                exchange.warnings.append(ANSWER_WARNING)
            exchange.answer = result.answer.strip()
            exchange.authority_ids = result.authority_ids
            exchange.status = "answered"
        except (ProviderException, LLMProviderError) as exc:
            failure = getattr(getattr(exc, "failure_type", None), "value", "UNAVAILABLE")
            logger.warning("[FOLLOWUP_UNAVAILABLE] case_id=%s failure_type=%s", case_id, failure)
            exchange.status = "unavailable"
            exchange.answer = (FAILURE_MESSAGES.get(failure, "The research model is unavailable.") + " " +
                               ("Your update has been saved." if exchange.case_updated else "Nothing in your case was changed; please ask again in a moment."))
        if notes:
            exchange.warnings = notes + exchange.warnings
        if intent == "hypothetical":
            exchange.warnings.append("Hypothetical only: the case record was not changed.")

        # Keep cited fresh authorities so their sources can be opened from the answer.
        await self._io(self._append_exchange, case_id, exchange, [item for item in fresh if item.id in exchange.authority_ids], traces)
        return await self.get(case_id)

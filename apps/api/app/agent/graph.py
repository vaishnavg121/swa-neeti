"""Live analysis pipeline.

intake -> (missing information || issue identification) -> issue-directed research
(statutes + precedent) -> issue requirement analysis -> arguments/contradictions/scenarios
-> reasoning graph validation -> grounded synthesis.

Every stage after intake degrades instead of aborting: a provider failure records the stage
in ``state.degraded_stages`` and the pipeline continues with what has been validated. Only a
failed intake (no facts at all) aborts, because nothing downstream would be meaningful.
``checkpoint`` (optional) persists validated partial state after each stage.
"""
import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime, timezone

from app.agent.intake_checks import restore_reported_statements, restore_timeline_facts
from app.agent.nodes import run_case_intake, run_issue_spotting, run_missing_fact_analysis
from app.agent.research import RestrictedLegalRetrievalTool, validate_authority_support
from app.agent.adversarial import AdversarialReasoningService
from app.agent.grounding import attribute_admissions, unrecorded_admissions
from app.agent.research_nodes import LLMBasedPreliminarySynthesis, answer_text, build_case_answer, case_record, run_research_loop, strip_inline_ids
from app.agent.nodes import CASE_DOCUMENTS, case_documents_text
from app.domain.execution import run_database
from app.domain.models import CaseState, CaseStatus, ResearchStatus
from app.providers.base import LLMProvider, LLMProviderError
from app.agent.routing.provider import ProviderException
from app.schemas.events import AgentStreamEvent, StreamEventType
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler, GroundedSynthesisValidator, SupportMatrixService

_PROVIDER_ERRORS = (ProviderException, LLMProviderError)


class IntakeFailedError(RuntimeError):
    """The case description could not be organised; no downstream analysis is possible."""

    def __init__(self, cause: Exception):
        super().__init__("Case intake could not be completed.")
        self.cause = cause
        self.failure_type = getattr(getattr(cause, "failure_type", None), "value", type(cause).__name__)


def event(event_type: StreamEventType, stage: str, title: str, summary: str, **metadata: object) -> AgentStreamEvent:
    return AgentStreamEvent(type=event_type, stage=stage, title=title, summary=summary, metadata=metadata)


def _clean_title(value: str | None) -> str | None:
    title = " ".join((value or "").split()).strip(" .\"'")
    return title if 4 <= len(title) <= 90 else None


def _stage_marker(stage: str, status: str, started: float) -> AgentStreamEvent:
    return event(StreamEventType.STAGE_STATUS, stage, stage, status, stage_status=status, elapsed_ms=int((time.monotonic() - started) * 1000))


async def execute_analysis(
    state: CaseState,
    provider: LLMProvider,
    retrieval_tool: RestrictedLegalRetrievalTool | None = None,
    adversarial_service: AdversarialReasoningService | None = None,
    reasoning_graph_builder: CaseReasoningGraphBuilder | None = None,
    graph_validator: CaseReasoningGraphValidator | None = None,
    fact_reconciler: DocumentFactReconciler | None = None,
    checkpoint: Callable[[CaseState], Awaitable[None]] | None = None,
) -> AsyncIterator[AgentStreamEvent]:
    state.status = CaseStatus.ANALYZING
    state.degraded_stages = []
    state.research_warnings = []
    state.analysis_failure = None
    evidence_repository = getattr(reasoning_graph_builder, "evidence_repository", None)
    CASE_DOCUMENTS.set(await run_database(evidence_repository, case_documents_text, evidence_repository, state.case_id))

    async def save() -> None:
        if checkpoint:
            await checkpoint(state)

    # 1. Intake -------------------------------------------------------------------------
    started = time.monotonic()
    yield event(StreamEventType.CASE_INTAKE_STARTED, "case_intake", "Organising the case description", "Separating the parties, events, amounts and documents you described.")
    try:
        prior_missing = list(state.missing_facts)
        intake = await run_case_intake(provider, state.raw_intake)
    except _PROVIDER_ERRORS as exc:
        raise IntakeFailedError(exc) from exc
    state.case_summary = intake.case_summary
    state.suggested_title = _clean_title(intake.case_title)
    state.parties = intake.parties
    state.events = intake.events
    # The description already contains later updates and corrections (see raw_intake), so
    # facts are re-extracted; superseded versions are kept only as correction history.
    carried = [fact for fact in state.established_facts if fact.status.value == "superseded"]
    facts = restore_timeline_facts(intake.established_facts, intake.events, state.raw_intake, carried)
    facts = restore_reported_statements(facts, state.raw_intake, intake.parties, carried)
    state.established_facts = facts + carried
    state.evidence = intake.evidence
    state.updated_at = datetime.now(timezone.utc)
    intake_finished = _stage_marker("case_intake", "completed", started)
    await save()
    yield intake_finished
    yield event(StreamEventType.FACTS_EXTRACTED, "case_intake", "Facts organised", f"Recorded {len(facts)} statement(s) and {len(state.evidence)} mentioned document(s).", facts=len(state.established_facts), evidence=len(state.evidence))

    # 2. Missing information + issue identification (independent: run concurrently) -----
    started = time.monotonic()
    yield event(StreamEventType.MISSING_FACT_ANALYSIS_STARTED, "missing_fact_analysis", "Reviewing facts and open questions", "Looking for information that could materially change the analysis.")
    yield event(StreamEventType.ISSUE_SPOTTING_STARTED, "issue_spotting", "Identifying legal issues", "Issues stay preliminary until authority is retrieved.")
    # Research needs the issues, not the open questions: open questions finish alongside the
    # research plan and are applied before research decides whether to pause for them.
    missing_task = asyncio.create_task(run_missing_fact_analysis(provider, state.raw_intake))
    try:
        issues_result = await run_issue_spotting(provider, state.raw_intake)
    except Exception as exc:  # handled below like the concurrent result it used to be
        issues_result = exc
    answered = {record.question_id for record in state.clarifications}
    missing_events: list[AgentStreamEvent] = []
    missing_applied = False

    def apply_missing(missing_result) -> None:
        if isinstance(missing_result, BaseException):
            if not isinstance(missing_result, _PROVIDER_ERRORS):
                raise missing_result
            state.degraded_stages.append("missing_fact_analysis")
            state.research_warnings.append("Open questions could not be identified because the inference provider was unavailable.")
            missing_events.append(_stage_marker("missing_fact_analysis", "degraded", started))
        else:
            # Questions the user already answered "I don't know" stay recorded as unknown across
            # re-runs instead of silently disappearing or being asked again as new.
            previous_unknown = [item for item in prior_missing if item.status.value == "unknown"]
            known_questions = {item.question.strip().lower() for item in previous_unknown}
            fresh = [item for item in missing_result.missing_facts if item.id not in answered and item.question.strip().lower() not in known_questions]
            taken_ids = {item.id for item in previous_unknown}
            for item in fresh:
                if item.id in taken_ids:
                    item.id = f"{item.id}-r{len(taken_ids)}"
                taken_ids.add(item.id)
            state.missing_facts = fresh + previous_unknown
            for item in state.missing_facts:
                missing_events.append(event(StreamEventType.MISSING_FACT_IDENTIFIED, "missing_fact_analysis", "Open question identified", item.question, missing_fact_id=item.id, materiality=item.materiality.value))
            missing_events.append(_stage_marker("missing_fact_analysis", "completed", started))
        missing_events.append(event(StreamEventType.MISSING_FACT_ANALYSIS_COMPLETED, "missing_fact_analysis", "Open-question review complete", f"{len(state.missing_facts)} open question(s).", questions=len(state.missing_facts)))

    async def await_missing() -> None:
        nonlocal missing_applied
        if missing_applied:
            return
        (result,) = await asyncio.gather(missing_task, return_exceptions=True)
        missing_applied = True
        apply_missing(result)

    def drain_missing():
        while missing_events:
            yield missing_events.pop(0)

    if isinstance(issues_result, BaseException):
        if not isinstance(issues_result, _PROVIDER_ERRORS):
            missing_task.cancel()
            raise issues_result
        state.degraded_stages.append("issue_spotting")
        state.legal_issues = []
        state.research_warnings.append("Legal issues could not be identified because the inference provider was unavailable; legal research was not run.")
        yield _stage_marker("issue_spotting", "degraded", started)
    else:
        state.legal_issues = issues_result.legal_issues[:8]
        for issue in state.legal_issues:
            issue.preliminary = True
            issue.requires_authoritative_research = True
            yield event(StreamEventType.LEGAL_ISSUE_IDENTIFIED, "issue_spotting", f"Issue: {issue.category}", issue.explanation, legal_issue_id=issue.id)
        yield _stage_marker("issue_spotting", "completed", started)
    await save()
    yield event(StreamEventType.ISSUE_SPOTTING_COMPLETED, "issue_spotting", "Issue identification complete", f"Identified {len(state.legal_issues)} preliminary issue(s).", issues=len(state.legal_issues))

    # 3. Research ---------------------------------------------------------------------
    if retrieval_tool and state.legal_issues:
        started = time.monotonic()
        state.retrieved_authorities = []
        state.research_gaps = []
        state.research_iterations = []
        state.issue_analyses = []
        yield event(StreamEventType.RESEARCH_PLANNING_STARTED, "legal_research", "Researching statutes and judgments", "Searching the legal corpus for each issue.")
        event_types = {
            "question": StreamEventType.RESEARCH_QUESTION_CREATED,
            "search_started": StreamEventType.LEGAL_SEARCH_STARTED,
            "search_completed": StreamEventType.LEGAL_SEARCH_COMPLETED,
            "authority": StreamEventType.AUTHORITY_RETRIEVED,
            "case_law_search_started": StreamEventType.CASE_LAW_SEARCH_STARTED,
            "case_law_search_completed": StreamEventType.CASE_LAW_SEARCH_COMPLETED,
            "precedent_retrieved": StreamEventType.PRECEDENT_RETRIEVED,
            "precedent_comparison_started": StreamEventType.PRECEDENT_COMPARISON_STARTED,
            "precedent_comparison_completed": StreamEventType.PRECEDENT_COMPARISON_COMPLETED,
            "analysis_started": StreamEventType.ISSUE_ANALYSIS_STARTED,
            "issue_analysis": StreamEventType.ISSUE_ANALYSIS_COMPLETED,
            "research_gap": StreamEventType.RESEARCH_GAP_DETECTED,
            "iteration": StreamEventType.RESEARCH_ITERATION_STARTED,
            "sufficiency_started": StreamEventType.SUFFICIENCY_CHECK_STARTED,
            "sufficiency": StreamEventType.SUFFICIENCY_CHECK_COMPLETED,
        }
        async for activity in run_research_loop(state, provider, retrieval_tool, missing_ready=await_missing):
            for item in drain_missing():
                yield item
            stage = "requirement_analysis" if activity.kind in ("analysis_started", "issue_analysis", "sufficiency_started", "sufficiency") else "legal_research"
            yield event(event_types.get(activity.kind, StreamEventType.RESEARCH_GAP_DETECTED), stage, activity.title, activity.summary, **activity.metadata)
        await await_missing()
        for item in drain_missing():
            yield item
        # A research pause for a material clarification is a deliberate outcome (the case then
        # needs the user's input), not a degraded stage.
        if state.legal_issues and len(state.issue_analyses) < len(state.legal_issues) and state.research_status != ResearchStatus.BLOCKED:
            state.degraded_stages.append("requirement_analysis")
        unsupported = validate_authority_support(state)
        if unsupported:
            state.research_warnings.append(f"Detected {len(unsupported)} unsupported legal proposition(s).")
        yield _stage_marker("legal_research", "completed" if "requirement_analysis" not in state.degraded_stages else "degraded", started)
        await save()

        # The written answer depends only on the validated research above, so it is requested
        # now and written while arguments and the reasoning map are built. It is still checked
        # against the reasoning map below, and discarded if the map is invalid.
        synthesis_task = None
        if state.issue_analyses:
            synthesizer = LLMBasedPreliminarySynthesis(provider)
            synthesis_task = asyncio.create_task(synthesizer.complete(synthesizer.build_prompt(state, include_matrices=False)))
            synthesis_started = time.monotonic()
            await asyncio.sleep(0)  # let the request go out before the deterministic work below
        try:
            # 4. Arguments (deterministic, built only from validated analyses) -------------
            if adversarial_service:
                started = time.monotonic()
                mapping = {
                    "argument_started": StreamEventType.ARGUMENT_ANALYSIS_STARTED,
                    "primary_argument": StreamEventType.PRIMARY_ARGUMENT_COMPLETED,
                    "opposing_argument": StreamEventType.OPPOSING_ARGUMENT_COMPLETED,
                    "contradiction_started": StreamEventType.CONTRADICTION_CHECK_STARTED,
                    "contradiction": StreamEventType.CONTRADICTION_DETECTED,
                    "contradiction_completed": StreamEventType.CONTRADICTION_CHECK_COMPLETED,
                    "material_started": StreamEventType.MATERIAL_FACT_ANALYSIS_STARTED,
                    "material_fact": StreamEventType.MATERIAL_FACT_IDENTIFIED,
                    "scenario_started": StreamEventType.SCENARIO_GENERATION_STARTED,
                    "scenario": StreamEventType.CASE_TURN_IDENTIFIED,
                    "scenario_completed": StreamEventType.SCENARIO_GENERATION_COMPLETED,
                    "balanced_started": StreamEventType.BALANCED_ASSESSMENT_STARTED,
                    "balanced": StreamEventType.BALANCED_ASSESSMENT_COMPLETED,
                }
                async for activity in adversarial_service.run(state):
                    yield event(mapping[activity.kind], "adversarial_reasoning", activity.title, activity.summary, **activity.metadata)
                yield _stage_marker("adversarial_reasoning", "completed", started)

            # 5. Reasoning graph -----------------------------------------------------------
            graph_is_valid = True
            reasoning_graph = None
            if reasoning_graph_builder and graph_validator and fact_reconciler:
                started = time.monotonic()
                yield event(StreamEventType.DOCUMENT_FACT_RECONCILIATION_STARTED, "reasoning_graph", "Connecting evidence to facts", "Comparing uploaded documents with the facts and open questions.")
                reconciliations = await run_database(evidence_repository, fact_reconciler.reconcile, state, evidence_repository)
                for item in reconciliations:
                    yield event(StreamEventType.DOCUMENT_FACT_RECONCILED, "reasoning_graph", "Document passage reconciled", item.status.value.replace("_", " ").title(), candidate_fact_id=str(item.candidate_proposition_id), status=item.status.value)
                yield event(StreamEventType.REASONING_GRAPH_BUILD_STARTED, "reasoning_graph", "Building reasoning map", "Linking validated facts, evidence, authority, arguments and uncertainties.")
                reasoning_graph = await run_database(evidence_repository, reasoning_graph_builder.build, state, reconciliations)
                yield event(StreamEventType.REASONING_GRAPH_BUILD_COMPLETED, "reasoning_graph", "Reasoning map built", f"Linked {len(reasoning_graph.nodes)} items through {len(reasoning_graph.edges)} checked relationships.", nodes=len(reasoning_graph.nodes), edges=len(reasoning_graph.edges))
                validation = await run_database(evidence_repository, graph_validator.validate, reasoning_graph, evidence_repository, reasoning_graph_builder.legal_repository, reasoning_graph_builder.case_law_repository)
                graph_is_valid = validation.valid
                state.reasoning_graph_summary = {"graph_version": reasoning_graph.graph_version, "source_revision": reasoning_graph.source_revision, "stale": False, "nodes": len(reasoning_graph.nodes), "edges": len(reasoning_graph.edges), "valid": validation.valid, "invalid_edges": validation.invalid_edges, "orphan_references": validation.orphan_references, "build_ms": reasoning_graph.build_ms, "validation_ms": reasoning_graph.validation_ms}
                yield event(StreamEventType.REASONING_GRAPH_VALIDATION_COMPLETED, "reasoning_graph", "Reasoning map validated", "The reasoning map is valid." if validation.valid else "Unsupported relationships were rejected.", valid=validation.valid, invalid_edges=validation.invalid_edges, orphan_references=validation.orphan_references)
                if validation.valid:
                    state.analysis_stale = False
                    matrix_service = SupportMatrixService()
                    state.support_matrices = [matrix_service.generate(reasoning_graph, issue.id).model_dump(mode="json") for issue in state.legal_issues]
                    yield event(StreamEventType.SUPPORT_MATRIX_COMPLETED, "reasoning_graph", "Issue support matrix complete", f"Prepared {len(state.support_matrices)} grounded issue view(s).", issues=len(state.support_matrices))
                else:
                    state.support_matrices = []
                    state.degraded_stages.append("reasoning_graph")
                    state.research_warnings.append("Reasoning-map validation failed; the written summary was not generated.")
                graph_finished = _stage_marker("reasoning_graph", "completed" if graph_is_valid else "degraded", started)
                await save()
                yield graph_finished

        except BaseException:
            if synthesis_task:
                synthesis_task.cancel()
            raise

        # 6. Synthesis -----------------------------------------------------------------
        state.preliminary_synthesis = None
        state.case_answer = None
        if synthesis_task and not graph_is_valid:
            synthesis_task.cancel()
        if not state.issue_analyses:
            state.synthesis_status = "skipped"
        elif graph_is_valid:
            started = synthesis_started
            yield event(StreamEventType.PRELIMINARY_SYNTHESIS_STARTED, "preliminary_synthesis", "Preparing the preliminary assessment", "Summarising only the validated findings, with their limitations.")
            try:
                output = await synthesis_task
                summary_text = attribute_admissions(strip_inline_ids(output.summary), case_record(state))
                validator = GroundedSynthesisValidator()
                claim_validation = validator.validate(summary_text, state, reasoning_graph) if reasoning_graph else None
                if claim_validation and not claim_validation.valid:
                    state.synthesis_status = "rejected"
                    state.research_warnings.append("The generated summary cited unsupported material and was rejected; the structured findings below are shown instead.")
                else:
                    state.preliminary_synthesis = summary_text.strip()
                    state.synthesis_status = "generated"
                answer = build_case_answer(output.answer, state)
                if answer:
                    answer_check = validator.validate(answer_text(answer), state, reasoning_graph) if reasoning_graph else None
                    if answer_check and not answer_check.valid:
                        state.research_warnings.append("The direct answer cited unsupported material and was withheld; the findings below are shown instead.")
                    else:
                        state.case_answer = answer
                shown = [state.preliminary_synthesis or ""]
                if state.case_answer:
                    shown += [answer.bottom_line, answer.core_problem, answer.outlook, *answer.your_side, *answer.other_side]
                if unrecorded_admissions(shown, case_record(state)):
                    state.research_warnings.append("The answer describes something as admitted by the other party, but your case record does not show that admission. Treat it as your account until you can prove it.")
                yield _stage_marker("preliminary_synthesis", "completed", started)
            except _PROVIDER_ERRORS:
                state.synthesis_status = "unavailable"
                state.degraded_stages.append("preliminary_synthesis")
                state.research_warnings.append("The written summary could not be generated (inference provider unavailable); the structured findings below are complete as validated.")
                yield _stage_marker("preliminary_synthesis", "degraded", started)
    elif not retrieval_tool:
        state.research_warnings.append("Legal research is not configured in this runtime.")

    await await_missing()
    for item in drain_missing():
        yield item
    state.status = CaseStatus.NEEDS_CLARIFICATION if state.missing_facts else CaseStatus.ANALYZED
    state.updated_at = datetime.now(timezone.utc)
    research_summary = f"Research status: {state.research_status.value}." if retrieval_tool else "Authoritative legal research has not been run."
    yield event(StreamEventType.ANALYSIS_COMPLETED, "complete", "Analysis finished", f"Preliminary research support, not legal advice. {research_summary}", status=state.status.value, degraded_stages=list(state.degraded_stages))

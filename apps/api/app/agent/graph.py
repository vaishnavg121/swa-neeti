from collections.abc import AsyncIterator
from datetime import datetime, timezone

from app.agent.nodes import run_case_intake, run_issue_spotting, run_missing_fact_analysis
from app.agent.research import RestrictedLegalRetrievalTool, validate_authority_support
from app.agent.adversarial import AdversarialReasoningService
from app.agent.research_nodes import LLMBasedPreliminarySynthesis, run_research_loop
from app.domain.models import CaseState, CaseStatus, ResearchStatus
from app.providers.base import LLMProvider
from app.agent.routing.provider import ProviderException
from app.schemas.events import AgentStreamEvent, StreamEventType
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler, GroundedSynthesisValidator, SupportMatrixService


def event(event_type: StreamEventType, stage: str, title: str, summary: str, **metadata: object) -> AgentStreamEvent:
    return AgentStreamEvent(type=event_type, stage=stage, title=title, summary=summary, metadata=metadata)


async def execute_analysis(
    state: CaseState,
    provider: LLMProvider,
    retrieval_tool: RestrictedLegalRetrievalTool | None = None,
    adversarial_service: AdversarialReasoningService | None = None,
    reasoning_graph_builder: CaseReasoningGraphBuilder | None = None,
    graph_validator: CaseReasoningGraphValidator | None = None,
    fact_reconciler: DocumentFactReconciler | None = None,
) -> AsyncIterator[AgentStreamEvent]:
    """M3 graph: intake -> missing facts -> issue spotting -> research loop -> synthesis."""
    state.status = CaseStatus.ANALYZING
    yield event(StreamEventType.CASE_INTAKE_STARTED, "case_intake", "Reading case description", "Extracting only facts and evidence stated in the intake.")
    intake = await run_case_intake(provider, state.raw_intake)
    state.case_summary = intake.case_summary
    state.parties = intake.parties
    state.events = intake.events
    state.established_facts = intake.established_facts
    state.evidence = intake.evidence
    state.updated_at = datetime.now(timezone.utc)
    yield event(StreamEventType.FACTS_EXTRACTED, "case_intake", "Facts extracted", f"Extracted {len(state.established_facts)} stated fact(s) and {len(state.evidence)} evidence item(s).", facts=len(state.established_facts), evidence=len(state.evidence))

    yield event(StreamEventType.MISSING_FACT_ANALYSIS_STARTED, "missing_fact_analysis", "Checking for missing information", "Looking only for questions that could be legally material.")
    missing = await run_missing_fact_analysis(provider, state.raw_intake)
    state.missing_facts = missing.missing_facts
    for item in state.missing_facts:
        yield event(StreamEventType.MISSING_FACT_IDENTIFIED, "missing_fact_analysis", "Material question identified", item.question, missing_fact_id=item.id, materiality=item.materiality.value)
    yield event(StreamEventType.MISSING_FACT_ANALYSIS_COMPLETED, "missing_fact_analysis", "Missing-fact review complete", f"Identified {len(state.missing_facts)} legally material question(s).", questions=len(state.missing_facts))

    yield event(StreamEventType.ISSUE_SPOTTING_STARTED, "issue_spotting", "Identifying possible legal issues", "These categories remain preliminary until authoritative research is run.")
    spotted = await run_issue_spotting(provider, state.raw_intake)
    state.legal_issues = spotted.legal_issues
    for issue in state.legal_issues:
        issue.preliminary = True
        issue.requires_authoritative_research = True
        yield event(StreamEventType.LEGAL_ISSUE_IDENTIFIED, "issue_spotting", f"Potential {issue.category} identified", issue.explanation, legal_issue_id=issue.id)
    yield event(StreamEventType.ISSUE_SPOTTING_COMPLETED, "issue_spotting", "Issue spotting complete", f"Identified {len(state.legal_issues)} preliminary issue category(s).", issues=len(state.legal_issues))

    if retrieval_tool:
        yield event(StreamEventType.RESEARCH_PLANNING_STARTED, "legal_research", "Planning legal research", "Preparing bounded research questions from preliminary issues.")
        async for activity in run_research_loop(state, provider, retrieval_tool):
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
            yield event(event_types.get(activity.kind, StreamEventType.ERROR), "legal_research", activity.title, activity.summary, **activity.metadata)

        unsupported = validate_authority_support(state)
        if unsupported:
            state.research_warnings.append(f"Detected {len(unsupported)} unsupported legal proposition(s).")
            for prop in unsupported:
                yield event(StreamEventType.RESEARCH_GAP_DETECTED, "legal_research", "Unsupported legal claim detected", prop, type="unsupported_proposition")

        if adversarial_service:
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

        graph_is_valid = True
        reasoning_graph = None
        if reasoning_graph_builder and graph_validator and fact_reconciler:
            yield event(StreamEventType.DOCUMENT_FACT_RECONCILIATION_STARTED, "reasoning_graph", "Reconciling document facts", "Comparing candidate document facts with existing facts and unresolved questions.")
            reconciliations = fact_reconciler.reconcile(state, reasoning_graph_builder.evidence_repository)
            for item in reconciliations:
                yield event(StreamEventType.DOCUMENT_FACT_RECONCILED, "reasoning_graph", "Document fact reconciled", item.status.value.replace("_", " ").title(), candidate_fact_id=str(item.candidate_fact_id), status=item.status.value)
            yield event(StreamEventType.REASONING_GRAPH_BUILD_STARTED, "reasoning_graph", "Building reasoning map", "Connecting validated facts, evidence, legal authority, arguments, and uncertainties.")
            reasoning_graph = reasoning_graph_builder.build(state, reconciliations)
            yield event(StreamEventType.REASONING_GRAPH_BUILD_COMPLETED, "reasoning_graph", "Reasoning map built", f"Built {len(reasoning_graph.nodes)} nodes and {len(reasoning_graph.edges)} validated candidate relationships.", nodes=len(reasoning_graph.nodes), edges=len(reasoning_graph.edges))
            yield event(StreamEventType.REASONING_GRAPH_VALIDATION_STARTED, "reasoning_graph", "Validating reasoning map", "Checking identities, case isolation, provenance, and legal/factual support boundaries.")
            validation = graph_validator.validate(reasoning_graph, reasoning_graph_builder.evidence_repository, reasoning_graph_builder.legal_repository, reasoning_graph_builder.case_law_repository)
            graph_is_valid = validation.valid
            state.reasoning_graph_summary = {"graph_version": reasoning_graph.graph_version, "source_revision": reasoning_graph.source_revision, "stale": False, "nodes": len(reasoning_graph.nodes), "edges": len(reasoning_graph.edges), "valid": validation.valid, "invalid_edges": validation.invalid_edges, "orphan_references": validation.orphan_references, "build_ms": reasoning_graph.build_ms, "validation_ms": reasoning_graph.validation_ms}
            yield event(StreamEventType.REASONING_GRAPH_VALIDATION_COMPLETED, "reasoning_graph", "Reasoning map validation complete", "The reasoning map is valid." if validation.valid else "Unsupported graph relationships were rejected.", valid=validation.valid, invalid_edges=validation.invalid_edges, orphan_references=validation.orphan_references)
            if validation.valid:
                state.analysis_stale = False
                yield event(StreamEventType.SUPPORT_MATRIX_STARTED, "reasoning_graph", "Building issue support matrix", "Organising factual support, legal authority, arguments, and unresolved dependencies by issue.")
                matrix_service = SupportMatrixService()
                matrices = [matrix_service.generate(reasoning_graph, issue.id) for issue in state.legal_issues]
                state.support_matrices = [item.model_dump(mode="json") for item in matrices]
                yield event(StreamEventType.SUPPORT_MATRIX_COMPLETED, "reasoning_graph", "Issue support matrix complete", f"Prepared {len(matrices)} grounded issue view(s).", issues=len(matrices))
            else:
                state.support_matrices = []
                state.research_warnings.append("Graph validation failed; graph-aware synthesis was blocked.")

        if graph_is_valid:
            synthesis = LLMBasedPreliminarySynthesis(provider)
            yield event(StreamEventType.PRELIMINARY_SYNTHESIS_STARTED, "initial_summary", "Preparing preliminary research analysis", "Compiling the structured analysis with its authority links and limitations.")
            try:
                summary_text = await synthesis.synthesize(state)
                claim_validation = GroundedSynthesisValidator().validate(summary_text, state, reasoning_graph) if reasoning_graph else None
                if claim_validation and not claim_validation.valid:
                    state.research_warnings.append("Generated synthesis contained unsupported citations or quotations and was rejected.")
                else:
                    state.research_warnings.append(summary_text)
            except ProviderException as exc:
                # Synthesis is a summarizing step; a provider failure must not abort
                # an analysis that already has facts, issues, and authorities.
                state.research_warnings.append("Preliminary synthesis could not be generated (inference provider exhausted).")

    state.status = CaseStatus.NEEDS_CLARIFICATION if state.missing_facts else CaseStatus.ANALYZED
    state.updated_at = datetime.now(timezone.utc)
    research_summary = "Authoritative legal research has not yet been run." if not retrieval_tool else f"Research status: {state.research_status.value}."
    yield event(StreamEventType.ANALYSIS_COMPLETED, "initial_summary", "Initial analysis complete", f"This is preliminary information support, not legal advice. {research_summary}", status=state.status.value)

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from pydantic import BaseModel

from app.agent.prompts import legal_analyst, preliminary_synthesis, research_planner, sufficiency_evaluator
from app.domain.models import (
    AuthoritySupport,
    CaseState,
    IssueAnalysis,
    LegalAuthority,
    ResearchGap,
    ResearchGapType,
    ResearchIteration,
    ResearchPlan,
    ResearchAuthorityNeed,
    ResearchPriority,
    ResearchQuestion,
    ResearchQuestionStatus,
    ResearchStatus,
    ResearchSufficiency,
    SufficiencyLevel,
)


class PreliminarySynthesisOutput(BaseModel):
    summary: str


class FollowUpAnswerOutput(BaseModel):
    answer: str
    authority_ids: list[str] = []
from app.legal.repositories import CorpusCoverageService, InMemoryLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalPacket, LegalRetrievalResult, LegalSearchQuery
from app.legal.case_law import CaseLawSearchQuery
from app.providers.base import LLMProvider
from app.agent.routing.provider import ProviderException

if TYPE_CHECKING:
    from app.agent.research import RestrictedLegalRetrievalTool


@dataclass(frozen=True)
class ResearchActivity:
    kind: str
    title: str
    summary: str
    metadata: dict[str, object]


class LLMBasedResearchPlanner:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def plan(self, state: CaseState) -> ResearchPlan:
        facts_text = "\n".join(f"- {fact.statement}" for fact in state.established_facts)
        missing_text = "\n".join(f"- {fact.question} ({fact.materiality.value})" for fact in state.missing_facts)
        issues_text = "\n".join(f"- {issue.id}: {issue.category} — {issue.explanation}" for issue in state.legal_issues)
        jurisdiction = state.jurisdiction or "IN-CENTRAL"

        user_prompt = f"""CASE FACTS:
{facts_text or "No established facts."}

MISSING FACTS:
{missing_text or "No missing facts identified."}

PRELIMINARY LEGAL ISSUES:
{issues_text or "No issues identified."}

JURISDICTION: {jurisdiction}

Generate a bounded research plan with prioritized legal research questions. Each question must seek authoritative law, not assume a conclusion. Include search queries that the retrieval engine can execute."""

        plan = await self.provider.structured(
            system_prompt=research_planner.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=ResearchPlan,
        )
        for question in plan.questions:
            if not question.authority_needs:
                question.authority_needs = infer_authority_needs(question.question)
        return plan


def infer_authority_needs(question: str) -> list[ResearchAuthorityNeed]:
    """Conservative deterministic fallback; the LLM may request needs but cannot broaden tool access."""
    lowered = question.casefold()
    judicial = any(term in lowered for term in ("court", "judgment", "judgement", "precedent", "held", "distinguish", "interpreted", "applied", "case law", "overruled"))
    statutory = any(term in lowered for term in ("section", "article", "statute", "act", "provision", "elements", "governs"))
    if judicial and statutory:
        return [ResearchAuthorityNeed.STATUTE, ResearchAuthorityNeed.CASE_LAW]
    if judicial:
        return [ResearchAuthorityNeed.CASE_LAW]
    return [ResearchAuthorityNeed.STATUTE]


class LLMBasedLegalAnalyst:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def analyse(
        self,
        state: CaseState,
        authorities: dict[str, LegalRetrievalResult],
        gaps: list[ResearchGap],
    ) -> list[IssueAnalysis]:
        authorities_text = "\n\n".join(
            f"[{chunk_id}] {item.citation_label}\n{item.exact_text[:800]}"
            for chunk_id, item in authorities.items()
        )
        gaps_text = "\n".join(f"- {gap.id}: {gap.description}" for gap in gaps) if gaps else "None."
        facts_text = "\n".join(f"- {fact.statement}" for fact in state.established_facts)
        missing_text = "\n".join(f"- {fact.question}" for fact in state.missing_facts)

        analyses: list[IssueAnalysis] = []
        for issue in state.legal_issues:
            user_prompt = f"""ISSUE: {issue.category}
EXPLANATION: {issue.explanation}

ESTABLISHED FACTS:
{facts_text or "None."}

MISSING FACTS:
{missing_text or "None."}

RETRIEVED AUTHORITIES:
{authorities_text or "No authorities retrieved."}

KNOWN RESEARCH GAPS:
{gaps_text}

Produce a structured preliminary analysis for this issue only. Link every substantive legal proposition to authority chunk IDs. Distinguish user facts, legal authority, inference, and unresolved questions. Do not reach a legal conclusion."""

            try:
                analysis = await self.provider.structured(
                    system_prompt=legal_analyst.SYSTEM_PROMPT,
                    user_prompt=user_prompt,
                    schema=IssueAnalysis,
                )
                analysis.issue_id = issue.id
                analysis.issue = issue.category
                analyses.append(analysis)
            except ProviderException as exc:
                # One issue failing to infer must not abort the whole analysis;
                # every stored analysis remains fully schema-validated.
                state.research_warnings.append(
                    f"Could not complete analysis for issue '{issue.category}': provider exhausted."
                )
                continue
        return analyses


class LLMBasedSufficiencyEvaluator:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def evaluate(
        self,
        state: CaseState,
        authorities: dict[str, LegalRetrievalResult],
        gaps: list[ResearchGap],
        analyses: list[IssueAnalysis],
    ) -> ResearchSufficiency:
        authorities_summary = "\n".join(
            f"- {item.citation_label} ({item.document_id})" for item in authorities.values()
        ) or "No authorities retrieved."
        gaps_summary = "\n".join(f"- {gap.id} [{gap.gap_type.value}]: {gap.description}" for gap in gaps) if gaps else "No gaps."
        analyses_summary = "\n".join(
            f"- Issue {a.issue_id}: {len(a.authority_support)} authority links, gaps: {a.research_gaps}"
            for a in analyses
        )

        user_prompt = f"""CASE ISSUES: {", ".join(i.category for i in state.legal_issues)}

RETRIEVED AUTHORITIES:
{authorities_summary}

RESEARCH GAPS:
{gaps_summary}

ISSUE ANALYSES:
{analyses_summary}

CORPUS NOTE: Current corpus contains only Bharatiya Nyaya Sanhita 2023 and Indian Contract Act 1872. Evidence law, procedural law, limitation law, and constitutional law are NOT available.

Evaluate whether the retrieved authority is sufficient for a grounded preliminary analysis. Consider: relevant statutory authority, temporal applicability, material elements addressed, corpus coverage gaps, and whether major propositions have citation support. Return qualitative level: SUFFICIENT, PARTIAL, or INSUFFICIENT."""

        return await self.provider.structured(
            system_prompt=sufficiency_evaluator.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=ResearchSufficiency,
        )


class LLMBasedPreliminarySynthesis:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def synthesize(self, state: CaseState) -> str:
        analyses_text = "\n\n".join(
            f"ISSUE: {a.issue}\nASSESSMENT: {a.preliminary_assessment}\nUNCERTAINTY: {a.uncertainty}\nGAPS: {', '.join(a.research_gaps) or 'None'}"
            for a in state.issue_analyses
        )
        authorities_text = "\n".join(
            f"- {auth.citation}: {auth.provenance}" for auth in state.retrieved_authorities
        ) or "No authorities."
        gaps_text = "\n".join(f"- {gap.description}: {gap.reason}" for gap in state.research_gaps) or "No gaps."
        missing_text = "\n".join(f"- {fact.question}" for fact in state.missing_facts) or "None."
        matrices_text = json.dumps(state.support_matrices, default=str)[:12000] if state.support_matrices else "No validated support matrix is available."

        user_prompt = f"""CASE SUMMARY: {state.case_summary}

ISSUE ANALYSES:
{analyses_text}

RETRIEVED AUTHORITIES:
{authorities_text}

RESEARCH GAPS:
{gaps_text}

UNRESOLVED FACTS:
{missing_text}

RESEARCH STATUS: {state.research_status.value}

VALIDATED ISSUE SUPPORT MATRICES:
{matrices_text}

Produce a concise preliminary legal research analysis summary. State corpus limitations clearly. Do not add legal propositions without authority IDs. This is preliminary research support, not legal advice."""

        result = await self.provider.structured(
            system_prompt=preliminary_synthesis.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=PreliminarySynthesisOutput,
        )
        return result.summary


class LLMBasedFollowUpAnswerer:
    """Answers a bounded follow-up question using the same grounded primitives
    as the main pipeline: case record + retrieved authorities, schema-valid output."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def answer(self, state: CaseState, text: str, intent: str, fresh_authorities: list[LegalAuthority]) -> FollowUpAnswerOutput:
        from app.agent.prompts import follow_up

        facts_text = "\n".join(f"- {fact.statement}" for fact in state.established_facts) or "No established facts."
        missing_text = "\n".join(f"- {fact.question}" for fact in state.missing_facts) or "None."
        issues_text = "\n".join(f"- {issue.category}: {issue.explanation}" for issue in state.legal_issues) or "No preliminary issues."
        known_authorities = {item.id: item for item in state.retrieved_authorities}
        for authority in fresh_authorities:
            known_authorities.setdefault(authority.id, authority)
        authorities_text = "\n".join(
            f"- [{item.id}] {item.citation or item.title} ({item.provenance})" for item in known_authorities.values()
        ) or "No authorities retrieved."

        user_prompt = f"""CASE SUMMARY: {state.case_summary or state.raw_intake[:500]}

ESTABLISHED FACTS:
{facts_text}

PRELIMINARY ISSUES:
{issues_text}

UNRESOLVED QUESTIONS:
{missing_text}

RETRIEVED AUTHORITIES (only these may be cited, by ID in [brackets]):
{authorities_text}

USER INTENT: {intent}
USER TEXT: {text}

Process the user text according to their intent.
If the intent is hypothetical, treat the scenario as conditional and do not treat it as established fact.
If the intent is a correction or add_fact, update the analysis based on it.
Use only the authorities listed above; put their IDs in authority_ids. If the material needed is not available, say so plainly."""

        result = await self.provider.structured(
            system_prompt=follow_up.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=FollowUpAnswerOutput,
        )
        # Validation: drop any authority IDs the model produced that were never retrieved.
        valid_ids = set(known_authorities)
        result.authority_ids = [authority_id for authority_id in result.authority_ids if authority_id in valid_ids]
        return result


async def generate_search_queries(
    provider: LLMProvider,
    question: ResearchQuestion,
    max_queries: int = 3,
) -> list[str]:
    user_prompt = f"""RESEARCH QUESTION: {question.question}
PURPOSE: {question.purpose}
PRIORITY: {question.priority.value}

Generate up to {max_queries} search queries for a legal retrieval engine that searches Indian central statutes (BNS 2023, Contract Act 1872). Queries should be concise and targeted. Do not include explanatory text."""

    from pydantic import BaseModel

    class SearchQueries(BaseModel):
        queries: list[str]

    result = await provider.structured(
        system_prompt="Generate concise legal search queries for Indian statute retrieval. Return JSON with 'queries' array.",
        user_prompt=user_prompt,
        schema=SearchQueries,
    )
    return result.queries[:max_queries]


def _deduplicate_gaps(existing_gaps: list[ResearchGap], new_gap: ResearchGap) -> bool:
    """Check if a gap is a duplicate of an existing one. Returns True if duplicate found and merged."""
    for existing in existing_gaps:
        if (
            existing.gap_type == new_gap.gap_type
            and existing.issue_id == new_gap.issue_id
            and existing.research_question_id == new_gap.research_question_id
            and existing.required_document_or_domain == new_gap.required_document_or_domain
        ):
            existing.occurrence_count += 1
            existing.last_detected_iteration = new_gap.first_detected_iteration
            return True
    return False


def _classify_gap(
    question: ResearchQuestion,
    packet: LegalRetrievalPacket,
    coverage_service: CorpusCoverageService,
    iteration: int,
) -> ResearchGap | None:
    """Classify a research gap by type with deterministic logic."""
    lowered = " ".join(question.search_queries).lower()

    # Corpus coverage gaps - check deterministically
    missing_domains = coverage_service.missing_domains_for_query(lowered)
    if missing_domains:
        return ResearchGap(
            id=f"gap-{question.id}-corpus",
            issue_id=question.issue_id,
            research_question_id=question.id,
            gap_type=ResearchGapType.CORPUS_COVERAGE_GAP,
            description=f"Required authoritative material unavailable: {', '.join(missing_domains)}.",
            reason=f"The current corpus does not contain {', '.join(missing_domains)}.",
            retryable=False,
            required_document_or_domain=", ".join(missing_domains),
            suggested_query=question.search_queries[0] if question.search_queries else None,
            next_queries=[],
            first_detected_iteration=iteration,
            last_detected_iteration=iteration,
            occurrence_count=1,
        )

    # Fact gaps - check if the gap is about missing facts
    if any(term in lowered for term in ("gift or loan", "what exactly was agreed", "terms of", "whether")):
        return ResearchGap(
            id=f"gap-{question.id}-fact",
            issue_id=question.issue_id,
            research_question_id=question.id,
            gap_type=ResearchGapType.FACT_GAP,
            description="Legal research cannot resolve this without a material factual clarification.",
            reason="The answer depends on a case fact that is currently missing.",
            retryable=False,
            required_document_or_domain=None,
            suggested_query=None,
            next_queries=[],
            first_detected_iteration=iteration,
            last_detected_iteration=iteration,
            occurrence_count=1,
        )

    # Support gap - some authority retrieved but insufficient for key propositions
    if packet.results and len(packet.results) < 3:
        return ResearchGap(
            id=f"gap-{question.id}-support",
            issue_id=question.issue_id,
            research_question_id=question.id,
            gap_type=ResearchGapType.SUPPORT_GAP,
            description="Retrieved authority is insufficient to fully support the legal analysis.",
            reason="Additional authority may strengthen the grounding for key propositions.",
            retryable=True,
            required_document_or_domain=None,
            suggested_query=question.search_queries[0] if question.search_queries else None,
            next_queries=question.search_queries,
            first_detected_iteration=iteration,
            last_detected_iteration=iteration,
            occurrence_count=1,
        )

    # Retrieval gap - no results at all
    if not packet.results:
        return ResearchGap(
            id=f"gap-{question.id}-retrieval",
            issue_id=question.issue_id,
            research_question_id=question.id,
            gap_type=ResearchGapType.RETRIEVAL_GAP,
            description="No sufficient authoritative material was retrieved for this question.",
            reason="Current corpus coverage or query specificity may be insufficient.",
            retryable=True,
            required_document_or_domain=None,
            suggested_query=question.search_queries[0] if question.search_queries else None,
            next_queries=question.search_queries,
            first_detected_iteration=iteration,
            last_detected_iteration=iteration,
            occurrence_count=1,
        )

    return None


async def run_research_loop(
    state: CaseState,
    provider: LLMProvider,
    retrieval_tool: "RestrictedLegalRetrievalTool",
    max_iterations: int = 3,
    max_queries_per_question: int = 3,
    max_authorities_per_question: int = 3,
    max_total_authorities: int = 20,
) -> None:
    """Main research execution loop with gap-aware branch termination."""
    planner = LLMBasedResearchPlanner(provider)
    analyst = LLMBasedLegalAnalyst(provider)
    sufficiency = LLMBasedSufficiencyEvaluator(provider)

    # Get repository from the retrieval tool's service
    # The tool wraps LegalRetrievalService which has a repository
    from app.legal.retrieval import LegalRetrievalService
    repository = None
    # Access the underlying service's repository
    if hasattr(retrieval_tool, "_service") and hasattr(retrieval_tool._service, "repository"):
        repository = retrieval_tool._service.repository
    elif hasattr(retrieval_tool, "_LegalRetrievalService__repository"):
        repository = retrieval_tool._LegalRetrievalService__repository

    if repository is None:
        # Fallback: create a coverage service that knows nothing
        from app.legal.repositories import InMemoryLegalCorpusRepository
        repository = InMemoryLegalCorpusRepository()

    coverage_service = CorpusCoverageService(repository)

    def blocking_missing_facts(state: CaseState) -> list[str]:
        markers = ("gift", "loan", "repayment", "what exactly was agreed")
        return [
            fact.question
            for fact in state.missing_facts
            if fact.materiality.value == "high" and any(marker in fact.question.lower() for marker in markers)
        ]

    def retain(packet: LegalRetrievalPacket) -> list[LegalRetrievalResult]:
        retained: list[LegalRetrievalResult] = []
        seen: set[str] = set()
        for result in packet.results:
            section_key = "/".join(result.legal_path.split("/")[:2])
            if section_key in seen:
                continue
            seen.add(section_key)
            retained.append(result)
            if len(retained) >= max_authorities_per_question:
                break
        return retained

    blocking = blocking_missing_facts(state)
    if blocking:
        state.research_status = ResearchStatus.BLOCKED
        gap = ResearchGap(
            id="gap-blocking-facts",
            description="Research paused pending a material factual clarification.",
            reason="; ".join(blocking),
            blocking=True,
            gap_type=ResearchGapType.FACT_GAP,
            retryable=False,
        )
        state.research_gaps.append(gap)
        yield ResearchActivity("research_gap", "Material clarification needed", gap.reason, {"blocking": True})
        return

    state.research_status = ResearchStatus.IN_PROGRESS
    plan = await planner.plan(state)
    state.research_plan = plan

    for question in plan.questions:
        yield ResearchActivity("question", "Research question created", question.question, {"question_id": question.id, "issue_id": question.issue_id})

    cache: dict[str, LegalRetrievalPacket] = {}
    case_cache: dict[str, object] = {}
    authorities: dict[str, LegalRetrievalResult] = {}

    # Track per-question state
    question_states: dict[str, ResearchQuestionStatus] = {q.id: ResearchQuestionStatus.PENDING for q in plan.questions}
    question_gaps: dict[str, list[ResearchGap]] = {q.id: [] for q in plan.questions}

    # All gaps across all questions
    all_gaps: list[ResearchGap] = []

    pending = list(plan.questions)
    total_retrieval_calls = 0
    max_retrieval_calls = max_iterations * max_queries_per_question * len(plan.questions) * 2  # generous budget

    for iteration in range(1, max_iterations + 1):
        # Only process questions that are still active (retryable)
        active_questions = [
            q for q in pending
            if question_states.get(q.id, ResearchQuestionStatus.PENDING) in {
                ResearchQuestionStatus.PENDING,
                ResearchQuestionStatus.IN_PROGRESS,
            }
        ]

        if not active_questions:
            break

        trace = ResearchIteration(iteration=iteration, question_ids=[item.id for item in active_questions])
        yield ResearchActivity("iteration", f"Research iteration {iteration}", f"Researching {len(active_questions)} question(s).", {"iteration": iteration})
        iteration_gaps: list[ResearchGap] = []

        for question in active_questions:
            question.status = "in_progress"
            question_states[question.id] = ResearchQuestionStatus.IN_PROGRESS
            if not question.search_queries:
                question.search_queries = await generate_search_queries(provider, question, max_queries_per_question)

            question_retrieved_any = False
            for search_text in question.search_queries[:max_queries_per_question]:
                if total_retrieval_calls >= max_retrieval_calls:
                    break
                trace.searches.append(search_text)
                packet = None
                if ResearchAuthorityNeed.STATUTE in question.authority_needs:
                    yield ResearchActivity("search_started", "Searching legal corpus", search_text, {"question_id": question.id})
                    packet = cache.get(search_text)
                    if packet is None:
                        packet = await retrieval_tool.search_legal_authorities(LegalSearchQuery(query_text=search_text, limit=max_authorities_per_question))
                        cache[search_text] = packet
                        total_retrieval_calls += 1
                    retained = retain(packet)
                    for item in retained:
                        if len(authorities) >= max_total_authorities:
                            break
                        authorities[item.provenance["chunk_id"]] = item
                        trace.retained_authority_ids.append(item.provenance["chunk_id"])
                        yield ResearchActivity("authority", "Authority retained", item.citation_label, {"question_id": question.id, "chunk_id": item.provenance["chunk_id"], "source_url": item.source_url})
                        question_retrieved_any = True
                    yield ResearchActivity("search_completed", "Legal search complete", f"Retained {len(retained)} authority item(s).", {"question_id": question.id, "results": len(packet.results)})

                if ResearchAuthorityNeed.CASE_LAW in question.authority_needs:
                    yield ResearchActivity("case_law_search_started", "Searching judicial interpretation", search_text, {"question_id": question.id})
                    case_packet = case_cache.get(search_text)
                    if case_packet is None:
                        case_packet = await retrieval_tool.search_case_law(CaseLawSearchQuery(query_text=search_text, limit=max_authorities_per_question, current_case_jurisdiction=state.jurisdiction))
                        case_cache[search_text] = case_packet
                        total_retrieval_calls += 1
                    retained_cases = case_packet.results[:max_authorities_per_question]
                    yield ResearchActivity("precedent_comparison_started", "Comparing relevant precedent", "Applying relevance, court level, jurisdiction, status, and provenance signals.", {"question_id": question.id})
                    for case_item in retained_cases:
                        authority_id = str(case_item.chunk_id)
                        state.retrieved_authorities = [item for item in state.retrieved_authorities if item.id != authority_id]
                        state.retrieved_authorities.append(LegalAuthority(
                            id=authority_id, title=case_item.case_name, provenance=case_item.source_url,
                            citation=case_item.citation_label, source_type="case_law",
                            judgment_id=case_item.judgment_id,
                            paragraph_ids=[str(value) for value in case_item.paragraph_ids],
                            court=case_item.court.name, decision_date=case_item.decision_date.isoformat(),
                            binding_status=case_item.binding_status.value, exact_text=case_item.exact_text,
                        ))
                        yield ResearchActivity("precedent_retrieved", "Judicial authority retained", case_item.citation_label, {"question_id": question.id, "judgment_id": case_item.judgment_id, "chunk_id": authority_id, "paragraph_ids": [str(value) for value in case_item.paragraph_ids], "source_url": case_item.source_url})
                        question_retrieved_any = True
                    yield ResearchActivity("case_law_search_completed", "Judicial search complete", f"Retained {len(retained_cases)} precedent item(s).", {"question_id": question.id, "results": len(retained_cases)})
                    yield ResearchActivity("precedent_comparison_completed", "Precedent comparison complete", f"{len(retained_cases)} relevant precedent item(s) retained.", {"question_id": question.id, "results": len(retained_cases)})

                gap = _classify_gap(question, packet, coverage_service, iteration) if packet is not None else None
                if gap:
                    # Deduplicate
                    if not _deduplicate_gaps(all_gaps, gap):
                        all_gaps.append(gap)
                        iteration_gaps.append(gap)
                        question_gaps[question.id].append(gap)
                        yield ResearchActivity("research_gap", "Research gap detected", gap.description, {
                            "gap_id": gap.id,
                            "issue_id": gap.issue_id,
                            "gap_type": gap.gap_type.value,
                            "retryable": gap.retryable,
                        })

            # Determine question status based on gaps
            question_gap_list = question_gaps[question.id]
            if any(g.gap_type == ResearchGapType.CORPUS_COVERAGE_GAP for g in question_gap_list):
                question.status = "blocked_by_corpus"
                question_states[question.id] = ResearchQuestionStatus.BLOCKED_BY_CORPUS
                yield ResearchActivity("research_gap", "Research branch blocked by corpus coverage", f"Question {question.id} terminated: required corpus unavailable.", {
                    "question_id": question.id,
                    "status": "blocked_by_corpus",
                })
            elif any(g.gap_type == ResearchGapType.FACT_GAP for g in question_gap_list):
                question.status = "blocked_by_fact"
                question_states[question.id] = ResearchQuestionStatus.BLOCKED_BY_FACT
                yield ResearchActivity("research_gap", "Research branch blocked by missing fact", f"Question {question.id} requires factual clarification.", {
                    "question_id": question.id,
                    "status": "blocked_by_fact",
                })
            elif question_retrieved_any and not any(g.gap_type in {ResearchGapType.SUPPORT_GAP, ResearchGapType.RETRIEVAL_GAP} for g in question_gap_list):
                question.status = "sufficient"
                question_states[question.id] = ResearchQuestionStatus.SUFFICIENT
                yield ResearchActivity("question", "Research question complete", f"Question {question.id} has sufficient authority.", {
                    "question_id": question.id,
                    "status": "sufficient",
                })
            elif any(g.gap_type == ResearchGapType.SUPPORT_GAP for g in question_gap_list):
                question.status = "partial"
                question_states[question.id] = ResearchQuestionStatus.PARTIAL
            else:
                question.status = "exhausted"
                question_states[question.id] = ResearchQuestionStatus.EXHAUSTED

        case_law_authorities = [item for item in state.retrieved_authorities if item.source_type == "case_law"]
        state.retrieved_authorities = [
            LegalAuthority(id=chunk_id, title=item.citation_label, provenance=item.source_url, citation=item.citation_label)
            for chunk_id, item in authorities.items()
        ] + case_law_authorities
        state.research_gaps.extend(iteration_gaps)
        trace.gaps = [gap.id for gap in iteration_gaps]

        yield ResearchActivity("analysis_started", "Preparing issue analysis", "Linking preliminary issues only to retained authorities.", {})
        analyses = await analyst.analyse(state, authorities, all_gaps)
        state.issue_analyses = analyses
        for analysis in analyses:
            yield ResearchActivity("issue_analysis", "Issue analysis completed", analysis.issue, {"issue_id": analysis.issue_id, "supports": len(analysis.authority_support)})

        yield ResearchActivity("sufficiency_started", "Checking research completeness", "Checking authority support, gaps, and corpus coverage.", {})
        sufficiency_result = await sufficiency.evaluate(state, authorities, all_gaps, analyses)
        trace.sufficiency = sufficiency_result
        state.research_iterations.append(trace)
        yield ResearchActivity("sufficiency", "Research completeness checked", "; ".join(sufficiency_result.reasons), {"level": sufficiency_result.level.value})

        # Determine next pending questions - only retryable ones
        pending = [
            q for q in plan.questions
            if question_states.get(q.id) in {ResearchQuestionStatus.IN_PROGRESS, ResearchQuestionStatus.PARTIAL}
            and any(
                g.gap_type in {ResearchGapType.RETRIEVAL_GAP, ResearchGapType.SUPPORT_GAP}
                for g in question_gaps.get(q.id, [])
            )
        ]

        if sufficiency_result.level == SufficiencyLevel.SUFFICIENT:
            # Mark all non-blocked questions as sufficient
            for q in plan.questions:
                if question_states.get(q.id) not in {ResearchQuestionStatus.BLOCKED_BY_CORPUS, ResearchQuestionStatus.BLOCKED_BY_FACT}:
                    question_states[q.id] = ResearchQuestionStatus.SUFFICIENT
            state.research_status = ResearchStatus.COMPLETE
            break

        if iteration == max_iterations and pending:
            state.research_warnings.append("Research iteration limit reached; unresolved gaps remain.")
            state.research_status = ResearchStatus.INCOMPLETE
            # Mark remaining pending as exhausted
            for q in pending:
                question_states[q.id] = ResearchQuestionStatus.EXHAUSTED

    # Final status determination
    if state.research_status == ResearchStatus.IN_PROGRESS:
        has_corpus_gaps = any(qs == ResearchQuestionStatus.BLOCKED_BY_CORPUS for qs in question_states.values())
        has_fact_gaps = any(qs == ResearchQuestionStatus.BLOCKED_BY_FACT for qs in question_states.values())
        has_sufficient = any(qs == ResearchQuestionStatus.SUFFICIENT for qs in question_states.values())

        if has_corpus_gaps and not has_sufficient:
            state.research_status = ResearchStatus.INCOMPLETE
        elif has_fact_gaps and not has_sufficient:
            state.research_status = ResearchStatus.INCOMPLETE
        elif has_sufficient and (has_corpus_gaps or has_fact_gaps):
            state.research_status = ResearchStatus.INCOMPLETE  # PARTIAL would be better but enum doesn't have it
        elif has_sufficient:
            state.research_status = ResearchStatus.COMPLETE
        else:
            state.research_status = ResearchStatus.INCOMPLETE
            
    # Deterministic C1 override to prevent empty-research completion
    if state.research_status == ResearchStatus.COMPLETE:
        from app.legal.sufficiency import ResearchSufficiencyService, SufficiencyStatus
        from app.legal.research_models import ResearchQuestion as C1Question, ResearchQuestionStatus as C1Status
        from app.legal.corpus import CorpusCapabilities, StatuteCapabilities, PrecedentCapabilities
        
        c1_questions = []
        for q in plan.questions:
            qs = question_states.get(q.id)
            status = C1Status.OPEN
            if qs == ResearchQuestionStatus.SUFFICIENT:
                status = C1Status.ANSWERED
            elif qs == ResearchQuestionStatus.BLOCKED_BY_CORPUS:
                status = C1Status.CORPUS_COVERAGE_GAP
            elif qs == ResearchQuestionStatus.EXHAUSTED:
                status = C1Status.UNRESOLVED
            # plan.questions carry issue_id as a string (e.g. 'issue-1'); C1Question requires a UUID.
            try:
                _issue_id = UUID(q.issue_id) if q.issue_id else uuid4()
            except (ValueError, AttributeError, TypeError):
                _issue_id = uuid5(NAMESPACE_URL, str(q.issue_id))
            c1_questions.append(C1Question(issue_id=_issue_id, text=q.question, status=status))
            
        # Get actual capabilities from retrieval tool if possible, else mock basic capability
        # In actual system, we inject the corpus capabilities
        dummy_caps = CorpusCapabilities(
            corpus_revision="v2",
            statutes=StatuteCapabilities(document_count=0, provision_count=0, chunk_count=0, covered_domains=[]),
            precedent=PrecedentCapabilities(supreme_court_count=0, high_court_available=False, tribunal_available=False, chunk_count=0),
            embedding_profiles=[],
            source_domains=[]
        )
        # If no authorities were retrieved at all, the status MUST be INCOMPLETE
        if not state.retrieved_authorities:
            state.research_status = ResearchStatus.INCOMPLETE

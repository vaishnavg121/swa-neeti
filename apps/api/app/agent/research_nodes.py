from __future__ import annotations

from app.agent.nodes import CASE_DOCUMENTS, documents_section
import asyncio
import re
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING
from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from pydantic import BaseModel, field_validator

from app.agent.grounding import attribute_admissions, disputed_facts, place_user_points, reconcile_gaps, related_source_ids
from app.agent.intake_checks import ACKNOWLEDGMENT_QUERY, acknowledgment_issue_id
from app.agent.prompts import legal_analyst, preliminary_synthesis, research_planner, sufficiency_evaluator
from app.domain.models import (
    FactStatus,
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


class CaseAnswerOutput(BaseModel):
    bottom_line: str = ""
    likely_classification: str = ""
    core_problem: str = ""
    outlook: str = ""
    your_side: list[str] = []
    other_side: list[str] = []
    options: list[str] = []
    turning_points: list[str] = []
    authority_ids: list[str] = []


class PreliminarySynthesisOutput(BaseModel):
    # ``answer`` comes first and is required: models write fields in schema order, and with it
    # optional and last, short syntheses stopped after the summary and the user got no direct
    # answer (2 of 3 local NVIDIA runs, 2026-12-18). A reply without it fails validation, so the
    # router retries it like any other malformed output.
    answer: CaseAnswerOutput
    summary: str

    @field_validator("answer")
    @classmethod
    def _answer_has_bottom_line(cls, value: CaseAnswerOutput) -> CaseAnswerOutput:
        if not value.bottom_line.strip():
            raise ValueError("answer.bottom_line is empty")
        return value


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
        facts_text = "\n".join(f"- {fact.statement}" for fact in state.current_facts)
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


def deterministic_research_plan(state: CaseState) -> ResearchPlan:
    """One research question per identified issue, searched with the issue's own words."""
    questions = []
    for index, issue in enumerate(state.legal_issues[:8], start=1):
        questions.append(ResearchQuestion(
            id=f"rq-{index}", issue_id=issue.id,
            question=f"What law governs: {issue.category}?",
            purpose=issue.explanation,
            search_queries=[issue.category, f"{issue.category} {issue.explanation}"[:160]],
            authority_needs=[ResearchAuthorityNeed.STATUTE, ResearchAuthorityNeed.CASE_LAW],
        ))
    return ResearchPlan(summary="Research questions derived from the identified issues.", questions=questions)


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
    """F1-style issue evaluation: one structured call per issue, run with bounded concurrency.

    Each issue sees the authorities retrieved for its own research questions, then a few
    retrieved for related issues, which keeps prompts small. Every returned authority link is
    validated against the supplied ids: unsupported links are removed, never repaired.
    """
    def __init__(self, provider: LLMProvider, max_concurrency: int = 6, max_authorities_per_issue: int = 8, max_related_authorities: int = 6):
        self.provider = provider
        self.max_concurrency = max_concurrency
        self.max_authorities_per_issue = max_authorities_per_issue
        self.max_related_authorities = max_related_authorities

    async def analyse(
        self,
        state: CaseState,
        authorities: dict[str, LegalRetrievalResult],
        gaps: list[ResearchGap],
        authority_texts: dict[str, tuple[str, str]] | None = None,
        issue_authority_ids: dict[str, list[str]] | None = None,
    ) -> list[IssueAnalysis]:
        import asyncio
        packets: dict[str, tuple[str, str]] = dict(authority_texts or {})
        for chunk_id, item in authorities.items():
            packets.setdefault(chunk_id, (item.citation_label, item.exact_text))
        facts_text = "\n".join(f"- {fact.statement}" + (" (disputed)" if fact.status.value == "disputed" else "") for fact in state.current_facts)
        own_disputed = "\n".join(f"- {fact.statement}" for fact in disputed_facts(state)[0]) or "None."
        missing_text = "\n".join(f"- {fact.question}" for fact in state.missing_facts)
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def one(issue) -> IssueAnalysis | None:
            ids = [i for i in (issue_authority_ids or {}).get(issue.id, []) if i in packets] or list(packets)
            ids = list(dict.fromkeys(ids))[: self.max_authorities_per_issue]
            questions = [q for q in state.research_plan.questions if q.issue_id == issue.id] if state.research_plan else []
            subject = " ".join([issue.category, issue.explanation, *(text for q in questions for text in [q.question, *q.search_queries])])
            related = related_source_ids(subject, ids, packets, set(authority_texts or {}), self.max_related_authorities)

            def passages(chosen: list[str]) -> str:
                return "\n\n".join(f"[{cid}] {packets[cid][0]}\n{packets[cid][1][:700]}" for cid in chosen)
            issue_gaps = [gap for gap in gaps if gap.issue_id in (None, issue.id)]
            gaps_text = "\n".join(f"- {gap.description}" for gap in issue_gaps[:6]) or "None."
            user_prompt = f"""ISSUE: {issue.category}
EXPLANATION: {issue.explanation}

CASE FACTS (user assertions unless marked otherwise):
{facts_text or "None."}

DISPUTED FACTS THE USER ASSERTS (these help the user, so they belong in supporting_facts):
{own_disputed}

MISSING INFORMATION:
{missing_text or "None."}{documents_section()}

RETRIEVED AUTHORITIES (cite only ids shown here or in the next section):
{passages(ids) or "No authorities retrieved."}

ALSO RETRIEVED FOR RELATED ISSUES (cite only where they bear on this issue):
{passages(related) or "None."}

KNOWN RESEARCH GAPS:
{gaps_text}

Analyse this issue only."""
            async with semaphore:
                try:
                    analysis = await self.provider.structured(system_prompt=legal_analyst.SYSTEM_PROMPT, user_prompt=user_prompt, schema=IssueAnalysis)
                except ProviderException:
                    state.research_warnings.append(f"Analysis of the issue '{issue.category}' could not be completed because the inference provider did not return a valid result.")
                    return None
            allowed = set(ids) | set(related)
            kept = [support for support in analysis.authority_support if support.chunk_ids and all(cid in allowed for cid in support.chunk_ids)]
            dropped = len(analysis.authority_support) - len(kept)
            if dropped:
                analysis.research_gaps.append(f"{dropped} proposition(s) were removed because they cited material that was not retrieved.")
            for support in kept:
                support.citation_labels = [packets[cid][0] for cid in support.chunk_ids]
            analysis.authority_support = kept
            analysis.preliminary_assessment = attribute_admissions(analysis.preliminary_assessment, case_record(state))
            analysis.uncertainty = attribute_admissions(analysis.uncertainty, case_record(state))
            analysis.supporting_facts, analysis.adverse_facts = place_user_points(analysis.supporting_facts, analysis.adverse_facts, state)
            analysis.issue_id = issue.id
            analysis.issue = issue.category
            return analysis

        results = await asyncio.gather(*[one(issue) for issue in state.legal_issues])
        analyses = [item for item in results if item is not None]
        reconcile_gaps(analyses, packets)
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

CORPUS NOTE: The corpus contains Indian central statutes (Contract Act 1872, Consumer Protection Act 2019, Limitation Act 1963, BNS 2023, BSA 2023, BNSS 2023, IT Act 2000, Constitution) and a small set of Supreme Court judgments. State laws (for example rent control statutes), the Code of Civil Procedure and most High Court decisions are NOT available.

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
        return (await self.synthesize_with_answer(state)).summary

    async def synthesize_with_answer(self, state: CaseState) -> PreliminarySynthesisOutput:
        return await self.complete(self.build_prompt(state))

    async def complete(self, user_prompt: str) -> PreliminarySynthesisOutput:
        return await self.provider.structured(
            system_prompt=preliminary_synthesis.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=PreliminarySynthesisOutput,
        )

    def build_prompt(self, state: CaseState, include_matrices: bool = True) -> str:
        analyses_text = "\n\n".join(
            f"ISSUE: {a.issue}\nASSESSMENT: {a.preliminary_assessment}\nUNCERTAINTY: {a.uncertainty}\nSOURCES CITED: {'; '.join(dict.fromkeys(label for s in a.authority_support for label in s.citation_labels)) or 'None'}\nGAPS: {', '.join(a.research_gaps) or 'None'}"
            for a in state.issue_analyses
        )
        authorities_text = "\n".join(
            f"- [{auth.id}] {auth.citation or auth.title}: {auth.provenance}" for auth in state.retrieved_authorities
        ) or "No authorities."
        issues_text = "\n".join(f"- {issue.category}: {issue.explanation}" for issue in state.legal_issues) or "None."
        own_disputed, other_disputed = disputed_facts(state)
        disputed_text = "\n".join([f"- {fact.statement} (the user's point; the other side disputes it)" for fact in own_disputed] + [f"- {fact.statement} (the other side's point; the user disputes it)" for fact in other_disputed]) or "None."
        sides_text = "\n\n".join(
            f"ISSUE: {a.issue}\nPOINTS FOR THE USER: {'; '.join(a.supporting_facts) or 'None recorded'}\nPOINTS FOR THE OTHER SIDE / WEAKNESSES: {'; '.join(a.adverse_facts) or 'None recorded'}\nWHAT THE LAW REQUIRES: {'; '.join(a.applicable_principles) or 'Not stated'}"
            for a in state.issue_analyses
        ) or "None."
        gaps_text = "\n".join(f"- {gap.description}: {gap.reason}" for gap in state.research_gaps) or "No gaps."
        missing_text = "\n".join(f"- {fact.question}" for fact in state.missing_facts) or "None."
        matrices_text = json.dumps(state.support_matrices, default=str)[:12000] if include_matrices and state.support_matrices else "No validated support matrix is available."

        current_facts = "\n".join(f"- {fact.statement}" for fact in state.established_facts if fact.status != FactStatus.SUPERSEDED) or "None."
        user_prompt = f"""CASE SUMMARY: {state.case_summary}

CURRENT FACTS (these include the user's later corrections and prevail over the summary wherever they differ):
{current_facts}

LEGAL ISSUES IDENTIFIED:
{issues_text}

DISPUTED FACTS:
{disputed_text}

ISSUE ANALYSES:
{analyses_text}

BOTH SIDES, PER ISSUE:
{sides_text}

RETRIEVED AUTHORITIES:
{authorities_text}

RESEARCH GAPS:
{gaps_text}

UNRESOLVED FACTS:
{missing_text}

RESEARCH STATUS: {state.research_status.value}

VALIDATED ISSUE SUPPORT MATRICES:
{matrices_text}{documents_section()}

Produce `answer` first (the direct answer the user reads first; it is required and must include `bottom_line`), then `summary` (a concise preliminary legal research analysis summary). Where an uploaded document's text bears on a point (for example a clause on deductions or condition on return), say what the clause says and that it is the document's text. State corpus limitations clearly. Do not add legal propositions without authority IDs. This is preliminary research support, not legal advice."""
        if not include_matrices:
            user_prompt = user_prompt.replace("VALIDATED ISSUE SUPPORT MATRICES:\nNo validated support matrix is available.", "VALIDATED ISSUE SUPPORT MATRICES:\nNot included; the issue analyses and authorities above are the validated findings.")
        return user_prompt


class LLMBasedFollowUpAnswerer:
    """Answers a bounded follow-up question using the same grounded primitives
    as the main pipeline: case record + retrieved authorities, schema-valid output."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def answer(self, state: CaseState, text: str, intent: str, fresh_authorities: list[LegalAuthority]) -> FollowUpAnswerOutput:
        from app.agent.prompts import follow_up

        active_facts = [fact for fact in state.established_facts if fact.status != FactStatus.SUPERSEDED]
        facts_text = "\n".join(f"- {fact.statement}" for fact in active_facts) or "No established facts."
        superseded = [fact for fact in state.established_facts if fact.status == FactStatus.SUPERSEDED]
        superseded_text = "\n".join(f"- (replaced) {fact.statement}" for fact in superseded) or "None."
        missing_text = "\n".join(f"- {fact.question}" for fact in state.missing_facts if fact.status == FactStatus.MISSING) or "None."
        issues_text = "\n".join(f"- {issue.category}: {issue.explanation}" for issue in state.legal_issues) or "No preliminary issues."

        # Most relevant first: fresh retrieval for this message, then authorities the analysis
        # relied on, then the rest. One excerpt per judgment; bounded prompt size.
        relied = {chunk for analysis in state.issue_analyses for support in analysis.authority_support for chunk in support.chunk_ids}
        ordered: list[LegalAuthority] = list(fresh_authorities)
        ordered += [a for a in state.retrieved_authorities if a.id in relied]
        ordered += [a for a in state.retrieved_authorities if a.id not in relied]
        known_authorities: dict[str, LegalAuthority] = {}
        seen_judgments: set[str] = set()
        for authority in ordered:
            if authority.id in known_authorities:
                continue
            judgment = getattr(authority, "judgment_id", None)
            if judgment:
                if str(judgment) in seen_judgments:
                    continue
                seen_judgments.add(str(judgment))
            known_authorities[authority.id] = authority
            if len(known_authorities) >= 14:
                break
        def excerpt(item: LegalAuthority) -> str:
            body = " ".join((item.exact_text or "").split())[:420]
            kind = "Judgment" if item.source_type == "case_law" else "Statute"
            return f"- [{item.id}] {kind}: {item.citation or item.title}\n  Excerpt: {body or '(no excerpt)'}"
        authorities_text = "\n".join(excerpt(item) for item in known_authorities.values()) or "No authorities retrieved."
        instruction = follow_up.INTENT_INSTRUCTIONS.get(intent, follow_up.INTENT_INSTRUCTIONS["case_assessment"])

        user_prompt = f"""CASE SUMMARY: {state.case_summary or state.raw_intake[:500]}

CURRENT FACTS (user statements unless marked otherwise):
{facts_text}

REPLACED BY LATER CORRECTIONS (history only, do not rely on):
{superseded_text}

PRELIMINARY ISSUES:
{issues_text}

UNRESOLVED QUESTIONS:
{missing_text}{documents_section()}

AUTHORITIES (only these may be cited, by the id in [brackets]):
{authorities_text}

USER MESSAGE ({intent}): {text}

INSTRUCTION: {instruction}"""

        result = await self.provider.structured(
            system_prompt=follow_up.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=FollowUpAnswerOutput,
        )
        # Validation: keep only authorities that were in the prompt. Models often echo the id
        # with its brackets, or give the citation instead; when they return none, link the
        # supplied authorities the answer names explicitly, so the user can open the text.
        inline = [token for token in _INLINE_ID.findall(result.answer or "") if token in known_authorities]
        result.authority_ids = resolve_cited_authorities(list(result.authority_ids) + inline, result.answer, known_authorities)
        # Internal ids are never shown to the user; the cited sources appear as chips instead.
        result.answer = _INLINE_ID_SPAN.sub("", result.answer or "").replace(" .", ".").replace(" ,", ",").strip()
        return result


async def generate_search_queries(
    provider: LLMProvider,
    question: ResearchQuestion,
    max_queries: int = 3,
) -> list[str]:
    user_prompt = f"""RESEARCH QUESTION: {question.question}
PURPOSE: {question.purpose}
PRIORITY: {question.priority.value}

Generate up to {max_queries} concise keyword search queries for a retrieval engine over Indian central statutes (Contract Act 1872, Consumer Protection Act 2019, Limitation Act 1963, BNS 2023, BSA 2023, BNSS 2023, IT Act 2000, Constitution) and Supreme Court judgments. Do not include explanatory text."""

    from pydantic import BaseModel

    class SearchQueries(BaseModel):
        queries: list[str]

    try:
        result = await provider.structured(
            system_prompt="Generate concise legal search queries for Indian statute retrieval. Return JSON with 'queries' array.",
            user_prompt=user_prompt,
            schema=SearchQueries,
        )
        return [q for q in result.queries if q.strip()][:max_queries] or [question.question]
    except ProviderException:
        # Retrieval is deterministic; searching with the question text itself is a truthful fallback.
        return [question.question]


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


def semaphore_bound(limit: int):
    """Wrap awaitables so at most ``limit`` run at once."""
    semaphore = asyncio.Semaphore(max(1, limit))

    async def bounded(awaitable):
        async with semaphore:
            return await awaitable
    return bounded


async def run_research_loop(
    state: CaseState,
    provider: LLMProvider,
    retrieval_tool: "RestrictedLegalRetrievalTool",
    max_iterations: int = 3,
    max_queries_per_question: int = 3,
    max_authorities_per_question: int = 3,
    max_total_authorities: int = 20,
    max_parallel_searches: int = 6,
    missing_ready: "Callable[[], Awaitable[None]] | None" = None,
):
    """Research the identified issues once the open questions are known."""
    limits = dict(max_iterations=max_iterations, max_queries_per_question=max_queries_per_question, max_authorities_per_question=max_authorities_per_question, max_total_authorities=max_total_authorities, max_parallel_searches=max_parallel_searches)
    if missing_ready is not None:
        # The planner and the issue analyses read the open questions, so research starts only
        # once they are known: speed never changes what the models are given.
        await missing_ready()
    async for activity in _run_research(state, provider, retrieval_tool, **limits):
        yield activity


def blocking_missing_facts(state: CaseState) -> list[str]:
    # Only characterisation questions that decide which body of law applies pause research.
    markers = ("gift or loan", "gift or a loan", "what exactly was agreed")
    return [
        fact.question
        for fact in state.missing_facts
        if fact.materiality.value == "high" and any(marker in fact.question.lower() for marker in markers)
    ]


def _pause_for_clarification(state: CaseState) -> "ResearchActivity":
    state.research_status = ResearchStatus.BLOCKED
    gap = ResearchGap(
        id="gap-blocking-facts",
        description="Research paused pending a material factual clarification.",
        reason="; ".join(blocking_missing_facts(state)),
        blocking=True,
        gap_type=ResearchGapType.FACT_GAP,
        retryable=False,
    )
    state.research_gaps.append(gap)
    return ResearchActivity("research_gap", "Material clarification needed", gap.reason, {"blocking": True})


_ACKNOWLEDGMENT_QUESTION = "rq-acknowledgment"


async def _run_research(
    state: CaseState,
    provider: LLMProvider,
    retrieval_tool: "RestrictedLegalRetrievalTool",
    max_iterations: int = 3,
    max_queries_per_question: int = 3,
    max_authorities_per_question: int = 3,
    max_total_authorities: int = 20,
    max_parallel_searches: int = 6,
    check_blocking: bool = True,
):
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

    if check_blocking and blocking_missing_facts(state):
        yield _pause_for_clarification(state)
        return

    state.research_status = ResearchStatus.IN_PROGRESS
    state._retrieval_traces = []

    def record_search(packet: object, question: ResearchQuestion, iteration: int, retained_ids: set[str], reused: bool) -> None:
        search = getattr(packet, "trace", None)
        if search is None:
            return
        candidates = [item.model_copy(update={"retained": item.authority_id in retained_ids}) for item in search.candidates]
        state._retrieval_traces.append(search.model_copy(update={"candidates": candidates, "question_id": question.id, "question": question.question, "issue_id": question.issue_id, "iteration": iteration, "reused": reused}))

    try:
        plan = await planner.plan(state)
    except ProviderException:
        # Planning is an LLM convenience; deterministic one-question-per-issue planning keeps
        # research running truthfully when the provider is unavailable.
        plan = deterministic_research_plan(state)
        state.research_warnings.append("Research questions were derived directly from the identified issues because the planning model was unavailable.")
    known_issue_ids = {issue.id for issue in state.legal_issues}
    for question in plan.questions:
        if question.issue_id not in known_issue_ids and state.legal_issues:
            match = next((issue for issue in state.legal_issues if question.issue_id and question.issue_id.lower() in (issue.category.lower(), issue.id.lower())), None)
            question.issue_id = match.id if match else question.issue_id
    plan.questions = plan.questions[:10]
    acknowledged = acknowledgment_issue_id(state)
    if acknowledged:
        # An extra search: what it finds does not count towards the limit on retained sources, so it
        # cannot take a place from another question. The analysis must still cite it to use it.
        plan.questions.insert(0, ResearchQuestion(
            id=_ACKNOWLEDGMENT_QUESTION, issue_id=acknowledged, question="What is the effect of a written acknowledgment of the debt on the limitation period?",
            purpose="The case records a written acknowledgment of a debt.", search_queries=[ACKNOWLEDGMENT_QUERY], authority_needs=[ResearchAuthorityNeed.STATUTE]))
    state.research_plan = plan
    issue_authority_ids: dict[str, list[str]] = {}
    precedent_texts: dict[str, tuple[str, str]] = {}

    for question in plan.questions:
        yield ResearchActivity("question", "Research question created", question.question, {"question_id": question.id, "issue_id": question.issue_id})

    cache: dict[str, LegalRetrievalPacket] = {}
    case_cache: dict[str, object] = {}
    authorities: dict[str, LegalRetrievalResult] = {}
    extra: set[str] = set()  # retained only by the added acknowledgment search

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

        # Questions without planner queries get theirs together, then every search this
        # iteration needs runs concurrently. The loop below reads the results from the caches
        # in its usual order, so events, traces and retained authorities are unchanged.
        needs_queries = [question for question in active_questions if not question.search_queries]
        if needs_queries:
            generated = await asyncio.gather(*(generate_search_queries(provider, question, max_queries_per_question) for question in needs_queries))
            for question, queries in zip(needs_queries, generated):
                question.search_queries = queries
        statute_texts: list[str] = []
        case_texts: list[str] = []
        budget = max_retrieval_calls - total_retrieval_calls
        for question in active_questions:
            for search_text in question.search_queries[:max_queries_per_question]:
                if ResearchAuthorityNeed.STATUTE in question.authority_needs and search_text not in cache and search_text not in statute_texts and budget > 0:
                    statute_texts.append(search_text)
                    budget -= 1
                if ResearchAuthorityNeed.CASE_LAW in question.authority_needs and search_text not in case_cache and search_text not in case_texts and budget > 0:
                    case_texts.append(search_text)
                    budget -= 1
        searches = semaphore_bound(max_parallel_searches)
        statute_packets, case_packets = await asyncio.gather(
            asyncio.gather(*(searches(retrieval_tool.search_legal_authorities(LegalSearchQuery(query_text=text, limit=max_authorities_per_question))) for text in statute_texts)),
            asyncio.gather(*(searches(retrieval_tool.search_case_law(CaseLawSearchQuery(query_text=text, limit=max_authorities_per_question, current_case_jurisdiction=state.jurisdiction))) for text in case_texts)),
        )
        fresh_statutes = dict(zip(statute_texts, statute_packets))
        fresh_cases = dict(zip(case_texts, case_packets))

        for question in active_questions:
            question.status = ResearchQuestionStatus("in_progress")
            question_states[question.id] = ResearchQuestionStatus.IN_PROGRESS

            question_retrieved_any = False
            for search_text in question.search_queries[:max_queries_per_question]:
                if total_retrieval_calls >= max_retrieval_calls:
                    break
                trace.searches.append(search_text)
                packet = None
                if ResearchAuthorityNeed.STATUTE in question.authority_needs:
                    yield ResearchActivity("search_started", "Searching legal corpus", search_text, {"question_id": question.id})
                    packet = cache.get(search_text)
                    reused = packet is not None
                    if packet is None:
                        packet = fresh_statutes.pop(search_text, None)
                        if packet is None:
                            packet = await retrieval_tool.search_legal_authorities(LegalSearchQuery(query_text=search_text, limit=max_authorities_per_question))
                        cache[search_text] = packet
                        total_retrieval_calls += 1
                    retained = retain(packet)
                    kept: set[str] = set()
                    for item in retained:
                        chunk_id = str(item.provenance["chunk_id"])
                        if question.id == _ACKNOWLEDGMENT_QUESTION:
                            if chunk_id not in authorities:
                                extra.add(chunk_id)
                        elif len(authorities) - len(extra) >= max_total_authorities:
                            break
                        else:
                            extra.discard(chunk_id)
                        authorities[item.provenance["chunk_id"]] = item
                        kept.add(str(item.provenance["chunk_id"]))
                        issue_authority_ids.setdefault(question.issue_id or "", []).append(str(item.provenance["chunk_id"]))
                        trace.retained_authority_ids.append(item.provenance["chunk_id"])
                        yield ResearchActivity("authority", "Authority retained", item.citation_label, {"question_id": question.id, "chunk_id": item.provenance["chunk_id"], "source_url": item.source_url})
                        question_retrieved_any = True
                    record_search(packet, question, iteration, kept, reused)
                    yield ResearchActivity("search_completed", "Legal search complete", f"Retained {len(retained)} authority item(s).", {"question_id": question.id, "results": len(packet.results)})

                if ResearchAuthorityNeed.CASE_LAW in question.authority_needs:
                    yield ResearchActivity("case_law_search_started", "Searching judicial interpretation", search_text, {"question_id": question.id})
                    case_packet = case_cache.get(search_text)
                    case_reused = case_packet is not None
                    if case_packet is None:
                        case_packet = fresh_cases.pop(search_text, None)
                        if case_packet is None:
                            case_packet = await retrieval_tool.search_case_law(CaseLawSearchQuery(query_text=search_text, limit=max_authorities_per_question, current_case_jurisdiction=state.jurisdiction))
                        case_cache[search_text] = case_packet
                        total_retrieval_calls += 1
                    retained_cases = case_packet.results[:max_authorities_per_question]
                    record_search(case_packet, question, iteration, {str(item.chunk_id) for item in retained_cases}, case_reused)
                    yield ResearchActivity("precedent_comparison_started", "Comparing relevant precedent", "Applying relevance, court level, jurisdiction, status, and provenance signals.", {"question_id": question.id})
                    for case_item in retained_cases:
                        authority_id = str(case_item.chunk_id)
                        precedent_texts[authority_id] = (case_item.citation_label, case_item.exact_text)
                        issue_authority_ids.setdefault(question.issue_id or "", []).append(authority_id)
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
                question.status = ResearchQuestionStatus("blocked_by_corpus")
                question_states[question.id] = ResearchQuestionStatus.BLOCKED_BY_CORPUS
                yield ResearchActivity("research_gap", "Research branch blocked by corpus coverage", f"Question {question.id} terminated: required corpus unavailable.", {
                    "question_id": question.id,
                    "status": "blocked_by_corpus",
                })
            elif any(g.gap_type == ResearchGapType.FACT_GAP for g in question_gap_list):
                question.status = ResearchQuestionStatus("blocked_by_fact")
                question_states[question.id] = ResearchQuestionStatus.BLOCKED_BY_FACT
                yield ResearchActivity("research_gap", "Research branch blocked by missing fact", f"Question {question.id} requires factual clarification.", {
                    "question_id": question.id,
                    "status": "blocked_by_fact",
                })
            elif question_retrieved_any and not any(g.gap_type in {ResearchGapType.SUPPORT_GAP, ResearchGapType.RETRIEVAL_GAP} for g in question_gap_list):
                question.status = ResearchQuestionStatus("sufficient")
                question_states[question.id] = ResearchQuestionStatus.SUFFICIENT
                yield ResearchActivity("question", "Research question complete", f"Question {question.id} has sufficient authority.", {
                    "question_id": question.id,
                    "status": "sufficient",
                })
            elif any(g.gap_type == ResearchGapType.SUPPORT_GAP for g in question_gap_list):
                question.status = ResearchQuestionStatus("partial")
                question_states[question.id] = ResearchQuestionStatus.PARTIAL
            else:
                question.status = ResearchQuestionStatus("exhausted")
                question_states[question.id] = ResearchQuestionStatus.EXHAUSTED

        case_law_authorities = [item for item in state.retrieved_authorities if item.source_type == "case_law"]
        state.retrieved_authorities = [
            LegalAuthority(id=chunk_id, title=item.citation_label, provenance=item.source_url, citation=item.citation_label, exact_text=item.exact_text)
            for chunk_id, item in authorities.items()
        ] + case_law_authorities
        state.research_gaps.extend(iteration_gaps)
        trace.gaps = [gap.id for gap in iteration_gaps]

        state.research_iterations.append(trace)
        # Determine next pending questions - only retryable ones
        pending = [
            q for q in plan.questions
            if question_states.get(q.id) in {ResearchQuestionStatus.IN_PROGRESS, ResearchQuestionStatus.PARTIAL}
            and any(
                g.gap_type in {ResearchGapType.RETRIEVAL_GAP, ResearchGapType.SUPPORT_GAP}
                for g in question_gaps.get(q.id, [])
            )
            and any(query not in cache for query in q.search_queries)
        ]
        if not pending:
            break

        if iteration == max_iterations and pending:
            state.research_warnings.append("Research iteration limit reached; unresolved gaps remain.")
            state.research_status = ResearchStatus.INCOMPLETE
            # Mark remaining pending as exhausted
            for q in pending:
                question_states[q.id] = ResearchQuestionStatus.EXHAUSTED

    yield ResearchActivity("analysis_started", "Evaluating legal requirements", "Analysing each issue against the authorities retrieved for it.", {})
    analyses = await analyst.analyse(state, authorities, all_gaps, authority_texts=precedent_texts, issue_authority_ids=issue_authority_ids)
    state.issue_analyses = analyses
    for analysis in analyses:
        yield ResearchActivity("issue_analysis", "Issue analysis completed", analysis.issue, {"issue_id": analysis.issue_id, "supports": len(analysis.authority_support)})

    yield ResearchActivity("sufficiency_started", "Checking research completeness", "Checking authority support, gaps, and corpus coverage.", {})
    try:
        sufficiency_result = await sufficiency.evaluate(state, authorities, all_gaps, analyses)
    except ProviderException:
        level = SufficiencyLevel.PARTIAL if analyses and authorities else SufficiencyLevel.INSUFFICIENT
        sufficiency_result = ResearchSufficiency(level=level, reasons=["Completeness was assessed deterministically because the evaluation model was unavailable."])
    if state.research_iterations:
        state.research_iterations[-1].sufficiency = sufficiency_result
    yield ResearchActivity("sufficiency", "Research completeness checked", "; ".join(sufficiency_result.reasons), {"level": sufficiency_result.level.value})
    if not analyses and state.legal_issues:
        state.research_status = ResearchStatus.INCOMPLETE
        state.research_warnings.append("No issue analysis could be completed.")
    elif sufficiency_result.level == SufficiencyLevel.SUFFICIENT:
        for q in plan.questions:
            if question_states.get(q.id) not in {ResearchQuestionStatus.BLOCKED_BY_CORPUS, ResearchQuestionStatus.BLOCKED_BY_FACT}:
                question_states[q.id] = ResearchQuestionStatus.SUFFICIENT
        state.research_status = ResearchStatus.COMPLETE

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


_INLINE_ID = re.compile(r"\[([0-9a-fA-F-]{8,}|[A-Za-z0-9_.:-]{3,})\]")
_INLINE_ID_SPAN = re.compile(r"\s*\[(?:[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,}|[0-9a-fA-F-]{8,})(?:\s*,\s*[0-9a-fA-F-]{8,})*\]")
_SECTION_REF = re.compile(r"\b(section|article)\s+(\d+[a-z]?)(\(\d+[a-z]?\))?", re.IGNORECASE)


def _act_key(citation: str) -> str:
    """'Consumer Protection Act, 2019, Section 39' -> 'consumer protection'."""
    name = citation.split(",")[0].lower()
    for suffix in (" act", " sanhita", " adhiniyam", " code"):
        if suffix in name:
            name = name.split(suffix)[0]
            break
    return name.replace("the ", "").strip()


def strip_inline_ids(text: str | None) -> str:
    """Internal ids are never shown to the user; cited sources appear as chips instead."""
    return _INLINE_ID_SPAN.sub("", text or "").replace(" .", ".").replace(" ,", ",").strip()


def _clean_points(items: list[str], limit: int = 5) -> list[str]:
    out: list[str] = []
    for item in items or []:
        text = strip_inline_ids(str(item)).lstrip("-•* ").strip()
        if text and text not in out:
            out.append(text[:400])
    return out[:limit]


def case_record(state: CaseState) -> str:
    """What the user wrote and uploaded, to check the answer against."""
    return f"{state.raw_intake}\n{CASE_DOCUMENTS.get()}"


def build_case_answer(raw: "CaseAnswerOutput | None", state: CaseState) -> "CaseAnswer | None":
    """Tidy the model's direct answer and keep only authority ids that research retained."""
    from app.domain.models import CaseAnswer

    if raw is None or not strip_inline_ids(raw.bottom_line):
        return None
    your_side, other_side = place_user_points(raw.your_side, raw.other_side, state)

    def attributed(text: str) -> str:
        return attribute_admissions(strip_inline_ids(text), case_record(state))

    known = {authority.id: authority for authority in state.retrieved_authorities}
    everything = " ".join([raw.bottom_line, raw.likely_classification, raw.core_problem, *raw.your_side, *raw.other_side, *raw.options])
    inline = [token for token in _INLINE_ID.findall(everything) if token in known]
    return CaseAnswer(
        bottom_line=attributed(raw.bottom_line)[:900],
        likely_classification=strip_inline_ids(raw.likely_classification)[:300],
        core_problem=attributed(raw.core_problem)[:600],
        outlook=attributed(raw.outlook)[:300],
        your_side=_clean_points([attributed(point) for point in your_side], 6),
        other_side=_clean_points([attributed(point) for point in other_side]),
        options=_clean_points(raw.options),
        turning_points=_clean_points(raw.turning_points, 4),
        authority_ids=resolve_cited_authorities(list(raw.authority_ids) + inline, everything, known),
    )


def answer_text(answer: "CaseAnswer") -> str:
    return "\n".join([answer.bottom_line, answer.likely_classification, answer.core_problem, answer.outlook, *answer.your_side, *answer.other_side, *answer.options, *answer.turning_points])


def resolve_cited_authorities(raw_ids: list[str], answer: str, known: dict[str, "LegalAuthority"]) -> list[str]:
    by_citation = {(a.citation or a.title or "").strip().lower(): key for key, a in known.items()}
    resolved: list[str] = []
    for raw in raw_ids or []:
        token = str(raw).strip().strip("[]").strip()
        key = token if token in known else by_citation.get(token.lower())
        if key and key not in resolved:
            resolved.append(key)
    if resolved:
        return resolved
    text = (answer or "").lower()
    mentioned = {(m.group(1).lower(), m.group(2).lower(), (m.group(3) or "").lower()) for m in _SECTION_REF.finditer(text)}
    mentioned_units = {(kind, number) for kind, number, _ in mentioned}
    for key, authority in known.items():
        citation = authority.citation or authority.title or ""
        if authority.source_type == "case_law":
            party = citation.split(" v")[0].split(" vs")[0].strip().lower()
            if len(party) > 4 and party in text:
                resolved.append(key)
            continue
        ref = _SECTION_REF.search(citation)
        act = _act_key(citation)
        if not (ref and act and act in text):
            continue
        unit = (ref.group(1).lower(), ref.group(2).lower())
        clause = (ref.group(3) or "").lower()
        if (clause and (*unit, clause) in mentioned) or (not clause and unit in mentioned_units):
            resolved.append(key)
    return resolved[:8]

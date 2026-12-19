from collections.abc import AsyncIterator
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.agent.graph import event, execute_analysis
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.research_nodes import LLMBasedFollowUpAnswerer
from app.agent.adversarial import AdversarialReasoningService
from app.domain.models import (
    CaseState,
    CaseStatus,
    ClarificationRecord,
    FactStatus,
    FollowUpExchange,
    LegalAuthority,
    MaterialFact,
)
from app.legal.retrieval import LegalSearchQuery
from app.providers.base import LLMProvider, LLMProviderError
from app.repositories.cases import CaseRepository
from app.schemas.events import AgentStreamEvent, StreamEventType
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler


class CaseNotFoundError(KeyError):
    pass


class ClarificationQuestionNotFoundError(KeyError):
    pass


class CaseNotReadyError(RuntimeError):
    pass


class CaseService:
    def __init__(self, repository: CaseRepository, provider: LLMProvider, retrieval_tool: RestrictedLegalRetrievalTool | None = None, adversarial_service: AdversarialReasoningService | None = None, reasoning_graph_builder: CaseReasoningGraphBuilder | None = None, graph_validator: CaseReasoningGraphValidator | None = None, fact_reconciler: DocumentFactReconciler | None = None):
        self.repository, self.provider, self.retrieval_tool, self.adversarial_service = repository, provider, retrieval_tool, adversarial_service
        self.reasoning_graph_builder, self.graph_validator, self.fact_reconciler = reasoning_graph_builder, graph_validator, fact_reconciler

    async def create(self, intake: str, jurisdiction: str | None = None) -> CaseState:
        case = CaseState(raw_intake=intake, jurisdiction=jurisdiction)
        return await self.repository.save(case)

    async def get(self, case_id: UUID) -> CaseState:
        case = await self.repository.get(case_id)
        if not case:
            raise CaseNotFoundError(str(case_id))
        return case

    async def answer_clarification(self, case_id: UUID, question_id: str, answer: str) -> CaseState:
        """Record a user clarification against its exact question and mark the case stale.

        The pipeline re-analyses from the case record; the answer is appended to the
        record as an explicit user-provided clarification so it is treated as a fact
        and the resolved question is not asked again.
        """
        state = await self.get(case_id)
        if state.status in {CaseStatus.DRAFT, CaseStatus.ANALYZING}:
            raise CaseNotReadyError("Run the initial analysis before answering clarification questions.")
        question = next((fact for fact in state.missing_facts if fact.id == question_id), None)
        if question is None:
            raise ClarificationQuestionNotFoundError(question_id)

        record = ClarificationRecord(id=f"clarification-{uuid4().hex[:8]}", question_id=question_id, question=question.question, answer=answer)
        state.clarifications.append(record)
        state.missing_facts = [fact for fact in state.missing_facts if fact.id != question_id]
        state.established_facts.append(
            MaterialFact(
                id=record.id,
                statement=f"User clarification — {question.question} Answer: {answer}",
                source_text=answer,
                status=FactStatus.ESTABLISHED,
            )
        )
        state.raw_intake = (
            f"{state.raw_intake}\n\nClarification provided by the user (source: user_clarification, "
            f"question: \"{question.question}\"): {answer}"
        )
        state.analysis_stale = True
        state.updated_at = datetime.now(timezone.utc)
        return await self.repository.save(state)

    async def answer_followup(self, case_id: UUID, text: str, intent: str, use_own_key: bool = True) -> CaseState:
        """Answer a bounded follow-up question through the same grounded primitives:
        retrieve from the restricted legal tool, synthesize with the provider,
        validate returned authority IDs, and store the exchange on the case."""
        state = await self.get(case_id)
        if state.status in {CaseStatus.DRAFT, CaseStatus.ANALYZING}:
            raise CaseNotReadyError("Run the initial analysis before asking follow-up questions.")

        fresh: list[LegalAuthority] = []
        warnings: list[str] = []
        if self.retrieval_tool is not None:
            packet = await self.retrieval_tool.search_legal_authorities(LegalSearchQuery(query_text=text, limit=3))
            for item in packet.results:
                authority_id = str(item.provenance.get("chunk_id", ""))
                if not authority_id:
                    continue
                fresh.append(LegalAuthority(id=authority_id, title=item.citation_label, citation=item.citation_label, provenance=item.source_url, exact_text=item.exact_text))
        else:
            warnings.append("Legal retrieval is unavailable; the answer relies only on the existing case record.")

        result = await LLMBasedFollowUpAnswerer(self.provider).answer(state, text, intent, fresh)

        known_ids = {item.id for item in state.retrieved_authorities}
        for authority in fresh:
            if authority.id not in known_ids:
                state.retrieved_authorities.append(authority)

        state.follow_ups.append(
            FollowUpExchange(id=f"followup-{uuid4().hex[:8]}", question=text, answer=result.answer, authority_ids=result.authority_ids, warnings=warnings)
        )
        
        if intent in ("add_fact", "correct_fact"):
            record_id = f"fact-{uuid4().hex[:8]}"
            prefix = "User Correction" if intent == "correct_fact" else "User Added Fact"
            state.established_facts.append(
                MaterialFact(
                    id=record_id,
                    statement=f"{prefix}: {text}",
                    source_text=text,
                    status=FactStatus.ESTABLISHED,
                )
            )
            state.raw_intake = f"{state.raw_intake}\n\n{prefix}: {text}"
            state.analysis_stale = True

        state.updated_at = datetime.now(timezone.utc)
        return await self.repository.save(state)

    async def analyze_stream(self, case_id: UUID) -> AsyncIterator[AgentStreamEvent]:
        case = await self.get(case_id)
        yield event(StreamEventType.CASE_CREATED, "case", "Case received", "The case workspace is ready for initial analysis.", case_id=str(case_id))
        try:
            async for stream_event in execute_analysis(case, self.provider, self.retrieval_tool, self.adversarial_service, self.reasoning_graph_builder, self.graph_validator, self.fact_reconciler):
                yield stream_event
            await self.repository.save(case)
        except LLMProviderError:
            case.status = CaseStatus.FAILED
            await self.repository.save(case)
            yield event(StreamEventType.ERROR, "provider", "Analysis unavailable", "The language-model provider could not complete this analysis. Please try again.")
        except Exception:
            case.status = CaseStatus.FAILED
            await self.repository.save(case)
            yield event(StreamEventType.ERROR, "system", "Analysis stopped", "The analysis could not complete. No legal conclusion was generated.")

    async def analyze(self, case_id: UUID) -> CaseState:
        async for _ in self.analyze_stream(case_id):
            pass
        return await self.get(case_id)

import json
import logging
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from uuid import UUID, uuid4
from typing import Optional

logger = logging.getLogger("app.services.cases_v2")

from app.agent.graph import event, execute_analysis
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.research_nodes import LLMBasedFollowUpAnswerer
from app.agent.adversarial import AdversarialReasoningService
from app.domain.models import CaseState, CaseStatus, ClarificationRecord, FactStatus, FollowUpExchange, MaterialFact
from app.domain.models_v2 import (
    CanonicalCase,
    Assertion,
    AssertionSource,
    AssertionLifecycle,
    ClarificationQuestion,
    ClarificationAnswer,
    ClarificationAnswerDisposition,
    ProvenanceRef
)
from app.domain.repositories_v2 import CanonicalCaseRepository, AnalysisRunMetadata
from app.providers.base import LLMProvider, LLMProviderError
from app.schemas.events import AgentStreamEvent, StreamEventType
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler
from app.services.cases import CaseNotFoundError, CaseNotReadyError, ClarificationQuestionNotFoundError


def _adapt_to_legacy_state(canonical_case: CanonicalCase, latest_run: Optional[AnalysisRunMetadata]) -> CaseState:
    intakes = []
    for a in canonical_case.assertions:
        if a.source == AssertionSource.USER:
            for p in a.provenance:
                if p.exact_text:
                    intakes.append(p.exact_text)
    
    raw_intake = "\n\n".join(intakes) or "No intake found."
    state = CaseState(case_id=canonical_case.id, raw_intake=raw_intake)

    if latest_run and latest_run.result_snapshot:
        derived = json.loads(latest_run.result_snapshot)
        for key, value in derived.items():
            if hasattr(state, key) and key not in ('case_id', 'raw_intake'):
                # We need to correctly deserialize pydantic models if they exist as dicts,
                # but since we serialize using model_dump_json(), we might need to parse.
                pass
                
        # More robust way: Use Pydantic's built-in parsing
        derived['case_id'] = str(canonical_case.id)
        derived['raw_intake'] = raw_intake
        state = CaseState.model_validate(derived)

    # Evaluate Status
    if latest_run:
        state.analysis_stale = latest_run.input_case_revision < canonical_case.revision
        if latest_run.status == "FAILED":
            state.status = CaseStatus.FAILED
        elif latest_run.status == "COMPLETED":
            state.status = CaseStatus.ANALYZED
        elif latest_run.status in ("RUNNING", "PENDING", "PLANNED"):
            state.status = CaseStatus.ANALYZING
        elif latest_run.status == "INTERRUPTED":
            state.status = CaseStatus.INTERRUPTED
        elif latest_run.status in ("DEGRADED", "PARTIAL"):
            state.status = CaseStatus.PARTIAL
        elif latest_run.status == "AWAITING_CLARIFICATION":
            state.status = CaseStatus.NEEDS_CLARIFICATION
    else:
        state.status = CaseStatus.DRAFT

    return state


class CaseApplicationService:
    def __init__(self, repository: CanonicalCaseRepository, provider: LLMProvider, retrieval_tool: RestrictedLegalRetrievalTool | None = None, adversarial_service: AdversarialReasoningService | None = None, reasoning_graph_builder: CaseReasoningGraphBuilder | None = None, graph_validator: CaseReasoningGraphValidator | None = None, fact_reconciler: DocumentFactReconciler | None = None):
        self.repository = repository
        self.provider = provider
        self.retrieval_tool = retrieval_tool
        self.adversarial_service = adversarial_service
        self.reasoning_graph_builder = reasoning_graph_builder
        self.graph_validator = graph_validator
        self.fact_reconciler = fact_reconciler

    async def create(self, intake: str, jurisdiction: str | None = None) -> CaseState:
        case = CanonicalCase(id=uuid4())
        assertion = Assertion(
            id=uuid4(),
            case_id=case.id,
            source=AssertionSource.USER,
            lifecycle=AssertionLifecycle.ACTIVE,
            provenance=[
                ProvenanceRef(source_id="user_input", source_type="user", exact_text=intake)
            ]
        )
        case.assertions.append(assertion)
        self.repository.create_case(case)
        return await self.get(case.id)

    async def get(self, case_id: UUID) -> CaseState:
        canonical_case = self.repository.get_case(case_id)
        if not canonical_case:
            raise CaseNotFoundError(str(case_id))
        latest_run = self.repository.get_latest_analysis_run(case_id)
        return _adapt_to_legacy_state(canonical_case, latest_run)

    async def analyze(self, case_id: UUID) -> CaseState:
        async for _ in self.analyze_stream(case_id):
            pass
        return await self.get(case_id)

    async def analyze_stream(self, case_id: UUID) -> AsyncIterator[AgentStreamEvent]:
        canonical_case = self.repository.get_case(case_id)
        if not canonical_case:
            raise CaseNotFoundError(str(case_id))

        latest_run = self.repository.get_latest_analysis_run(case_id)
        if latest_run and latest_run.status in ("PENDING", "RUNNING") and latest_run.input_case_revision == canonical_case.revision:
            # Already running, we should just return if possible, but for streams it's tricky. Let's just run it or error.
            pass

        run_id = uuid4()
        run = AnalysisRunMetadata(
            analysis_run_id=run_id,
            case_id=case_id,
            input_case_revision=canonical_case.revision,
            status="RUNNING"
        )
        self.repository.begin_analysis_run(run)

        legacy_state = await self.get(case_id)
        
        # Tag the routed provider so every model call record is stamped with the run id
        if hasattr(self.provider, "set_analysis_run_id"):
            self.provider.set_analysis_run_id(run_id)
        
        try:
            async for chunk in execute_analysis(
                legacy_state,
                self.provider,
                self.retrieval_tool,
                self.adversarial_service,
                self.reasoning_graph_builder,
                self.graph_validator,
                self.fact_reconciler
            ):
                yield chunk
            
            snapshot = legacy_state.model_dump_json(exclude={"case_id", "raw_intake"})
            self.repository.complete_analysis_run(run_id, "COMPLETED", snapshot)
            
            yield event(StreamEventType.ANALYSIS_COMPLETED, "Analysis", "Analysis completed", "The analysis has finished successfully.", state=await self.get(case_id))
        except Exception as e:
            self.repository.complete_analysis_run(run_id, "FAILED")
            error_type = type(e).__name__
            logger.error(f"[ANALYSIS_ERROR] case_id={case_id} run_id={run_id} error={e}", exc_info=True)
            safe_message = "An unexpected error occurred during analysis."
            
            # Since ProviderException might not be easily importable here without circular deps,
            # we check the class name or specific properties if it's a provider exception.
            if error_type == "ProviderException":
                failure_type = getattr(e, "failure_type", "UNKNOWN")
                if "TIMEOUT" in str(failure_type):
                    safe_message = "Research timed out while waiting for the inference provider."
                elif "RATE_LIMIT" in str(failure_type):
                    safe_message = "The research provider is currently rate limited."
                else:
                    safe_message = "The research provider is temporarily unavailable."
            elif error_type == "ReadError" or error_type == "ReadTimeout":
                 safe_message = "Research timed out while waiting for the inference provider."
                 
            yield event(StreamEventType.ERROR, "Analysis", "Research could not be completed", safe_message, state=await self.get(case_id))

    async def answer_clarification(self, case_id: UUID, question_id: str, answer: str) -> CaseState:
        canonical_case = self.repository.get_case(case_id)
        if not canonical_case:
            raise CaseNotFoundError(str(case_id))
        
        latest_run = self.repository.get_latest_analysis_run(case_id)
        if not latest_run or latest_run.status != "COMPLETED":
            raise CaseNotReadyError("Run the initial analysis before answering clarification questions.")
        
        # Handle UNKNOWN answers appropriately
        is_unknown = answer.strip().lower() in ["i don't know", "not sure", "unknown", "no idea"]
        
        if not is_unknown:
            assertion = Assertion(
                id=uuid4(),
                case_id=case_id,
                source=AssertionSource.USER,
                lifecycle=AssertionLifecycle.ACTIVE,
                provenance=[
                    ProvenanceRef(source_id=question_id, source_type="user_clarification", exact_text=f"Question: {question_id}\nAnswer: {answer}")
                ]
            )
            self.repository.append_assertion(case_id, assertion, canonical_case.revision)
        
        legacy_state = await self.get(case_id)
        
        # We need to replicate legacy derived behavior for clarification
        question = next((fact for fact in legacy_state.missing_facts if fact.id == question_id), None)
        if question is None:
            raise ClarificationQuestionNotFoundError(question_id)

        record = ClarificationRecord(id=f"clarification-{uuid4().hex[:8]}", question_id=question_id, question=question.question, answer=answer)
        legacy_state.clarifications.append(record)
        legacy_state.missing_facts = [fact for fact in legacy_state.missing_facts if fact.id != question_id]
        
        if not is_unknown:
            legacy_state.established_facts.append(
                MaterialFact(
                    id=record.id,
                    statement=f"User clarification — {question.question} Answer: {answer}",
                    source_text=answer,
                    status=FactStatus.ESTABLISHED,
                )
            )
        else:
            legacy_state.missing_facts.append(
                MaterialFact(
                    id=record.id,
                    statement=f"{question.question} (User answered: {answer})",
                    source_text=answer,
                    status=FactStatus.UNKNOWN,
                    question=question.question
                )
            )
        legacy_state.raw_intake = f"{legacy_state.raw_intake}\n\nClarification provided by the user (source: user_clarification, question: \"{question.question}\"): {answer}"
        legacy_state.analysis_stale = True
        
        snapshot = legacy_state.model_dump_json(exclude={"case_id", "raw_intake"})
        self.repository.complete_analysis_run(latest_run.analysis_run_id, "COMPLETED", snapshot)
        
        return await self.get(case_id)

    async def answer_followup(self, case_id: UUID, text: str, intent: str) -> CaseState:
        canonical_case = self.repository.get_case(case_id)
        if not canonical_case:
            raise CaseNotFoundError(str(case_id))

        latest_run = self.repository.get_latest_analysis_run(case_id)
        if not latest_run or latest_run.status != "COMPLETED":
            raise CaseNotReadyError("Run the initial analysis before asking follow-up questions.")

        legacy_state = await self.get(case_id)
        
        from app.legal.models import LegalAuthority
        from app.legal.retrieval import LegalSearchQuery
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

        result = await LLMBasedFollowUpAnswerer(self.provider).answer(legacy_state, text, intent, fresh)

        known_ids = {item.id for item in legacy_state.retrieved_authorities}
        for authority in fresh:
            if authority.id not in known_ids:
                legacy_state.retrieved_authorities.append(authority)

        legacy_state.follow_ups.append(
            FollowUpExchange(id=f"followup-{uuid4().hex[:8]}", question=text, answer=result.answer, authority_ids=result.authority_ids, warnings=warnings)
        )
        
        if intent in ("add_fact", "correct_fact"):
            # Mutate canonical case
            assertion = Assertion(
                id=uuid4(),
                case_id=case_id,
                source=AssertionSource.USER,
                lifecycle=AssertionLifecycle.ACTIVE,
                provenance=[
                    ProvenanceRef(source_id="followup", source_type="user", exact_text=f"Intent: {intent}\nText: {text}")
                ]
            )
            self.repository.append_assertion(case_id, assertion, canonical_case.revision)

            prefix = "User Correction" if intent == "correct_fact" else "User Added Fact"
            record_id = f"fact-{uuid4().hex[:8]}"
            legacy_state.established_facts.append(
                MaterialFact(
                    id=record_id,
                    statement=f"{prefix}: {text}",
                    source_text=text,
                    status=FactStatus.ESTABLISHED,
                )
            )
            legacy_state.raw_intake = f"{legacy_state.raw_intake}\n\n{prefix}: {text}"
            legacy_state.analysis_stale = True

        # Save snapshot
        snapshot = legacy_state.model_dump_json(exclude={"case_id", "raw_intake"})
        self.repository.complete_analysis_run(latest_run.analysis_run_id, "COMPLETED", snapshot)

        return await self.get(case_id)




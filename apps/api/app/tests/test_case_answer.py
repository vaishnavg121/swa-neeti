"""The direct answer shown first on a finished case."""
from __future__ import annotations

import pytest

from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.research_nodes import CaseAnswerOutput, build_case_answer
from app.domain.models import CaseState, LegalAuthority
from app.legal.embeddings import DeterministicEmbeddingProvider
from app.legal.evidence_repositories import InMemoryEvidenceRepository
from app.legal.reasoning_graph import CaseReasoningGraphBuilder, CaseReasoningGraphValidator, DocumentFactReconciler
from app.legal.repositories import InMemoryLegalCorpusRepository
from app.legal.retrieval import LegalRetrievalService
from app.providers.deterministic import DeterministicProvider
from app.repositories.cases import InMemoryCaseRepository
from app.services.cases import CaseService


def _service(provider=None) -> CaseService:
    legal = InMemoryLegalCorpusRepository()
    retrieval = RestrictedLegalRetrievalTool(LegalRetrievalService(legal, DeterministicEmbeddingProvider()))
    return CaseService(InMemoryCaseRepository(), provider or DeterministicProvider(), retrieval_tool=retrieval,
                       reasoning_graph_builder=CaseReasoningGraphBuilder(InMemoryEvidenceRepository(), legal),
                       graph_validator=CaseReasoningGraphValidator(), fact_reconciler=DocumentFactReconciler())


@pytest.mark.asyncio
async def test_finished_analysis_carries_a_direct_answer_with_retained_sources():
    service = _service()
    case = await service.create("I lent my friend Rs 2 lakh as a loan by bank transfer and he refuses to repay it.")
    _ = [item async for item in service.analyze_stream(case.case_id)]
    state = await service.get(case.case_id)
    answer = state.case_answer
    assert answer is not None and answer.bottom_line and answer.likely_classification
    assert answer.options and answer.your_side
    known = {authority.id for authority in state.retrieved_authorities}
    assert set(answer.authority_ids) <= known


def test_answer_drops_unknown_sources_and_inline_ids():
    authority = LegalAuthority(id="0b8f6a2e-1111-2222-3333-444455556666", title="Indian Contract Act, 1872, Section 73", provenance="corpus", citation="Indian Contract Act, 1872, Section 73")
    state = CaseState(raw_intake="I lent money.", retrieved_authorities=[authority])
    raw = CaseAnswerOutput(bottom_line="This is most likely a loan recovery claim [0b8f6a2e-1111-2222-3333-444455556666].", your_side=["- He agreed on WhatsApp.", "- He agreed on WhatsApp."],
                           authority_ids=[authority.id, "made-up-id"])
    answer = build_case_answer(raw, state)
    assert answer is not None
    assert "[" not in answer.bottom_line
    assert answer.your_side == ["He agreed on WhatsApp."]
    assert answer.authority_ids == [authority.id]
    assert build_case_answer(CaseAnswerOutput(bottom_line="  "), state) is None


@pytest.mark.asyncio
async def test_answer_citing_an_unretrieved_section_is_withheld():
    class Inventing(DeterministicProvider):
        def _answer(self, user_prompt):
            answer = super()._answer(user_prompt)
            answer.bottom_line = "This is plainly an offence under Section 999 of the Imaginary Act."
            return answer
    service = _service(Inventing())
    case = await service.create("I lent my friend Rs 2 lakh as a loan by bank transfer and he refuses to repay it.")
    _ = [item async for item in service.analyze_stream(case.case_id)]
    state = await service.get(case.case_id)
    assert state.case_answer is None
    assert any("direct answer" in warning for warning in state.research_warnings)


def test_synthesis_without_a_direct_answer_is_rejected_so_it_is_retried():
    import pytest
    from pydantic import ValidationError
    from app.agent.research_nodes import PreliminarySynthesisOutput

    with pytest.raises(ValidationError):
        PreliminarySynthesisOutput.model_validate({"summary": "Only a summary."})
    with pytest.raises(ValidationError):
        PreliminarySynthesisOutput.model_validate({"summary": "Only a summary.", "answer": {"bottom_line": " "}})
    assert list(PreliminarySynthesisOutput.model_json_schema()["properties"])[0] == "answer"


@pytest.mark.asyncio
async def test_the_answer_is_written_while_the_reasoning_map_is_built():
    order: list[str] = []

    class Recording(DeterministicProvider):
        async def structured(self, *, system_prompt, user_prompt, schema, **kwargs):
            if schema.__name__ == "PreliminarySynthesisOutput":
                order.append("synthesis")
            return await super().structured(system_prompt=system_prompt, user_prompt=user_prompt, schema=schema)

    service = _service(Recording())
    original = CaseReasoningGraphBuilder.build

    def build(self, *args, **kwargs):
        order.append("reasoning_map")
        return original(self, *args, **kwargs)

    CaseReasoningGraphBuilder.build = build
    try:
        case = await service.create("I lent my friend Rs 2 lakh as a loan by bank transfer and he refuses to repay it.")
        _ = [item async for item in service.analyze_stream(case.case_id)]
    finally:
        CaseReasoningGraphBuilder.build = original
    state = await service.get(case.case_id)
    assert order[:2] == ["synthesis", "reasoning_map"]
    assert state.case_answer is not None and state.preliminary_synthesis

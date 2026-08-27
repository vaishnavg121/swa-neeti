from collections.abc import AsyncIterator
from uuid import UUID

from app.agent.graph import event, execute_analysis
from app.agent.research import RestrictedLegalRetrievalTool
from app.agent.adversarial import AdversarialReasoningService
from app.domain.models import CaseState, CaseStatus
from app.providers.base import LLMProvider, LLMProviderError
from app.repositories.cases import CaseRepository
from app.schemas.events import AgentStreamEvent, StreamEventType


class CaseNotFoundError(KeyError):
    pass


class CaseService:
    def __init__(self, repository: CaseRepository, provider: LLMProvider, retrieval_tool: RestrictedLegalRetrievalTool | None = None, adversarial_service: AdversarialReasoningService | None = None):
        self.repository, self.provider, self.retrieval_tool, self.adversarial_service = repository, provider, retrieval_tool, adversarial_service

    async def create(self, intake: str, jurisdiction: str | None = None) -> CaseState:
        case = CaseState(raw_intake=intake, jurisdiction=jurisdiction)
        return await self.repository.save(case)

    async def get(self, case_id: UUID) -> CaseState:
        case = await self.repository.get(case_id)
        if not case:
            raise CaseNotFoundError(str(case_id))
        return case

    async def analyze_stream(self, case_id: UUID) -> AsyncIterator[AgentStreamEvent]:
        case = await self.get(case_id)
        yield event(StreamEventType.CASE_CREATED, "case", "Case received", "The case workspace is ready for initial analysis.", case_id=str(case_id))
        try:
            async for stream_event in execute_analysis(case, self.provider, self.retrieval_tool, self.adversarial_service):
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

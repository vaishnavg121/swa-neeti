from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.domain.models import CaseState
from app.legal.trace import RetrievalTrace


class CreateCaseRequest(BaseModel):
    intake: str = Field(min_length=20, max_length=20_000)
    jurisdiction: str | None = Field(default=None, max_length=200)

    @field_validator("intake")
    @classmethod
    def not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Case description cannot be empty.")
        return value.strip()


class ClarifyRequest(BaseModel):
    """A typed clarification answer bound to the exact question it resolves."""

    question_id: str = Field(min_length=1, max_length=200)
    answer: str = Field(min_length=1, max_length=2_000)

    @field_validator("answer")
    @classmethod
    def answer_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Clarification answer cannot be empty.")
        return value.strip()


from enum import Enum

class UserIntent(str, Enum):
    auto = "auto"
    clarification_answer = "clarification_answer"
    add_fact = "add_fact"
    correct_fact = "correct_fact"
    evidence_question = "evidence_question"
    statute_question = "statute_question"
    precedent_question = "precedent_question"
    case_assessment = "case_assessment"
    missing_information = "missing_information"
    hypothetical = "hypothetical"

class FollowUpRequest(BaseModel):
    """A bounded follow-up question or instruction inside an existing case workspace."""

    intent: UserIntent = Field(default=UserIntent.auto)
    text: str = Field(min_length=4, max_length=2_000)
    use_own_key: bool = Field(default=True, description="Use the person's own NVIDIA key if they saved one. False always uses the free model.")

    @field_validator("text")
    @classmethod
    def text_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Follow-up text cannot be empty.")
        return value.strip()


class ClarifyBatchRequest(BaseModel):
    answers: list[ClarifyRequest] = Field(min_length=1, max_length=20)

    @field_validator("answers")
    @classmethod
    def one_answer_per_question(cls, value: list[ClarifyRequest]) -> list[ClarifyRequest]:
        if len({item.question_id for item in value}) != len(value):
            raise ValueError("Each question can be answered once per submission.")
        return value


class UpdateCaseRequest(BaseModel):
    """Case library settings. Fields left out stay as they are."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    pinned: bool | None = None
    archived: bool | None = None

    @field_validator("title")
    @classmethod
    def tidy_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        tidy = " ".join(value.split())
        if not tidy:
            raise ValueError("The case name cannot be empty.")
        return tidy


class RetrievalRecordResponse(BaseModel):
    run_id: UUID | None
    input_revision: int | None
    recorded: bool
    searches: list[RetrievalTrace]


class AnalysisActivityResponse(BaseModel):
    run_id: UUID | None
    status: str | None
    events: list[dict[str, object]]


class CaseListItem(BaseModel):
    case_id: UUID
    title: str | None
    status: str
    pinned: bool
    archived: bool
    revision: int
    created_at: str
    updated_at: str | None
    summary: str | None
    run_status: str | None
    intake_snippet: str
    open_questions: int
    issue_count: int
    authority_count: int
    follow_up_count: int
    stale: bool


class CaseResponse(BaseModel):
    case: CaseState


class CaseCreatedResponse(BaseModel):
    case_id: UUID
    status: str


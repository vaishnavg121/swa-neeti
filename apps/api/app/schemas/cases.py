from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.domain.models import CaseState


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


class FollowUpRequest(BaseModel):
    """A bounded follow-up question inside an existing case workspace."""

    question: str = Field(min_length=4, max_length=2_000)

    @field_validator("question")
    @classmethod
    def question_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Follow-up question cannot be empty.")
        return value.strip()


class CaseResponse(BaseModel):
    case: CaseState


class CaseCreatedResponse(BaseModel):
    case_id: UUID
    status: str


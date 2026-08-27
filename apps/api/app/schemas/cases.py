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


class CaseResponse(BaseModel):
    case: CaseState


class CaseCreatedResponse(BaseModel):
    case_id: UUID
    status: str


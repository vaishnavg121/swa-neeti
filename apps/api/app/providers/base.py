from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMProviderError(RuntimeError):
    """A controlled provider failure safe to return as an API error."""


class LLMProvider(Protocol):
    async def structured(self, *, system_prompt: str, user_prompt: str, schema: type[T]) -> T: ...


from abc import ABC, abstractmethod
from typing import Dict, Any, Type, TypeVar
from pydantic import BaseModel
from .models import ModelProfile, ProviderResponse, FailureType

T = TypeVar('T', bound=BaseModel)

class ProviderException(Exception):
    def __init__(self, failure_type: FailureType, message: str, retry_after: float = 0, http_status: int | None = None):
        super().__init__(message)
        self.failure_type = failure_type
        self.retry_after = retry_after
        self.http_status = http_status

class ReasoningProvider(ABC):
    @abstractmethod
    async def generate_structured(self, 
                                  profile: ModelProfile, 
                                  prompt: str, 
                                  schema: Type[T]) -> ProviderResponse:
        pass

    @abstractmethod
    async def generate_text(self, 
                            profile: ModelProfile, 
                            prompt: str) -> ProviderResponse:
        pass
        
    @abstractmethod
    async def check_health(self, profile: ModelProfile) -> Dict[str, Any]:
        """
        Returns safe health metadata (e.g. credential_present=True).
        Never leaks keys.
        """
        pass

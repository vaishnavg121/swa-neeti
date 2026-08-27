import asyncio
import hashlib
import math
import re

import httpx

from app.core.config import Settings
from app.providers.base import LLMProviderError
from app.legal.models import EmbeddingSpace


class EmbeddingProvider:
    provider: str
    model: str
    profile_id: str
    dimension: int | None = None
    async def embed_texts(self, texts: list[str], input_type: str = "passage") -> list[list[float]]: raise NotImplementedError
    def space(self, dimension: int | None = None) -> EmbeddingSpace:
        resolved = dimension or self.dimension
        if not resolved: raise LLMProviderError("Embedding dimension has not been discovered.")
        return EmbeddingSpace(profile_id=self.profile_id, provider=self.provider, model=self.model, dimension=resolved)


class DeterministicEmbeddingProvider(EmbeddingProvider):
    model = "deterministic-hash-v1"
    provider = "deterministic"
    profile_id = "deterministic-v1"
    def __init__(self, dimension: int = 64): self.dimension = dimension
    async def embed_texts(self, texts: list[str], input_type: str = "passage") -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dimension
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                vector[int(hashlib.sha256(token.encode()).hexdigest(), 16) % self.dimension] += 1.0
            magnitude = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([value / magnitude for value in vector])
        return vectors


class NvidiaEmbeddingProvider(EmbeddingProvider):
    def __init__(self, settings: Settings):
        if not settings.nvidia_api_key: raise LLMProviderError("NVIDIA_API_KEY is not configured.")
        self.key, self.model, self.base_url = settings.nvidia_api_key, settings.nvidia_embed_model, settings.nvidia_base_url.rstrip("/")
        self.provider, self.profile_id, self.dimension = "nvidia", "nvidia-nemotron-3-embed-1b-v1", None
    async def embed_texts(self, texts: list[str], input_type: str = "passage") -> list[list[float]]:
        if not texts: return []
        if input_type not in {"passage", "query"}: raise ValueError("input_type must be 'passage' or 'query'.")
        last: Exception | None = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    response = await client.post(f"{self.base_url}/embeddings", headers={"Authorization": f"Bearer {self.key}"}, json={"model": self.model, "input": texts, "input_type": input_type, "encoding_format": "float", "truncate": "END"})
                response.raise_for_status(); vectors = [entry["embedding"] for entry in response.json()["data"]]
                if len(vectors) != len(texts) or len({len(vector) for vector in vectors}) != 1: raise LLMProviderError("Embedding response has inconsistent dimensions.")
                self.dimension = len(vectors[0])
                return vectors
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                last = exc
                if attempt == 0: await asyncio.sleep(0.3)
        raise LLMProviderError("The embedding provider returned an unusable response.") from last


def create_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.legal_embedding_profile == "nvidia":
        return NvidiaEmbeddingProvider(settings)
    if settings.legal_embedding_profile == "deterministic":
        return DeterministicEmbeddingProvider()
    raise LLMProviderError(f"Unknown legal embedding profile: {settings.legal_embedding_profile}")

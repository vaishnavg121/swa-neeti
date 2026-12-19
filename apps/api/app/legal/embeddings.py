import asyncio
import hashlib
import math
import re
from typing import Any, Optional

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


class RequestQueryEmbeddings(EmbeddingProvider):
    """Share query vectors across corpora within one case service's lifetime."""

    def __init__(self, upstream: EmbeddingProvider):
        self._upstream = upstream
        self._queries: dict[str, list[float]] = {}
        self.provider = upstream.provider
        self.model = upstream.model
        self.profile_id = upstream.profile_id

    @property
    def dimension(self) -> int | None:
        return self._upstream.dimension

    def space(self, dimension: int | None = None) -> EmbeddingSpace:
        return self._upstream.space(dimension)

    async def embed_texts(self, texts: list[str], input_type: str = "passage") -> list[list[float]]:
        if input_type != "query" or len(texts) != 1:
            return await self._upstream.embed_texts(texts, input_type)
        text = texts[0]
        cached = self._queries.get(text)
        if cached is not None:
            return [cached]
        vectors = await self._upstream.embed_texts(texts, input_type)
        if vectors and len(self._queries) < 64:
            self._queries[text] = vectors[0]
        return vectors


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


class BGEM3EmbeddingProvider(EmbeddingProvider):
    """Local BGE-M3 dense embedding provider for RTX 4060 / CPU."""
    model = "BAAI/bge-m3"
    revision = "5617a9f61b028005a4858fdac845db406aefb181"
    provider = "local"
    profile_id = "bge-m3-local-v1"
    _model: Optional[Any] = None
    _tokenizer: Optional[Any] = None
    _device: Optional[Any] = None

    def __init__(self, batch_size: int = 16, max_length: int = 8192, precision: str = "fp16"):
        self.batch_size = batch_size
        self.max_length = max_length
        self.precision = precision
        self.dimension = 1024
        self._config_version = "1"

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        import torch
        from transformers import AutoModel, AutoTokenizer
        if torch.cuda.is_available():
            self._device = torch.device("cuda")
            torch_dtype = torch.float16 if self.precision == "fp16" else torch.float32
        else:
            self._device = torch.device("cpu")
            torch_dtype = torch.float32
        self._tokenizer = AutoTokenizer.from_pretrained(self.model, revision=self.revision)
        self._model = AutoModel.from_pretrained(self.model, revision=self.revision, torch_dtype=torch_dtype).to(self._device)
        self._model.eval()

    async def embed_texts(self, texts: list[str], input_type: str = "passage") -> list[list[float]]:
        if not texts:
            return []
        if input_type not in {"passage", "query"}:
            raise ValueError("input_type must be 'passage' or 'query'.")

        # Model loading and inference are CPU/GPU bound; keep them off the event loop.
        import asyncio
        await asyncio.to_thread(self._ensure_loaded)
        all_vectors: list[list[float]] = []

        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            vectors = await self._embed_batch(batch)
            all_vectors.extend(vectors)

        return all_vectors

    async def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        import asyncio
        return await asyncio.to_thread(self._embed_batch_sync, texts)

    def _embed_batch_sync(self, texts: list[str]) -> list[list[float]]:
        import torch
        import torch.nn.functional as F

        inputs = self._tokenizer(texts, padding=True, truncation=True, return_tensors="pt", max_length=self.max_length)
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        try:
            with torch.inference_mode():
                outputs = self._model(**inputs)
                dense_vec = outputs.last_hidden_state[:, 0]
                dense_vec = F.normalize(dense_vec, p=2, dim=1)
                vectors = dense_vec.cpu().float().tolist()
        except torch.cuda.OutOfMemoryError as e:
            if len(texts) > 1:
                torch.cuda.empty_cache()
                half = len(texts) // 2
                return self._embed_batch_sync(texts[:half]) + self._embed_batch_sync(texts[half:])
            raise LLMProviderError(f"CUDA OOM during BGE-M3 embedding: {e}") from e

        if len(vectors) != len(texts) or len({len(v) for v in vectors}) != 1:
            raise LLMProviderError("BGE-M3 produced inconsistent embedding dimensions.")
        return vectors

    def space(self, dimension: int | None = None) -> EmbeddingSpace:
        resolved = dimension or self.dimension
        return EmbeddingSpace(
            profile_id=self.profile_id,
            provider=self.provider,
            model=self.model,
            dimension=resolved,
            configuration_version=self._config_version
        )


class CloudflareBGEM3EmbeddingProvider(EmbeddingProvider):
    """The same BGE-M3 model, hosted by Cloudflare, for servers too small to run it.

    It shares the local model's profile, so it searches the same stored vectors. Use it only
    after ``python -m app.legal.retrieval_check --embeddings cloudflare`` reports it compatible.
    """
    model = BGEM3EmbeddingProvider.model
    provider = "cloudflare"
    profile_id = BGEM3EmbeddingProvider.profile_id
    dimension = 1024
    BATCH = 32
    MAX_CHARACTERS = 24_000  # about the 8,192 tokens the local model reads

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        if not settings.cloudflare_account_id or not settings.cloudflare_api_token:
            raise LLMProviderError("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are not configured.")
        self._client = httpx.AsyncClient(base_url=cloudflare_base_url(settings), timeout=15, transport=transport,
                                         headers={"Authorization": f"Bearer {settings.cloudflare_api_token.get_secret_value()}"})

    async def embed_texts(self, texts: list[str], input_type: str = "passage") -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH):
            vectors += await self._embed([text[:self.MAX_CHARACTERS] for text in texts[start:start + self.BATCH]])
        return vectors

    async def _embed(self, batch: list[str]) -> list[list[float]]:
        for attempt in range(3):
            try:
                response = await self._client.post("embeddings", json={"model": "@cf/baai/bge-m3", "input": batch})
                response.raise_for_status()
                vectors = [item["embedding"] for item in sorted(response.json()["data"], key=lambda item: item["index"])]
                if len(vectors) != len(batch) or any(len(vector) != self.dimension for vector in vectors):
                    raise LLMProviderError("The embedding service returned vectors of an unexpected shape.")
                return [_normalised(vector) for vector in vectors]
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                refused = isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500 and exc.response.status_code != 429
                if attempt == 2 or refused:
                    raise LLMProviderError("The embedding service is not available.") from exc
                await asyncio.sleep(0.5 * 2 ** attempt)
            except (KeyError, TypeError, ValueError) as exc:
                raise LLMProviderError("The embedding service returned an unusable response.") from exc


def _normalised(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / length for value in vector]


def cloudflare_base_url(settings: Settings) -> str:
    return f"https://api.cloudflare.com/client/v4/accounts/{settings.cloudflare_account_id}/ai/v1/"


def local_bge_m3_available() -> bool:
    """True when the local BGE-M3 runtime (torch + transformers) is importable."""
    try:
        import importlib.util
        return importlib.util.find_spec("torch") is not None and importlib.util.find_spec("transformers") is not None
    except Exception:
        return False


def create_embedding_provider(settings: Settings) -> EmbeddingProvider | None:
    """Resolve the configured embedding profile.

    ``auto`` selects local BGE-M3 (the profile the shipped corpus is indexed with) when its
    runtime is installed, and otherwise returns ``None`` so retrieval runs lexical-only and
    reports that dense retrieval is unavailable instead of silently mixing vector spaces.
    """
    if settings.legal_embedding_profile == "auto":
        return BGEM3EmbeddingProvider() if local_bge_m3_available() else None
    if settings.legal_embedding_profile == "none":
        return None
    if settings.legal_embedding_profile == "nvidia":
        return NvidiaEmbeddingProvider(settings)
    if settings.legal_embedding_profile == "deterministic":
        return DeterministicEmbeddingProvider()
    if settings.legal_embedding_profile == "bge-m3":
        return BGEM3EmbeddingProvider()
    if settings.legal_embedding_profile == "cloudflare":
        return CloudflareBGEM3EmbeddingProvider(settings)
    raise LLMProviderError(f"Unknown legal embedding profile: {settings.legal_embedding_profile}")

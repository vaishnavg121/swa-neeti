import asyncio
import json

import httpx
from pydantic import BaseModel

from app.core.config import Settings
from app.providers.base import LLMProviderError, T


class NvidiaProvider:
    """NVIDIA's OpenAI-compatible chat endpoint, isolated from agent code."""

    def __init__(self, settings: Settings):
        if not settings.nvidia_api_key:
            raise LLMProviderError("NVIDIA_API_KEY is not configured.")
        self._key = settings.nvidia_api_key
        self._model = settings.nvidia_llm_model
        self._base_url = settings.nvidia_base_url.rstrip("/")
        self._timeout = settings.llm_timeout_seconds

    async def structured(self, *, system_prompt: str, user_prompt: str, schema: type[T]) -> T:
        schema_json = json.dumps(schema.model_json_schema())
        payload = {
            "model": self._model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": f"{user_prompt}\n\nReturn ONLY the JSON object with the actual values filled in (not the schema). Match this schema exactly:\n{schema_json}",
                },
            ],
            "response_format": {"type": "json_object"},
        }
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.post(
                        f"{self._base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {self._key}"},
                        json=payload,
                    )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                return schema.model_validate(json.loads(content))
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                last_error = exc
                if attempt == 0:
                    await asyncio.sleep(0.3)
        raise LLMProviderError("The NVIDIA model returned an unusable response.") from last_error

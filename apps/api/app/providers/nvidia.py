import asyncio
import json
import logging
import re
import time

import httpx
from pydantic import BaseModel

from app.core.config import Settings
from app.providers.base import LLMProviderError, T

logger = logging.getLogger(__name__)


def _extract_json(content: str) -> str:
    """Extract JSON from model response, handling markdown fences and schema echo."""
    # Strip markdown code fences
    content = content.strip()
    if content.startswith("```"):
        # Remove ```json or ``` and closing ```
        content = re.sub(r'^```[a-zA-Z]*\n', '', content)
        content = re.sub(r'\n```$', '', content)
        content = content.strip()
    
    # Check if the response is a JSON schema (has $defs or top-level properties without data)
    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            # If it has $defs, it's likely a schema echo
            if "$defs" in parsed:
                raise ValueError("Model returned JSON schema instead of data")
            # If it only has schema-like keys but no actual data fields, might be schema
            # Heuristic: if it has "properties" and "type": "object" but no actual data values
            if "properties" in parsed and "type" in parsed and parsed.get("type") == "object":
                # Check if any property has actual values (not just schema definitions)
                has_data = False
                for prop_name, prop_def in parsed.get("properties", {}).items():
                    if isinstance(prop_def, dict) and ("type" not in prop_def or prop_def.get("type") != "object"):
                        has_data = True
                        break
                if not has_data:
                    raise ValueError("Model returned JSON schema instead of data")
    except json.JSONDecodeError:
        pass  # Not valid JSON, will fail later
    except ValueError:
        raise  # Re-raise our schema detection
    
    return content


def _fix_enum_values(data: object) -> object:
    """Recursively fix enum values that are incorrectly formatted as {'enum': [value]}."""
    if isinstance(data, dict):
        # Check if this dict is an incorrectly formatted enum
        if "enum" in data and isinstance(data["enum"], list) and len(data["enum"]) == 1:
            # This looks like an enum value wrapped incorrectly
            return data["enum"][0]
        # Otherwise, recurse into all values
        return {k: _fix_enum_values(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [_fix_enum_values(item) for item in data]
    return data


class NvidiaProvider:
    """NVIDIA's OpenAI-compatible chat endpoint, isolated from agent code."""

    def __init__(self, settings: Settings):
        if not settings.nvidia_api_key:
            raise LLMProviderError("NVIDIA_API_KEY is not configured.")
        self._key = settings.nvidia_api_key
        self._model = settings.nvidia_llm_model
        self._base_url = settings.nvidia_base_url.rstrip("/")
        self._timeout = settings.llm_timeout_seconds
        # Use longer timeout for structured calls which can be slow
        self._structured_timeout = max(self._timeout, 60.0)

    async def structured(self, *, system_prompt: str, user_prompt: str, schema: type[T]) -> T:
        schema_json = json.dumps(schema.model_json_schema())
        payload = {
            "model": self._model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"{user_prompt}\n\n"
                        f"Output ONLY a single JSON object instance that conforms to the following schema. "
                        f"Do NOT output the schema itself. Do NOT include $defs. Do NOT include markdown code fences. "
                        f"Do NOT include any explanatory text.\n\n"
                        f"Schema:\n{schema_json}"
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
        }
        last_error: Exception | None = None
        for attempt in range(3):
            attempt_start = time.monotonic()
            try:
                async with httpx.AsyncClient(timeout=self._structured_timeout) as client:
                    response = await client.post(
                        f"{self._base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {self._key}"},
                        json=payload,
                    )
                http_status = response.status_code
                response.raise_for_status()
                response_json = response.json()
                content = response_json["choices"][0]["message"]["content"]
                elapsed_ms = int((time.monotonic() - attempt_start) * 1000)
                
                # Privacy-bounded diagnostics: metadata only — never log generated content,
                # case text, citations, prompts, or completions.
                logger.warning(
                    "NVIDIA structured response: attempt=%d model=%s http_status=%d elapsed_ms=%d content_len=%d",
                    attempt + 1, self._model, http_status, elapsed_ms, len(content)
                )
                
                # Extract JSON, handling markdown fences and schema echo
                json_content = _extract_json(content)
                parsed = json.loads(json_content)
                # Fix incorrectly formatted enum values
                parsed = _fix_enum_values(parsed)
                return schema.model_validate(parsed)
            except httpx.HTTPStatusError as exc:
                last_error = exc
                elapsed_ms = int((time.monotonic() - attempt_start) * 1000)
                logger.warning(
                    "NVIDIA HTTP error: attempt=%d model=%s http_status=%d elapsed_ms=%d error=%s",
                    attempt + 1, self._model, exc.response.status_code, elapsed_ms, type(exc).__name__
                )
            except httpx.TimeoutException as exc:
                last_error = exc
                elapsed_ms = int((time.monotonic() - attempt_start) * 1000)
                logger.warning(
                    "NVIDIA timeout: attempt=%d model=%s elapsed_ms=%d",
                    attempt + 1, self._model, elapsed_ms
                )
            except (httpx.RequestError, KeyError, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
                elapsed_ms = int((time.monotonic() - attempt_start) * 1000)
                logger.warning(
                    "NVIDIA request/parse error: attempt=%d model=%s elapsed_ms=%d error=%s: %s",
                    attempt + 1, self._model, elapsed_ms, type(exc).__name__, exc
                )
            if attempt < 2:
                await asyncio.sleep(1.5 * (attempt + 1))
        raise LLMProviderError(
            f"The NVIDIA model '{self._model}' returned an unusable response after 3 attempts."
        ) from last_error

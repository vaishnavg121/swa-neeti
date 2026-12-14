import asyncio
import json
import os
import re
from typing import Dict, Any, Type, TypeVar, Optional
from pydantic import BaseModel
from .models import ModelProfile, ProviderResponse, FailureType, StructuredOutputMode
from .provider import ReasoningProvider, ProviderException
import datetime

T = TypeVar('T', bound=BaseModel)

_CONTROL_CHARS_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
_FENCE_RE = re.compile(r'^```[a-zA-Z]*\n')
_CLOSE_FENCE_RE = re.compile(r'\n```$')
_TRAILING_COMMA_RE = re.compile(r',\s*([}\]])')


def _clean_json_content(content: Optional[str]) -> Optional[str]:
    """Best-effort sanitization of model-emitted JSON text.

    Strips markdown code fences, removes control characters, and drops trailing
    commas in arrays/objects (a common LLM error) that would make otherwise-valid
    JSON fail to parse. Never returns the raw text to logs.
    """
    if content is None:
        return None
    s = content.strip()
    if s.startswith("```"):
        s = _FENCE_RE.sub("", s)
        s = _CLOSE_FENCE_RE.sub("", s).strip()
    s = _CONTROL_CHARS_RE.sub(" ", s)
    s = _TRAILING_COMMA_RE.sub(r"\1", s)
    return s

class MockProvider(ReasoningProvider):
    def __init__(self, mock_responses: Dict[str, Any] = None):
        self.mock_responses = mock_responses or {}
        self.call_count = 0

    async def generate_structured(self, profile: ModelProfile, prompt: str, schema: Type[T]) -> ProviderResponse:
        self.call_count += 1
        
        # Simulate rate limit
        if "sim_rate_limit" in prompt:
            raise ProviderException(FailureType.RATE_LIMIT, "Mock rate limit", retry_after=1)
            
        # Simulate timeout
        if "sim_timeout" in prompt:
            raise ProviderException(FailureType.TIMEOUT, "Mock timeout")
            
        data = self.mock_responses.get(schema.__name__, {})
        return ProviderResponse(
            raw_content=json.dumps(data),
            structured_data=data,
            latency_ms=50,
            attempt_count=1,
            provider_id=profile.provider,
            model_id=profile.model_id
        )

    async def generate_text(self, profile: ModelProfile, prompt: str) -> ProviderResponse:
        self.call_count += 1
        return ProviderResponse(
            raw_content="Mock text response",
            latency_ms=25,
            attempt_count=1,
            provider_id=profile.provider,
            model_id=profile.model_id
        )

    async def check_health(self, profile: ModelProfile) -> Dict[str, Any]:
        return {
            "provider": profile.provider,
            "credential_present": True,
            "reachable": True,
            "latency_ms": 10
        }

class OpenRouterProvider(ReasoningProvider):
    """OpenRouter integration."""
    def __init__(self, api_key: str = "", base_url: str = "https://openrouter.ai/api/v1"):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.base_url = base_url.rstrip("/")

    async def generate_structured(self, profile, prompt, schema):
        if not self.api_key: raise ProviderException(FailureType.AUTHENTICATION, "No OpenRouter key")
        import httpx
        schema_json = json.dumps(schema.model_json_schema())
        payload = {
            "model": profile.model_id,
            "temperature": profile.temperature,
            "messages": [
                {"role": "user", "content": f"{prompt}\n\nOutput a JSON object exactly conforming to:\n{schema_json}"}
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": profile.max_output_tokens
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        
        start = datetime.datetime.now()
        timeout = httpx.Timeout(connect=profile.timeout_connect, read=profile.timeout_read, write=profile.timeout_write, pool=profile.timeout_pool)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
        except httpx.ReadTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Read timeout from provider")
        except httpx.ConnectTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Connect timeout from provider")
        except httpx.ConnectError:
            raise ProviderException(FailureType.UNAVAILABLE, "Connection error to provider")
        except httpx.TimeoutException:
            raise ProviderException(FailureType.TIMEOUT, "Timeout from provider")
        except httpx.RequestError as e:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Request error: {str(e)}")
        latency = int((datetime.datetime.now() - start).total_seconds() * 1000)
        
        if resp.status_code == 429:
            raise ProviderException(FailureType.RATE_LIMIT, "OpenRouter Rate Limit", retry_after=2)
        if resp.status_code != 200:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Status {resp.status_code}: {resp.text}")
            
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        
        try:
            structured = json.loads(content)
            return ProviderResponse(raw_content=content, structured_data=structured, latency_ms=latency, attempt_count=1, provider_id=profile.provider, model_id=profile.model_id)
        except Exception:
            raise ProviderException(FailureType.MALFORMED_OUTPUT, "Failed to parse JSON")
        
    async def generate_text(self, profile, prompt):
        if not self.api_key: raise ProviderException(FailureType.AUTHENTICATION, "No OpenRouter key")
        import httpx
        payload = {
            "model": profile.model_id,
            "temperature": profile.temperature,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": profile.max_output_tokens
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        
        start = datetime.datetime.now()
        timeout = httpx.Timeout(connect=profile.timeout_connect, read=profile.timeout_read, write=profile.timeout_write, pool=profile.timeout_pool)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
        except httpx.ReadTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Read timeout from provider")
        except httpx.ConnectTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Connect timeout from provider")
        except httpx.ConnectError:
            raise ProviderException(FailureType.UNAVAILABLE, "Connection error to provider")
        except httpx.TimeoutException:
            raise ProviderException(FailureType.TIMEOUT, "Timeout from provider")
        except httpx.RequestError as e:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Request error: {str(e)}")
        latency = int((datetime.datetime.now() - start).total_seconds() * 1000)
        
        if resp.status_code == 429:
            raise ProviderException(FailureType.RATE_LIMIT, "OpenRouter Rate Limit", retry_after=2)
        if resp.status_code != 200:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Status {resp.status_code}: {resp.text}")
            
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        
        return ProviderResponse(raw_content=content, latency_ms=latency, attempt_count=1, provider_id=profile.provider, model_id=profile.model_id)
        
    async def check_health(self, profile):
        return {"provider": "openrouter", "credential_present": bool(self.api_key), "reachable": True}

def compact_schema(schema: Type[BaseModel]) -> str:
    """Serialise a Pydantic JSON schema without decorative ``title`` keys.

    Titles carry no structural constraint but roughly double the prompt size of nested
    schemas, which slows free endpoints and eats into the context window.
    """
    def strip(node):
        if isinstance(node, dict):
            return {k: strip(v) for k, v in node.items() if not (k == "title" and isinstance(v, str))}
        if isinstance(node, list):
            return [strip(v) for v in node]
        return node
    return json.dumps(strip(schema.model_json_schema()), separators=(",", ":"))


def parse_json_object(content: Optional[str]) -> Optional[Dict[str, Any]]:
    """Parse a model's final answer into a JSON object, applying only meaning-preserving
    normalisation (fence/control-character/trailing-comma removal and isolating the
    outermost object). Returns ``None`` when no object can be recovered; it never fills in
    missing content."""
    cleaned = _clean_json_content(content)
    if not cleaned:
        return None
    candidates = [cleaned]
    first, last = cleaned.find("{"), cleaned.rfind("}")
    if first != -1 and last > first:
        candidates.append(cleaned[first:last + 1])
    for candidate in candidates:
        try:
            value = json.loads(candidate)
        except Exception:
            continue
        if isinstance(value, dict):
            # A model echoing the JSON schema back is not an answer.
            if "$defs" in value and "properties" in value and "type" in value:
                return None
            return value
    return None


def _retry_after_seconds(header: Optional[str], default: float = 2.0, cap: float = 20.0) -> float:
    try:
        return max(0.0, min(float(header), cap)) if header else default
    except (TypeError, ValueError):
        return default


_shared_clients: Dict[str, Any] = {}


def _client_for(profile: ModelProfile):
    """One pooled AsyncClient per timeout profile instead of a new TLS handshake per call."""
    import httpx
    key = f"{profile.timeout_connect}:{profile.timeout_read}:{profile.timeout_write}:{profile.timeout_pool}"
    client = _shared_clients.get(key)
    if client is None or client.is_closed:
        timeout = httpx.Timeout(connect=profile.timeout_connect, read=profile.timeout_read, write=profile.timeout_write, pool=profile.timeout_pool)
        client = httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_connections=20, max_keepalive_connections=10))
        _shared_clients[key] = client
    return client


class NvidiaProvider(ReasoningProvider):
    """OpenAI-compatible chat adapter for NVIDIA Build and, with its base URL, Cloudflare Workers AI.

    Separates transport failures, provider HTTP failures, truncation and JSON parsing so the
    router can retry only what is retryable. Never logs prompts, keys or response bodies.
    """
    def __init__(self, api_key: str, base_url: str = "https://integrate.api.nvidia.com/v1", transport=None):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._transport = transport  # test seam: an httpx transport instead of the network

    def _client(self, profile: ModelProfile):
        if self._transport is not None:
            import httpx
            return httpx.AsyncClient(transport=self._transport)
        return _client_for(profile)

    def _payload(self, profile: ModelProfile, messages: list, json_mode: bool) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": profile.model_id,
            "temperature": profile.temperature,
            "messages": messages,
            "max_tokens": profile.max_output_tokens,
        }
        if json_mode and profile.structured_output_mode in (StructuredOutputMode.JSON_OBJECT, StructuredOutputMode.STRICT_SCHEMA):
            payload["response_format"] = {"type": "json_object"}
        thinking = profile.metadata.get("thinking")
        if thinking is not None:
            # Nemotron reasoning models think by default; for structured extraction the
            # reasoning trace consumed the whole token budget (finish_reason=length) and
            # produced no final JSON. Thinking is set explicitly per profile.
            payload["chat_template_kwargs"] = {"enable_thinking": bool(thinking)}
        if profile.metadata.get("reasoning_effort"):
            payload["reasoning_effort"] = profile.metadata["reasoning_effort"]
        return payload

    async def _post(self, profile: ModelProfile, payload: Dict[str, Any]):
        import httpx
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        start = datetime.datetime.now()
        try:
            resp = await self._client(profile).post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
        except httpx.ReadTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Read timeout from provider")
        except httpx.ConnectTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Connect timeout from provider")
        except httpx.PoolTimeout:
            raise ProviderException(FailureType.TIMEOUT, "Connection pool timeout")
        except httpx.ConnectError:
            raise ProviderException(FailureType.UNAVAILABLE, "Connection error to provider")
        except httpx.TimeoutException:
            raise ProviderException(FailureType.TIMEOUT, "Timeout from provider")
        except httpx.RequestError as e:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Request error: {type(e).__name__}")
        latency = int((datetime.datetime.now() - start).total_seconds() * 1000)
        status = resp.status_code
        if status == 429:
            if "daily free allocation" in resp.text:  # Cloudflare: the free plan stops here, nothing is billed
                raise ProviderException(FailureType.QUOTA_EXHAUSTED, "Daily free allowance used (HTTP 429)", http_status=status)
            raise ProviderException(FailureType.RATE_LIMIT, "Provider rate limit (HTTP 429)", retry_after=_retry_after_seconds(resp.headers.get("retry-after")), http_status=status)
        if status in (401, 403):
            raise ProviderException(FailureType.AUTHENTICATION, f"Provider rejected credentials (HTTP {status})", http_status=status)
        if status in (404, 410):
            raise ProviderException(FailureType.MODEL_UNAVAILABLE, f"Model not available at provider (HTTP {status})", http_status=status)
        if status == 408:
            raise ProviderException(FailureType.TIMEOUT, "Provider timed out (HTTP 408)", http_status=status)
        if status in (400, 413, 422):
            failure = FailureType.CONTEXT_TOO_LARGE if status == 413 else FailureType.INVALID_REQUEST
            raise ProviderException(failure, f"Provider rejected request (HTTP {status})", http_status=status)
        if status >= 500:
            raise ProviderException(FailureType.UNAVAILABLE, f"Provider server error (HTTP {status})", http_status=status)
        if status != 200:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Unexpected provider status (HTTP {status})", http_status=status)
        try:
            data = resp.json()
        except Exception:
            raise ProviderException(FailureType.MALFORMED_OUTPUT, "Provider returned a non-JSON body", http_status=status)
        return data, latency, status

    async def generate_structured(self, profile, prompt, schema, system_prompt: Optional[str] = None):
        instruction = (
            "Respond with a single JSON object that conforms to this JSON Schema. "
            "Fill it with content derived only from the material above; never echo the schema itself.\n"
            f"{compact_schema(schema)}"
        )
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": f"{prompt}\n\n{instruction}"})
        data, latency, status = await self._post(profile, self._payload(profile, messages, json_mode=True))

        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        # Only the final answer is used. ``reasoning_content`` is the model's hidden
        # reasoning and must never be parsed as the structured result.
        content = message.get("content")
        finish_reason = choice.get("finish_reason")
        usage = data.get("usage") or {}
        truncated = finish_reason == "length"

        structured = parse_json_object(content) if content else None
        if structured is None and not truncated:
            if not content:
                raise ProviderException(FailureType.MALFORMED_OUTPUT, "Provider returned no final content", http_status=status)
            raise ProviderException(FailureType.MALFORMED_OUTPUT, "Final content is not a JSON object", http_status=status)

        return ProviderResponse(
            raw_content=content or "",
            structured_data=structured,
            latency_ms=latency,
            attempt_count=1,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            provider_id=profile.provider,
            model_id=profile.model_id,
            finish_reason=finish_reason,
            truncated=truncated,
            http_status=status,
        )

    async def generate_text(self, profile, prompt, system_prompt: Optional[str] = None):
        messages = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + [{"role": "user", "content": prompt}]
        data, latency, status = await self._post(profile, self._payload(profile, messages, json_mode=False))
        choice = (data.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content") or ""
        return ProviderResponse(raw_content=content, latency_ms=latency, attempt_count=1, provider_id=profile.provider, model_id=profile.model_id, finish_reason=choice.get("finish_reason"), truncated=choice.get("finish_reason") == "length", http_status=status)

    async def check_health(self, profile):
        payload = self._payload(profile, [{"role": "user", "content": "Reply with OK."}], json_mode=False)
        payload["max_tokens"] = 8
        try:
            _, latency, status = await self._post(profile, payload)
            return {"provider": "nvidia", "credential_present": bool(self.api_key), "reachable": True, "latency_ms": latency}
        except ProviderException as exc:
            return {"provider": "nvidia", "credential_present": bool(self.api_key), "reachable": False, "failure_type": exc.failure_type.value}

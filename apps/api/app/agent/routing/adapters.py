import asyncio
import json
import os
import re
from typing import Dict, Any, Type, TypeVar, Optional
from pydantic import BaseModel
from .models import ModelProfile, ProviderResponse, FailureType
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

class NvidiaProvider(ReasoningProvider):
    """Nvidia Provider integration."""
    def __init__(self, api_key: str, base_url: str = "https://integrate.api.nvidia.com/v1"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    async def generate_structured(self, profile, prompt, schema):
        import httpx
        schema_json = json.dumps(schema.model_json_schema())
        payload = {
            "model": profile.model_id,
            "temperature": profile.temperature,
            "messages": [
                {"role": "user", "content": f"{prompt}\n\nProvide a valid JSON object matching the schema below. Populate all required fields with concrete data based on the instructions above. Do not return the schema definition itself:\n{schema_json}"}
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": profile.max_output_tokens
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        
        start = datetime.datetime.now()
        timeout = httpx.Timeout(connect=profile.timeout_connect, read=profile.timeout_read, write=profile.timeout_write, pool=profile.timeout_pool)
        finish_reason: Optional[str] = None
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
            raise ProviderException(FailureType.RATE_LIMIT, "Nvidia Rate Limit", retry_after=2)
        if resp.status_code != 200:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Status {resp.status_code}: {resp.text}")
            
        data = resp.json()
        message = data["choices"][0]["message"] if data.get("choices") else {}
        content = message.get("content")
        if not content and message.get("reasoning_content"):
            content = message.get("reasoning_content")
        finish_reason = message.get("finish_reason") or finish_reason
        
        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        
        cleaned = _clean_json_content(content)
        truncated = bool(finish_reason == "length") or cleaned is None
        
        if cleaned is None:
            raise ProviderException(FailureType.MALFORMED_OUTPUT, "Provider returned no content")
        
        structured = None
        try:
            structured = json.loads(cleaned)
        except Exception:
            first = cleaned.find("{")
            last = cleaned.rfind("}")
            if first != -1 and last != -1 and last > first:
                try:
                    structured = json.loads(cleaned[first:last+1])
                except Exception:
                    pass
                    
        if structured is not None and isinstance(structured, dict):
            if "$defs" in structured and "properties" in structured and "type" in structured:
                structured = None

        if structured is None:
            raise ProviderException(FailureType.MALFORMED_OUTPUT, "Failed to parse JSON")
            
        return ProviderResponse(
            raw_content=content or "",
            structured_data=structured,
            latency_ms=latency,
            attempt_count=1,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            provider_id=profile.provider,
            model_id=profile.model_id,
            finish_reason=finish_reason,
            truncated=truncated,
        )
        
    async def generate_text(self, profile, prompt):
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
            raise ProviderException(FailureType.RATE_LIMIT, "Nvidia Rate Limit", retry_after=2)
        if resp.status_code != 200:
            raise ProviderException(FailureType.PROVIDER_ERROR, f"Status {resp.status_code}: {resp.text}")
            
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        
        return ProviderResponse(raw_content=content, latency_ms=latency, attempt_count=1, provider_id=profile.provider, model_id=profile.model_id)
        
    async def check_health(self, profile):
        import httpx
        payload = {"model": profile.model_id, "messages": [{"role": "user", "content": "Hi"}], "max_tokens": 5}
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            return {"provider": "nvidia", "credential_present": bool(self.api_key), "reachable": resp.status_code == 200}
        except Exception:
            return {"provider": "nvidia", "credential_present": bool(self.api_key), "reachable": False}

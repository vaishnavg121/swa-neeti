import asyncio
import collections
import contextvars
import datetime
import inspect
import logging
import time
from typing import Dict, Any, Type, TypeVar, Tuple, Optional, List
from uuid import UUID

from pydantic import BaseModel, ValidationError

from .models import ModelRole, ModelProfile, RoleModelPolicy, FailureType, ModelCallRecord, StructuredOutputRepairPolicy, PERMANENT_FAILURES
from .provider import ReasoningProvider, ProviderException
from .circuit_breaker import CircuitBreaker, CircuitState

logger = logging.getLogger("app.agent.routing")

T = TypeVar('T', bound=BaseModel)

# Per-task telemetry sink. A shared router serves many concurrent analyses, so the run id
# and the list receiving call records travel with the asyncio task, not the router.
_call_sink: contextvars.ContextVar[Optional[List[ModelCallRecord]]] = contextvars.ContextVar("model_call_sink", default=None)
_run_id: contextvars.ContextVar[Optional[UUID]] = contextvars.ContextVar("model_call_run_id", default=None)


def bind_call_sink(sink: Optional[List[ModelCallRecord]], run_id: Optional[UUID] = None) -> None:
    _call_sink.set(sink)
    _run_id.set(run_id)


def _accepts_system_prompt(fn) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "system_prompt" in params or any(p.kind == p.VAR_KEYWORD for p in params.values())


class ModelRouter:
    """Executes a role against its primary profile and bounded free fallbacks.

    Guarantees: bounded attempts per profile, a per-role wall-clock deadline, no retry of
    permanent failures (auth, removed model, rejected request), bounded Retry-After waits,
    and a ModelCallRecord describing every attempt without prompt or response content.
    """

    def __init__(self, providers: Dict[str, ReasoningProvider], profiles: Dict[str, ModelProfile], policies: Dict[ModelRole, RoleModelPolicy], role_deadline_seconds: Optional[float] = None, max_retry_after_seconds: float = 20.0):
        self.providers = providers
        self.profiles = profiles
        self.policies = policies
        self.role_deadline_seconds = role_deadline_seconds
        self.max_retry_after_seconds = max_retry_after_seconds
        self.call_records: collections.deque = collections.deque(maxlen=500)
        self.breakers: Dict[str, CircuitBreaker] = {pid: CircuitBreaker() for pid in profiles.keys()}

    def _finish(self, record: ModelCallRecord) -> None:
        self.call_records.append(record)
        sink = _call_sink.get()
        if sink is not None:
            sink.append(record)

    async def execute_structured(self, role: ModelRole, prompt: str, schema: Type[T],
                                 analysis_run_id: Optional[UUID] = None,
                                 system_prompt: Optional[str] = None,
                                 deadline_seconds: Optional[float] = None) -> Tuple[Optional[T], ModelCallRecord]:
        policy = self.policies.get(role)
        if not policy:
            raise ValueError(f"No policy configured for role {role.value}")

        budget = deadline_seconds if deadline_seconds is not None else self.role_deadline_seconds
        deadline = time.monotonic() + budget if budget else None
        profiles_to_try = [policy.primary_profile_id] + list(policy.fallback_profile_ids)

        record = ModelCallRecord(
            analysis_run_id=analysis_run_id or _run_id.get(),
            role=role, provider="", model="", started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            status="STARTED", validation_status="PENDING",
        )
        started = time.monotonic()
        total_attempts = 0
        last_failure: Optional[ProviderException] = None

        for idx, profile_id in enumerate(profiles_to_try):
            profile = self.profiles.get(profile_id)
            if not profile or not profile.enabled:
                continue
            breaker = self.breakers.setdefault(profile_id, CircuitBreaker())
            if not breaker.can_execute():
                record.attempt_log.append({"model": profile.model_id, "skipped": "circuit_open"})
                continue
            provider = self.providers.get(profile.provider)
            if not provider:
                continue

            record.provider = profile.provider
            record.model = profile.model_id
            attempts = 0
            while attempts < profile.max_attempts:
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 1:
                    last_failure = ProviderException(FailureType.DEADLINE_EXCEEDED, f"Role deadline of {budget:.0f}s exceeded")
                    break
                attempts += 1
                total_attempts += 1
                record.attempts = attempts
                attempt_started = time.monotonic()
                entry: Dict[str, Any] = {"model": profile.model_id, "attempt": attempts, "fallback": idx > 0}
                try:
                    logger.info(f"[MODEL_ATTEMPT] role={role.value} model={profile.model_id} attempt={attempts}/{profile.max_attempts} fallback={idx > 0}")
                    if system_prompt is not None and _accepts_system_prompt(provider.generate_structured):
                        call = provider.generate_structured(profile, prompt, schema, system_prompt=system_prompt)
                    else:
                        call = provider.generate_structured(profile, f"{system_prompt}\n\n{prompt}" if system_prompt else prompt, schema)
                    response = await (asyncio.wait_for(call, timeout=remaining) if remaining is not None else call)
                    record.latency_ms = response.latency_ms
                    record.input_tokens = response.input_tokens
                    record.output_tokens = response.output_tokens
                    record.finish_reason = response.finish_reason
                    record.truncated = bool(response.truncated)
                    record.http_status = getattr(response, "http_status", None)
                    entry.update(http_status=record.http_status, finish_reason=response.finish_reason, latency_ms=response.latency_ms, output_tokens=response.output_tokens)

                    if response.truncated:
                        record.validation_status = "TRUNCATED"
                        raise ProviderException(FailureType.TRUNCATED, "Model output truncated before completion")

                    try:
                        parsed = schema.model_validate(response.structured_data) if response.structured_data is not None else schema.model_validate_json(response.raw_content)
                    except ValidationError as ve:
                        record.validation_status = "SCHEMA_FAILURE"
                        record.repair_policy = StructuredOutputRepairPolicy(repair_attempted=False, repair_succeeded=False)
                        # Field paths and error kinds only: never the model's content.
                        where = "; ".join(f"{'.'.join(str(p) for p in err['loc'])}:{err['type']}" for err in ve.errors()[:4])
                        raise ProviderException(FailureType.SCHEMA_VALIDATION_FAILURE, f"{ve.error_count()} schema error(s) [{where}]")

                    record.status = "SUCCESS"
                    record.validation_status = "VALID"
                    record.fallback_used = idx > 0
                    record.failure_type = None
                    record.failure_reason = None
                    entry.update(result="SUCCESS")
                    record.attempt_log.append(entry)
                    record.latency_ms = int((time.monotonic() - started) * 1000)
                    breaker.record_success()
                    self._finish(record)
                    logger.info(f"[MODEL_SUCCESS] role={role.value} model={profile.model_id} total_ms={record.latency_ms} attempts={total_attempts} fallback={record.fallback_used} finish={record.finish_reason} out_tokens={record.output_tokens}")
                    return parsed, record
                except asyncio.TimeoutError:
                    last_failure = ProviderException(FailureType.DEADLINE_EXCEEDED, f"Role deadline of {budget:.0f}s exceeded")
                except ProviderException as pe:
                    last_failure = pe

                failure = last_failure.failure_type
                entry.update(result=failure.value, latency_ms=entry.get("latency_ms") or int((time.monotonic() - attempt_started) * 1000), http_status=entry.get("http_status") or getattr(last_failure, "http_status", None))
                if failure == FailureType.SCHEMA_VALIDATION_FAILURE:
                    entry["detail"] = str(last_failure)[:300]
                record.attempt_log.append(entry)
                breaker.record_failure()
                logger.warning(f"[MODEL_FAILURE] role={role.value} model={profile.model_id} attempt={attempts} failure_type={failure.value} http={entry.get('http_status')} ms={entry.get('latency_ms')} {entry.get('detail', '')}")

                if failure.value in PERMANENT_FAILURES or failure in (FailureType.TRUNCATED, FailureType.DEADLINE_EXCEEDED):
                    # Same request on the same model cannot succeed: go to the fallback.
                    if failure == FailureType.MODEL_UNAVAILABLE:
                        breaker.state = CircuitState.OPEN
                    break
                if failure == FailureType.RATE_LIMIT and last_failure.retry_after:
                    wait = min(float(last_failure.retry_after), self.max_retry_after_seconds)
                    if deadline is not None:
                        wait = min(wait, max(0.0, deadline - time.monotonic() - 1))
                    await asyncio.sleep(wait)
                else:
                    await asyncio.sleep(0.01)

            if last_failure is not None and last_failure.failure_type in (FailureType.AUTHENTICATION, FailureType.QUOTA_EXHAUSTED):
                # Credentials and daily allowances are shared by every model of a provider; trying more is futile.
                break
            if last_failure is not None and last_failure.failure_type == FailureType.DEADLINE_EXCEEDED:
                break
            record.fallback_used = True

        record.status = "EXHAUSTED"
        record.failure_type = last_failure.failure_type.value if last_failure else "NO_ELIGIBLE_PROFILE"
        record.failure_reason = str(last_failure) if last_failure else "No enabled model profile could be attempted."
        record.latency_ms = int((time.monotonic() - started) * 1000)
        if last_failure is not None and last_failure.failure_type == FailureType.AUTHENTICATION:
            record.status = "FAILED_AUTHENTICATION"
        self._finish(record)
        logger.error(f"[MODEL_EXHAUSTED] role={role.value} attempts={total_attempts} failure_type={record.failure_type} total_ms={record.latency_ms}")
        return None, record

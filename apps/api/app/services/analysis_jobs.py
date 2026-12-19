"""Background analysis runs, decoupled from HTTP connections.

Before this module the analysis executed inside the SSE response generator: closing the
browser tab, refreshing, or a dropped connection cancelled the pipeline mid-way and left the
AnalysisRun stuck in RUNNING forever, while a second tab started a duplicate run.

Now a run is an asyncio task owned by the process. SSE clients subscribe to it: they receive
the events emitted so far (replay) and then live events, and can disconnect and reconnect at
any time. At most one run per case is active; a second start request attaches to it.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Awaitable, Callable
from uuid import UUID

from app.schemas.events import AgentStreamEvent

if TYPE_CHECKING:
    from app.domain.models_v2 import CanonicalCase
    from app.domain.repositories_v2 import AnalysisRunMetadata

logger = logging.getLogger("app.services.analysis_jobs")

TERMINAL_EVENT_TYPES = {"analysis_completed", "analysis_failed", "error"}


@dataclass
class AnalysisJob:
    case_id: UUID
    run_id: UUID
    input_revision: int
    events: list[dict] = field(default_factory=list)
    subscribers: list[asyncio.Queue] = field(default_factory=list)
    task: asyncio.Task | None = None
    done: bool = False
    owner_id: str = "local"
    queue_ms: int = 0
    input_case: CanonicalCase | None = None
    previous_run: AnalysisRunMetadata | None = None
    use_own_key: bool = True
    # Read-only conversation that happened while this run was working; merged into its results.
    side_exchanges: list = field(default_factory=list)
    side_authorities: list = field(default_factory=list)

    def payload(self, item: AgentStreamEvent | dict) -> dict:
        payload = item.model_dump(mode="json") if isinstance(item, AgentStreamEvent) else item
        payload.setdefault("metadata", {})
        payload["metadata"]["run_id"] = str(self.run_id)
        payload["sequence"] = len(self.events)
        return payload

    def publish(self, item: AgentStreamEvent | dict) -> None:
        payload = self.payload(item)
        self.events.append(payload)
        for queue in list(self.subscribers):
            queue.put_nowait(payload)

    def events_json(self, terminal: AgentStreamEvent | None = None, limit: int = 400) -> str:
        events = self.events if terminal is None else [*self.events, self.payload(terminal)]
        return json.dumps(events[-limit:], default=str)


RunCallable = Callable[[AnalysisJob], Awaitable[None]]
ReserveCallable = Callable[[bool], Awaitable[tuple[AnalysisJob, bool]]]


class AnalysisJobManager:
    def __init__(self) -> None:
        self._jobs: dict[UUID, AnalysisJob] = {}
        self._starting: dict[tuple[str, UUID], asyncio.Task] = {}

    def active(self, case_id: UUID) -> AnalysisJob | None:
        job = self._jobs.get(case_id)
        return job if job and not job.done else None

    def running(self) -> int:
        return sum(not job.done for job in self._jobs.values())

    def get(self, case_id: UUID) -> AnalysisJob | None:
        return self._jobs.get(case_id)

    async def start(self, case_id: UUID, owner_id: str, reserve: ReserveCallable, runner: RunCallable, limit: int) -> tuple[AnalysisJob, bool]:
        """Share in-flight registration for the same case and detach it from HTTP cancellation."""
        existing = self.active(case_id)
        if existing and existing.owner_id == owner_id:
            return existing, False
        key = (owner_id, case_id)
        pending = self._starting.get(key)
        if pending is not None:
            job, _ = await asyncio.shield(pending)
            return job, False

        at_capacity = bool(limit and self.running() + len(self._starting) >= limit)
        submitted_at = time.monotonic()

        async def register() -> tuple[AnalysisJob, bool]:
            job, created = await reserve(at_capacity)
            if created:
                job.queue_ms = int((time.monotonic() - submitted_at) * 1000)
                self._jobs[case_id] = job
                job.task = asyncio.create_task(self._execute(job, runner), name=f"analysis-{case_id}")
            return job, created

        def registered(task: asyncio.Task) -> None:
            self._starting.pop(key, None)
            if not task.cancelled():
                task.exception()  # The requesting client may already have disconnected.

        task = asyncio.create_task(register())
        self._starting[key] = task
        task.add_done_callback(registered)
        return await asyncio.shield(task)

    async def _execute(self, job: AnalysisJob, runner: RunCallable) -> None:
        try:
            await runner(job)
        except asyncio.CancelledError:
            logger.warning("[ANALYSIS_CANCELLED] run_id=%s", job.run_id)
            raise
        except Exception as exc:  # Failure details can contain private provider or SQL data.
            logger.error("[ANALYSIS_JOB_CRASH] run_id=%s error=%s", job.run_id, type(exc).__name__)
        finally:
            job.done = True
            if self._jobs.get(job.case_id) is job:
                self._jobs.pop(job.case_id)
            for queue in list(job.subscribers):
                queue.put_nowait(None)

    async def subscribe(self, job: AnalysisJob, after: int = -1):
        """Yield events with sequence > ``after``, then live events until the run ends."""
        queue: asyncio.Queue = asyncio.Queue()
        done_before_subscribe = job.done
        job.subscribers.append(queue)
        try:
            for payload in list(job.events):
                if payload["sequence"] > after:
                    yield payload
                    after = payload["sequence"]
            if done_before_subscribe:
                return
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield {"type": "heartbeat"}
                    continue
                if payload is None:
                    return
                if payload["sequence"] > after:
                    after = payload["sequence"]
                    yield payload
        finally:
            if queue in job.subscribers:
                job.subscribers.remove(queue)

    async def cancel(self, case_id: UUID) -> None:
        """Stop a case's run and wait for it to settle (used before the case is deleted)."""
        job = self._jobs.pop(case_id, None)
        if job and job.task and not job.task.done():
            job.task.cancel()
            await asyncio.gather(job.task, return_exceptions=True)

    async def shutdown(self, grace_seconds: float = 0, settle_seconds: float = 8) -> None:
        """Let running analyses finish, then stop the rest so each records that it was interrupted."""
        deadline = time.monotonic() + grace_seconds
        if self._starting:
            _, unfinished = await asyncio.wait(list(self._starting.values()), timeout=grace_seconds)
            for task in unfinished:
                task.cancel()
        tasks = [job.task for job in self._jobs.values() if job.task and not job.task.done()]
        if tasks and (left := deadline - time.monotonic()) > 0:
            _, waiting = await asyncio.wait(tasks, timeout=left)
            tasks = list(waiting)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait(tasks, timeout=settle_seconds)


_manager: AnalysisJobManager | None = None


def get_job_manager() -> AnalysisJobManager:
    global _manager
    if _manager is None:
        _manager = AnalysisJobManager()
    return _manager


def reset_job_manager() -> None:
    global _manager
    _manager = None

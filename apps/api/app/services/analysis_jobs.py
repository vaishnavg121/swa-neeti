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
from dataclasses import dataclass, field
from typing import Awaitable, Callable
from uuid import UUID

from app.schemas.events import AgentStreamEvent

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
    receipt: str | None = None  # usage count to give back if the run produces nothing
    # Read-only conversation that happened while this run was working; merged into its results.
    side_exchanges: list = field(default_factory=list)
    side_authorities: list = field(default_factory=list)

    def publish(self, item: AgentStreamEvent | dict) -> None:
        payload = item.model_dump(mode="json") if isinstance(item, AgentStreamEvent) else item
        payload.setdefault("metadata", {})
        payload["metadata"]["run_id"] = str(self.run_id)
        payload["sequence"] = len(self.events)
        self.events.append(payload)
        for queue in list(self.subscribers):
            queue.put_nowait(payload)

    def events_json(self, limit: int = 400) -> str:
        return json.dumps(self.events[-limit:], default=str)


RunCallable = Callable[[AnalysisJob], Awaitable[None]]


class AnalysisJobManager:
    def __init__(self) -> None:
        self._jobs: dict[UUID, AnalysisJob] = {}

    def active(self, case_id: UUID) -> AnalysisJob | None:
        job = self._jobs.get(case_id)
        return job if job and not job.done else None

    def running(self) -> int:
        return sum(not job.done for job in self._jobs.values())

    def get(self, case_id: UUID) -> AnalysisJob | None:
        return self._jobs.get(case_id)

    async def start(self, case_id: UUID, run_id: UUID, input_revision: int, runner: RunCallable) -> tuple[AnalysisJob, bool]:
        """Start a run unless one is already active for the case. Returns (job, created).

        There is no await between the check and the registration, so this is atomic on the
        event loop without a lock."""
        if True:
            existing = self.active(case_id)
            if existing:
                return existing, False
            job = AnalysisJob(case_id=case_id, run_id=run_id, input_revision=input_revision)
            self._jobs[case_id] = job

            async def wrapper() -> None:
                try:
                    await runner(job)
                except asyncio.CancelledError:
                    logger.warning("[ANALYSIS_CANCELLED] run_id=%s", run_id)
                    raise
                except Exception:  # runner records its own failures; this is a last resort
                    logger.exception("[ANALYSIS_JOB_CRASH] run_id=%s", run_id)
                finally:
                    job.done = True
                    for queue in list(job.subscribers):
                        queue.put_nowait(None)

            job.task = asyncio.create_task(wrapper(), name=f"analysis-{case_id}")
            return job, True

    async def subscribe(self, job: AnalysisJob, after: int = -1):
        """Yield events with sequence > ``after``, then live events until the run ends."""
        queue: asyncio.Queue = asyncio.Queue()
        job.subscribers.append(queue)
        try:
            for payload in list(job.events):
                if payload["sequence"] > after:
                    yield payload
                    after = payload["sequence"]
            if job.done:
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

    async def shutdown(self, grace_seconds: float = 0) -> None:
        """Let running analyses finish, then stop the rest so each records that it was interrupted."""
        tasks = [job.task for job in self._jobs.values() if job.task and not job.task.done()]
        if tasks and grace_seconds:
            _, waiting = await asyncio.wait(tasks, timeout=grace_seconds)
            tasks = list(waiting)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait(tasks, timeout=10)


_manager: AnalysisJobManager | None = None


def get_job_manager() -> AnalysisJobManager:
    global _manager
    if _manager is None:
        _manager = AnalysisJobManager()
    return _manager


def reset_job_manager() -> None:
    global _manager
    _manager = None

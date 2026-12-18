"""Run synchronous repository units without blocking asynchronous request handlers."""
from __future__ import annotations

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Callable, TypeVar
from weakref import ReferenceType, WeakKeyDictionary, ref

T = TypeVar("T")
POSTGRES_POOL_SIZE = 5
# Leave one connection for operations needing a separate maintenance checkout.
_workers = ThreadPoolExecutor(max_workers=POSTGRES_POOL_SIZE - 1, thread_name_prefix="swaneeti-db")
_slots: WeakKeyDictionary[asyncio.AbstractEventLoop, ReferenceType[asyncio.Semaphore]] = WeakKeyDictionary()
logger = logging.getLogger("app.domain.execution")


async def run_in_database_worker(fn: Callable[..., T], *args, **kwargs) -> T:
    loop = asyncio.get_running_loop()
    reference = _slots.get(loop)
    slots = reference() if reference is not None else None
    if slots is None:
        slots = asyncio.Semaphore(POSTGRES_POOL_SIZE - 1)
        _slots[loop] = ref(slots)
    waiting = time.monotonic()
    async with slots:
        wait = time.monotonic() - waiting
        if wait >= 0.25:
            logger.info("[DB_WORKER_WAIT] elapsed_ms=%.0f", wait * 1000)
        work = loop.run_in_executor(_workers, partial(fn, *args, **kwargs))
        try:
            return await asyncio.shield(work)
        except asyncio.CancelledError:
            # A running transaction cannot be cancelled by Python. Let it settle before
            # the caller runs any compensating writes or releases its idempotency key.
            try:
                await asyncio.shield(work)
            except Exception:
                pass
            raise


async def run_database(database, fn: Callable[..., T], *args, **kwargs) -> T:
    """Execute an entire sync operation on the backend's supported execution path."""
    run = getattr(database, "run", None)
    if run is not None:
        return await run(fn, *args, **kwargs)
    return fn(*args, **kwargs)

"""Database work over the network must not run on the event loop.

A frozen loop cannot answer the host's health check; Render then restarts the server and
every running analysis is lost (seen live on 2026-12-18)."""
import asyncio
import threading

import pytest

from app.domain.db_v2 import apply_migrations, get_v2_connection
from app.domain.execution import run_in_database_worker
from app.domain.repositories_v2 import SqliteCanonicalCaseRepository
from app.providers.deterministic import DeterministicProvider
from app.services.cases_v2 import CaseApplicationService


class WorkerDatabase:
    """Exercises the off-loop capability using a lightweight SQLite test connection."""

    def __init__(self, conn):
        self._conn = conn

    def __getattr__(self, name):
        return getattr(self._conn, name)

    async def run(self, fn, *args, **kwargs):
        return await run_in_database_worker(fn, *args, **kwargs)

    def __enter__(self):
        return self._conn.__enter__()

    def __exit__(self, *exc):
        return self._conn.__exit__(*exc)


class RecordingRepository(SqliteCanonicalCaseRepository):
    def __init__(self, conn):
        super().__init__(conn)
        self.threads: set[int] = set()

    def get_case(self, case_id):
        self.threads.add(threading.get_ident())
        return super().get_case(case_id)


@pytest.fixture
def connection(tmp_path, monkeypatch):
    monkeypatch.setenv("SWANEETI_V2_DB_PATH", str(tmp_path / "cases.sqlite3"))
    conn = get_v2_connection(tmp_path / "cases.sqlite3")
    apply_migrations(conn)
    return conn


def _service(repository):
    return CaseApplicationService(repository, DeterministicProvider())


def test_remote_database_reads_run_in_a_worker_thread(connection):
    repository = RecordingRepository(WorkerDatabase(connection))
    service = _service(repository)

    async def scenario():
        created = await service.create("My landlord kept my deposit of 50,000 rupees.")
        repository.threads.clear()
        await service.get(created.case_id)
        return threading.get_ident()

    loop_thread = asyncio.run(scenario())
    assert repository.threads and loop_thread not in repository.threads


def test_local_sqlite_reads_stay_on_the_event_loop(connection):
    repository = RecordingRepository(connection)
    service = _service(repository)

    async def scenario():
        created = await service.create("My landlord kept my deposit of 50,000 rupees.")
        repository.threads.clear()
        await service.get(created.case_id)
        return threading.get_ident()

    loop_thread = asyncio.run(scenario())
    assert repository.threads == {loop_thread}

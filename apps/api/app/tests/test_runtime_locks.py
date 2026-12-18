"""Loading the legal corpus after a restart must not hold up requests that need only the database."""
import threading
import time

from app.core.config import get_settings
from app.runtime import Runtime


def test_database_does_not_wait_for_the_corpus():
    runtime = Runtime(get_settings())
    loading = threading.Event()
    release = threading.Event()

    def slow_corpus_load():
        with runtime._corpus_lock:  # what legal_repository() holds while it reads the corpus
            loading.set()
            release.wait(5)

    worker = threading.Thread(target=slow_corpus_load)
    worker.start()
    try:
        assert loading.wait(5)
        started = time.monotonic()
        runtime.database()
        assert time.monotonic() - started < 1
    finally:
        release.set()
        worker.join()

"""MiniHuey singleton."""

import asyncio
import threading
import atexit
from os import environ
from typing import Optional
from huey import RedisHuey
from huey.signals import SIGNAL_ERROR

from selfprivacy_api.utils.otel import OTEL_ENABLED
from selfprivacy_api.utils.redis_pool import RedisPool

HUEY_DATABASE_NUMBER = 10


def immediate() -> bool:
    if environ.get("HUEY_QUEUES_FOR_TESTS"):
        return False
    if environ.get("TEST_MODE"):
        return True
    return False


class HueyAsyncHelper:
    def __init__(self):
        self.loop = None
        self.thread = None
        atexit.register(self._stop_loop)

    def _start_loop(self):
        def run_loop():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            try:
                self.loop.run_forever()
            finally:
                pending = asyncio.all_tasks(self.loop)
                if pending:
                    self.loop.run_until_complete(
                        asyncio.gather(*pending, return_exceptions=True)
                    )
                self.loop.close()

        self.thread = threading.Thread(target=run_loop, daemon=True)
        self.thread.start()
        while self.loop is None or not self.loop.is_running():
            threading.Event().wait(0.01)

    def _stop_loop(self):
        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(self.loop.stop)
        if self.thread:
            self.thread.join(timeout=1.0)

    def run_async(self, coro, timeout: Optional[float] = None):
        if not self.loop:
            self._start_loop()

        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        try:
            return future.result(timeout)
        except Exception as e:
            future.cancel()
            raise e


class TracedRedisHuey(RedisHuey):
    def _execute(self, task, timestamp):
        if not OTEL_ENABLED:
            return super()._execute(task, timestamp)

        from opentelemetry import trace

        task_name = getattr(task, "name", task.__class__.__name__)
        tracer = trace.get_tracer(__name__)
        with tracer.start_as_current_span(f"huey.task {task_name}") as span:
            span.set_attribute("huey.task_name", task_name)
            span.set_attribute("huey.task_id", task.id)
            return super()._execute(task, timestamp)


# Singleton instance containing the huey database.
huey = TracedRedisHuey(
    "selfprivacy-api",
    url=RedisPool.connection_url(dbnumber=HUEY_DATABASE_NUMBER),
    immediate=immediate(),
    utc=True,
)


@huey.signal(SIGNAL_ERROR)
def _mark_job_failed_on_task_error(signal, task, exc=None):
    """Mark a task's Job as ERROR when the task raises an unhandled exception.

    Without this, an uncaught exception in a task (e.g. a missing binary in the
    service PATH) leaves the associated Job stuck in RUNNING forever, which the
    app renders as an infinite spinner. Marking the Job ERROR makes the failure
    visible to the user instead.
    """
    # Lazy import to avoid an import cycle at module load time.
    from selfprivacy_api.jobs import Job, Jobs, JobStatus

    try:
        candidates = list(getattr(task, "args", ()) or ()) + list(
            (getattr(task, "kwargs", {}) or {}).values()
        )
        job = next((c for c in candidates if isinstance(c, Job)), None)
        if job is None:
            return
        Jobs.update(
            job=job,
            status=JobStatus.ERROR,
            status_text="Task failed unexpectedly",
            error=f"{type(exc).__name__}: {exc}" if exc is not None else "Task failed",
        )
    except Exception:
        # An error handler must never raise.
        pass


huey_async_helper = HueyAsyncHelper()


@huey.on_startup()
def run_async_helper_event_loop():
    huey_async_helper._start_loop()

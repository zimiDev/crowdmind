"""Token and latency tracking for LLM and Zep calls.

Records are appended as JSON lines to the ``usage.jsonl`` of the current scope
(a project, simulation or report directory). Calls made outside a scope are not
recorded. Tracking never raises into the caller.

Standard library only: the simulation script loads this file by path.
"""

import json
import os
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime

_SCOPE: ContextVar = ContextVar("socimorrow_usage_scope", default=(None, None))
_LOCK = threading.Lock()


@contextmanager
def usage_scope(stage: str | None = None, path: str | None = None):
    """Set the stage label and/or target file; unset values are inherited.

    Thread pools do not inherit this: submit ``contextvars.copy_context().run``.
    """

    old_stage, old_path = _SCOPE.get()
    token = _SCOPE.set((stage or old_stage, path or old_path))
    try:
        yield
    finally:
        _SCOPE.reset(token)


def append_record(path: str, record: dict) -> None:
    """Append one line with a single ``O_APPEND`` write (safe across threads and processes)."""

    line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
    with _LOCK:
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)


def record(kind: str, *, latency_ms: float | None = None, ok: bool = True, **fields) -> None:
    stage, path = _SCOPE.get()
    if not path:
        return
    entry = {
        "ts": datetime.now().isoformat(),
        "kind": kind,
        "stage": stage or "unknown",
        "latency_ms": None if latency_ms is None else round(latency_ms, 1),
        "ok": ok,
        **fields,
    }
    try:
        # A deleted project/simulation/report must not be recreated.
        if os.path.isdir(os.path.dirname(path)):
            append_record(path, entry)
    except (OSError, TypeError, ValueError):
        pass


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _record_llm(model, started: float, response=None, error: BaseException | None = None) -> None:
    usage = getattr(response, "usage", None)
    prompt = _count(getattr(usage, "prompt_tokens", None))
    completion = _count(getattr(usage, "completion_tokens", None))
    total = _count(getattr(usage, "total_tokens", None))
    if total is None and prompt is not None and completion is not None:
        total = prompt + completion
    fields = {
        "model": None if model is None else str(model),
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
    }
    if error is not None:
        fields["error_type"] = type(error).__name__
    record("llm", latency_ms=(time.monotonic() - started) * 1000, ok=error is None, **fields)


def instrument_openai_client(client):
    """Record every ``chat.completions.create`` of an OpenAI SDK client.

    Latency includes the SDK's own retries.
    """

    try:
        completions = client.chat.completions
        original = completions.create
    except AttributeError:
        return client

    def create(*args, **kwargs):
        started = time.monotonic()
        try:
            response = original(*args, **kwargs)
        except BaseException as error:
            _record_llm(kwargs.get("model"), started, error=error)
            raise
        _record_llm(kwargs.get("model"), started, response)
        return response

    completions.create = create
    return client


def instrument_camel_model(model, model_name: str | None = None) -> bool:
    """Wrap a CAMEL model backend's ``run``/``arun``. Returns False if it cannot."""

    run, arun = getattr(model, "run", None), getattr(model, "arun", None)
    if not callable(arun):
        return False

    def tracked_run(*args, **kwargs):
        started = time.monotonic()
        try:
            response = run(*args, **kwargs)
        except BaseException as error:
            _record_llm(model_name, started, error=error)
            raise
        _record_llm(model_name, started, response)
        return response

    async def tracked_arun(*args, **kwargs):
        started = time.monotonic()
        try:
            response = await arun(*args, **kwargs)
        except BaseException as error:
            _record_llm(model_name, started, error=error)
            raise
        _record_llm(model_name, started, response)
        return response

    try:
        if callable(run):
            model.run = tracked_run
        model.arun = tracked_arun
    except (AttributeError, TypeError):
        return False
    return True


def instrument_httpx_client(client, kind: str = "zep") -> None:
    """Count and time HTTP requests of an ``httpx.Client`` (used for Zep Cloud).

    Each HTTP attempt counts once; latency is time to response headers.
    Requests that fail without a response are not recorded.
    """

    def on_request(request):
        request.extensions["socimorrow_started"] = time.monotonic()

    def on_response(response):
        started = response.request.extensions.get("socimorrow_started")
        record(
            kind,
            latency_ms=None if started is None else (time.monotonic() - started) * 1000,
            ok=response.status_code < 400,
        )

    hooks = client.event_hooks
    hooks["request"] = [*hooks.get("request", []), on_request]
    hooks["response"] = [*hooks.get("response", []), on_response]
    client.event_hooks = hooks

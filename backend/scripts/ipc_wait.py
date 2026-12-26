"""Command-waiting mode helpers for the simulation script (standard library only)."""

import asyncio
import importlib.util
import os
import time

DEFAULT_IDLE_MINUTES = 30.0


def _load_atomic_write():
    # By path: importing the ``app`` package would load the whole backend.
    path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "app", "utils", "atomic_write.py"
    )
    spec = importlib.util.spec_from_file_location("socimorrow_atomic_write", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


write_json_atomic = _load_atomic_write().write_json_atomic


def idle_timeout_seconds() -> float:
    """SIMULATION_IDLE_TIMEOUT_MINUTES (default 30); 0 or less waits forever."""

    try:
        minutes = float(os.environ.get("SIMULATION_IDLE_TIMEOUT_MINUTES", DEFAULT_IDLE_MINUTES))
    except ValueError:
        minutes = DEFAULT_IDLE_MINUTES
    return minutes * 60


async def wait_for_commands(handler, shutdown_event, idle_timeout: float,
                            poll_interval: float = 0.5) -> str:
    """Serve IPC commands until closed, signalled or idle; returns the reason."""

    last_activity = time.monotonic()
    while not shutdown_event.is_set():
        busy = handler.poll_command() is not None
        if not await handler.process_commands():
            return "closed"
        if busy:
            last_activity = time.monotonic()
        elif idle_timeout > 0 and time.monotonic() - last_activity >= idle_timeout:
            return "idle"
        try:
            await asyncio.wait_for(shutdown_event.wait(), timeout=poll_interval)
        except asyncio.TimeoutError:
            pass
    return "signal"

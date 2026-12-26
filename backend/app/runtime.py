"""Environment flags shared by the app factory, entry point and cleanup hooks."""

import os


def env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def reloader_enabled() -> bool:
    """The Werkzeug reloader is opt-in: it restarts the server under simulations."""

    return env_flag("FLASK_DEBUG") and env_flag("FLASK_USE_RELOADER")


def is_reloader_parent() -> bool:
    """The file-watching parent serves nothing and must not touch run state."""

    return reloader_enabled() and os.environ.get("WERKZEUG_RUN_MAIN") != "true"

"""Reproducibility manifest: what was run, with which software and inputs. No secrets."""

import hashlib
import os
import platform
import re
import subprocess
import tomllib
from datetime import datetime
from importlib import metadata
from urllib.parse import urlsplit

from ...config import Config
from ...models.project import ProjectManager
from . import data as data_module

MANIFEST_VERSION = "1"
_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
_PROMPT_MODULES = (
    "report_agent.py",
    "simulation_config_generator.py",
    "oasis_profile_generator.py",
    "ontology_generator.py",
)
_SECRET_KEY = re.compile(r"api[_-]?key|secret|password|authorization|access[_-]?token", re.I)


def host_only(url) -> str | None:
    """Host and port of a URL: no scheme, credentials, path or query."""

    if not url:
        return None
    try:
        text = str(url)
        parts = urlsplit(text if "//" in text else f"//{text}")
        return f"{parts.hostname}:{parts.port}" if parts.port else parts.hostname
    except ValueError:
        return None


def scrub(value):
    """A copy of a config without secret-looking keys, with URLs reduced to hosts."""

    if isinstance(value, dict):
        clean = {}
        for key, item in value.items():
            if _SECRET_KEY.search(str(key)):
                continue
            if str(key).endswith("base_url"):
                clean[f"{key}_host"] = host_only(item)
            else:
                clean[key] = scrub(item)
        return clean
    if isinstance(value, list):
        return [scrub(item) for item in value]
    return value


def _app_version() -> str | None:
    try:
        with open(os.path.join(_BACKEND, "pyproject.toml"), "rb") as f:
            return tomllib.load(f)["project"]["version"]
    except (OSError, KeyError, ValueError):
        return None


def _git_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=_BACKEND,
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None if result.returncode == 0 else None


def _package(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def prompts_hash() -> str:
    """Hash of the source files that contain the LLM prompts."""

    digest = hashlib.sha256()
    for name in _PROMPT_MODULES:
        digest.update(_sha256(os.path.join(_BACKEND, "app", "services", name)).encode())
    return digest.hexdigest()


def _input_hashes(project_id: str) -> list[dict]:
    if not project_id:
        return []
    try:
        paths = ProjectManager.get_project_files(project_id)
        hashes = [
            {"file": os.path.basename(p), "sha256": _sha256(p), "bytes": os.path.getsize(p)}
            for p in sorted(paths)
        ]
        text = os.path.join(ProjectManager._get_project_dir(project_id), "extracted_text.txt")
        if os.path.exists(text):
            hashes.append({"file": "extracted_text.txt", "sha256": _sha256(text),
                           "bytes": os.path.getsize(text)})
        return hashes
    except (OSError, ValueError):
        return []


def planned_rounds(config: dict, max_rounds=None) -> int | None:
    time_config = config.get("time_config") or {}
    try:
        total = int(time_config.get("total_simulation_hours", 72) * 60
                    // time_config.get("minutes_per_round", 30))
    except (TypeError, ZeroDivisionError):
        return None
    limit = max_rounds or config.get("max_rounds")
    return min(total, limit) if limit else total


def build(simulation_id: str) -> dict:
    sim_dir = data_module.simulation_dir(simulation_id)
    config = data_module.read_json(os.path.join(sim_dir, "simulation_config.json"))
    state = data_module.read_json(os.path.join(sim_dir, "state.json"))
    run_state = data_module.read_json(os.path.join(sim_dir, "run_state.json"))
    options = data_module.read_json(os.path.join(sim_dir, "run_options.json"))
    seed = options.get("seed") if options else config.get("seed")
    return {
        "manifest_version": MANIFEST_VERSION,
        "generated_at": datetime.now().isoformat(),
        "note": "software versions and git commit are those at export time, not necessarily at run time",
        "app": {"name": "SociMorrow", "version": _app_version(), "git_commit": _git_commit()},
        "runtime": {
            "python": platform.python_version(),
            "packages": {n: _package(n) for n in ("camel-ai", "camel-oasis", "openai", "zep-cloud")},
        },
        "llm": {
            "configured_at_prepare": {
                "model": config.get("llm_model"),
                "base_url_host": host_only(config.get("llm_base_url")),
            },
            "configured_at_export": {
                "model": Config.LLM_MODEL_NAME,
                "base_url_host": host_only(Config.LLM_BASE_URL),
            },
        },
        "zep": {
            "used": bool(state.get("graph_id")),
            "graph_memory_update": options.get("graph_memory_update"),
        },
        "simulation": {
            "simulation_id": simulation_id,
            "project_id": state.get("project_id"),
            "status": state.get("status"),
            "platforms_enabled": [p for p in data_module.PLATFORMS
                                  if state.get(f"enable_{p}", True)],
            "forked_from": config.get("forked_from"),
        },
        "run": {
            "options": options or None,
            "status": run_state.get("runner_status"),
            "planned_rounds": planned_rounds(config, options.get("max_rounds")),
            "rounds_recorded": run_state.get("current_round"),
        },
        "random_seed": {
            "seed": seed,
            "note": "the seed fixes the runner's agent activation and Python/NumPy random state only; "
                    "LLM outputs remain nondeterministic, and concurrent execution can change "
                    "the order of events",
        },
        "timestamps": {
            "created_at": state.get("created_at"),
            "config_generated_at": config.get("generated_at"),
            "run_started_at": run_state.get("started_at"),
            "run_completed_at": run_state.get("completed_at"),
        },
        "inputs": _input_hashes(state.get("project_id")),
        "prompts_sha256": prompts_hash(),
        "config": scrub(config),
    }

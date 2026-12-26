"""Request validation shared by every API blueprint."""

import math

from flask import jsonify, request

from ..config import Config
from ..models.project import ProjectManager
from ..utils.ids import is_valid_id
from ..utils.locale import t

_ID_KEYS = {
    "project_id": "project",
    "simulation_id": "simulation",
    "report_id": "report",
    "task_id": "task",
    "graph_id": "graph",
    "entity_uuid": "entity",
}

# Endpoints that read a Cloud graph named by the caller.
_GRAPH_READERS = frozenset({
    "graph.get_graph_data",
    "simulation.get_graph_entities",
    "simulation.get_entity_detail",
    "simulation.get_entities_by_type",
    "simulation.generate_profiles",
    "simulation.create_simulation",
    "report.search_graph_tool",
    "report.get_graph_statistics_tool",
})

MAX_CHAT_MESSAGE = 4000
MAX_CHAT_HISTORY = 20


def _error(message: str, status: int = 400):
    return jsonify({"success": False, "error": message}), status


def _is_int(value, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def _check_ids(values) -> str | None:
    for key, kind in _ID_KEYS.items():
        value = values.get(key)
        if value is None or value == "":
            continue  # "required" errors belong to the handler
        if not is_valid_id(kind, value):
            return f"Invalid {kind} id"
    return None


_BOOL_KEYS = (
    "force", "force_regenerate", "enable_twitter", "enable_reddit",
    "enable_graph_memory_update", "use_llm", "use_llm_for_profiles",
)


def _check_types(body: dict) -> str | None:
    for key in _BOOL_KEYS:
        if key in body and type(body[key]) is not bool:
            return f"{key} must be a JSON boolean"
    for key in ("agent_id", "parallel_profile_count", "chunk_size", "chunk_overlap", "limit"):
        value = body.get(key)
        if value is not None and (type(value) is not int or value < 0):
            return f"{key} must be a non-negative integer"
    for key in ("prompt", "platform", "requirement", "query", "simulation_requirement"):
        if body.get(key) is not None and not isinstance(body[key], str):
            return f"{key} must be a string"
    types = body.get("entity_types")
    if types is not None and (
        not isinstance(types, list) or not all(isinstance(item, str) for item in types)
    ):
        return "entity_types must be a list of strings"
    interviews = body.get("interviews")
    if interviews is not None and (
        not isinstance(interviews, list)
        or not all(
            isinstance(item, dict)
            and type(item.get("agent_id", 0)) is int
            and isinstance(item.get("prompt", ""), str)
            for item in interviews
        )
    ):
        return "interviews must be a list of {agent_id: integer, prompt: string}"
    return None


def _check_bounds(body: dict) -> str | None:
    endpoint = request.endpoint
    if endpoint == "graph.build_graph":
        size, overlap = body.get("chunk_size"), body.get("chunk_overlap")
        if size is not None and not _is_int(size, 100, 5000):
            return "chunk_size must be an integer from 100 to 5000"
        if overlap is not None and not _is_int(overlap, 0, 4999):
            return "chunk_overlap must satisfy 0 <= chunk_overlap < chunk_size"
    elif endpoint == "simulation.prepare_simulation":
        if "parallel_profile_count" in body and not _is_int(body["parallel_profile_count"], 1, 10):
            return "parallel_profile_count must be an integer from 1 to 10"
    elif endpoint == "simulation.start_simulation":
        rounds = body.get("max_rounds")
        if rounds is not None:
            try:
                too_many = int(rounds) > Config.MAX_ROUNDS_LIMIT
            except (TypeError, ValueError, OverflowError):
                return t("api.maxRoundsInvalid")
            if too_many:
                return f"max_rounds must be at most {Config.MAX_ROUNDS_LIMIT}"
    elif endpoint in {
        "simulation.interview_agent",
        "simulation.interview_agents_batch",
        "simulation.interview_all_agents",
        "simulation.close_simulation_env",
    }:
        if "timeout" in body:
            timeout = body["timeout"]
            if (
                type(timeout) not in (int, float)
                or not math.isfinite(timeout)
                or not 1 <= timeout <= 180
            ):
                return "timeout must be a number from 1 to 180"
    elif endpoint == "report.chat_with_report_agent":
        message = body.get("message")
        if message is not None and (not isinstance(message, str) or len(message) > MAX_CHAT_MESSAGE):
            return f"message must be a string of at most {MAX_CHAT_MESSAGE} characters"
        history = body.get("chat_history")
        if history is not None and (not isinstance(history, list) or len(history) > MAX_CHAT_HISTORY):
            return f"chat_history must be a list of at most {MAX_CHAT_HISTORY} items"
    elif endpoint == "report.search_graph_tool":
        if "limit" in body and not _is_int(body["limit"], 1, 50):
            return "limit must be an integer from 1 to 50"
    return None


def validate_request():
    """``before_request`` hook: identifiers, bounds and graph ownership."""

    view_args = request.view_args or {}
    # view_args are never empty strings, so this rejects "." and ".." too.
    error = _check_ids(view_args) or _check_ids(request.args)
    if error:
        return _error(error)
    platform = request.args.get("platform")
    if platform and platform not in ("twitter", "reddit"):
        return _error("Invalid platform")

    body = {}
    if (
        request.method not in {"GET", "HEAD", "OPTIONS"}
        and request.mimetype != "multipart/form-data"
        and request.get_data(cache=True)
    ):
        parsed = request.get_json(silent=True) if request.is_json else None
        if not isinstance(parsed, dict):
            return _error("Request body must be a JSON object")
        body = parsed
    error = _check_ids(body) or _check_bounds(body) or _check_types(body)
    if error:
        return _error(error)

    if request.endpoint in _GRAPH_READERS:
        graph_id = view_args.get("graph_id") or body.get("graph_id")
        if graph_id and not ProjectManager.find_projects_by_graph_id(graph_id):
            return _error("No local project references this graph", 404)
    return None

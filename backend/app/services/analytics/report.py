"""Entry points combining the analytics, with an on-disk cache."""

import json
import os

from ...utils.atomic_write import write_json_atomic
from . import data as data_module
from .evolution import evolution
from .limitations import DISCLAIMER, build, to_markdown
from .sentiment import LEXICON_VERSION, distribution, score_items

METHODS = ("lexicon", "llm")
ANALYTICS_VERSION = "1"


def _cache_path(sim_dir: str, method: str) -> str:
    return os.path.join(sim_dir, f"analytics_cache_{method}.json")


def _cache_key(sim_dir: str) -> list:
    paths = [data_module.action_log_path(sim_dir, p) for p in data_module.PLATFORMS]
    paths.append(os.path.join(sim_dir, "simulation_config.json"))
    stats = []
    for path in paths:
        try:
            stat = os.stat(path)
            stats.append([stat.st_mtime_ns, stat.st_size])
        except OSError:
            stats.append(None)
    return [ANALYTICS_VERSION, LEXICON_VERSION, stats]


def cached(simulation_id: str, method: str) -> dict | None:
    sim_dir = data_module.simulation_dir(simulation_id)
    entry = data_module.read_json(_cache_path(sim_dir, method))
    if entry.get("key") != _cache_key(sim_dir):
        return None
    return entry.get("result")


def analytics(simulation_id: str, method: str = "lexicon") -> dict:
    result = cached(simulation_id, method)
    if result is not None:
        return result
    sim_dir = data_module.simulation_dir(simulation_id)
    key = _cache_key(sim_dir)  # before reading: a concurrent append invalidates
    data = data_module.load(simulation_id)
    items = score_items(data, method)
    result = {
        "simulation_id": simulation_id,
        "method": method,
        "platforms": data["platforms"],
        "distribution": distribution(data, items),
        "evolution": evolution(data, items),
        "limitations": build(data, items, method),
    }
    result = json.loads(json.dumps(result))
    try:
        write_json_atomic(_cache_path(sim_dir, method), {"key": key, "result": result})
    except OSError:
        pass
    return result


def limitations(simulation_id: str) -> dict:
    data = data_module.load(simulation_id)
    return build(data, score_items(data))


def limitations_markdown(simulation_id: str) -> str:
    """Never fails: the disclaimer is added even if the details cannot be computed."""

    try:
        return to_markdown(limitations(simulation_id))
    except Exception:
        from ...utils.logger import get_logger

        get_logger("socimorrow.analytics").exception("Could not build limitations")
        return f"## Limitations\n\n**{DISCLAIMER}**\n"

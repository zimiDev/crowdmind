"""Run a variant of a prepared simulation on the same population."""

import copy
import json
import os
import shutil

from ...config import Config
from ...utils.atomic_write import write_text_atomic
from ...utils.errors import PublicError
from ..simulation_manager import SimulationManager, SimulationStatus
from . import data as data_module

OVERRIDES = ("max_rounds", "platform", "initial_posts", "seed")
PLATFORM_CHOICES = ("twitter", "reddit", "parallel")
MAX_POSTS = 20
MAX_POST_CHARS = 2000
MAX_SEED = 2 ** 32 - 1
PROFILE_FILES = {"twitter": "twitter_profiles.csv", "reddit": "reddit_profiles.json"}


def valid_seed(value) -> bool:
    return type(value) is int and 0 <= value <= MAX_SEED


def saved_platform(simulation_id: str) -> str | None:
    """The platform a forked variant was made for, if any."""

    path = os.path.join(data_module.simulation_dir(simulation_id), "simulation_config.json")
    value = data_module.read_json(path).get("platform")
    return value if value in PLATFORM_CHOICES else None


def _initial_posts(posts, config: dict) -> list[dict]:
    if not isinstance(posts, list) or not 1 <= len(posts) <= MAX_POSTS:
        raise PublicError(f"initial_posts must be a list of 1 to {MAX_POSTS} posts")
    agents = {a.get("agent_id"): a for a in config.get("agent_configs") or []}
    original = (config.get("event_config") or {}).get("initial_posts") or []
    default = original[0].get("poster_agent_id") if original else next(iter(agents), None)
    result = []
    for post in posts:
        if not isinstance(post, dict) or set(post) - {"content", "poster_agent_id"}:
            raise PublicError("each initial post takes only content and poster_agent_id")
        content = post.get("content")
        if not isinstance(content, str) or not content.strip() or len(content) > MAX_POST_CHARS:
            raise PublicError(f"post content must be 1 to {MAX_POST_CHARS} characters")
        poster = post.get("poster_agent_id", default)
        if type(poster) is not int or poster not in agents:
            raise PublicError("poster_agent_id must be an agent of this simulation")
        result.append({
            "content": content,
            "poster_type": agents[poster].get("entity_type", ""),
            "poster_agent_id": poster,
        })
    return result


def fork(source_id: str, overrides: dict) -> dict:
    unknown = sorted(set(overrides) - set(OVERRIDES))
    if unknown:
        raise PublicError(f"Unknown overrides: {', '.join(unknown)}; allowed: {', '.join(OVERRIDES)}")
    manager = SimulationManager()
    source = manager.get_simulation(source_id)
    source_dir = data_module.simulation_dir(source_id)
    config = data_module.read_json(os.path.join(source_dir, "simulation_config.json"))
    if not source or not config or source.status == SimulationStatus.PREPARING:
        raise PublicError("The source simulation is not prepared")

    config = copy.deepcopy(config)
    rounds = overrides.get("max_rounds")
    if rounds is not None:
        if type(rounds) is not int or not 1 <= rounds <= Config.MAX_ROUNDS_LIMIT:
            raise PublicError(f"max_rounds must be an integer from 1 to {Config.MAX_ROUNDS_LIMIT}")
        config["max_rounds"] = rounds
    platform = overrides.get("platform")
    if platform is not None:
        if platform not in PLATFORM_CHOICES:
            raise PublicError("platform must be twitter, reddit or parallel")
        config["platform"] = platform
    platform = config.get("platform")
    if platform:
        enabled = {p: platform in (p, "parallel") for p in PROFILE_FILES}
    else:
        enabled = {"twitter": source.enable_twitter, "reddit": source.enable_reddit}
    for name, on in enabled.items():
        if on and not os.path.exists(os.path.join(source_dir, PROFILE_FILES[name])):
            raise PublicError(f"The source simulation has no {name} profiles")
    if "seed" in overrides:
        if not valid_seed(overrides["seed"]):
            raise PublicError(f"seed must be an integer from 0 to {MAX_SEED}")
        config["seed"] = overrides["seed"]
    if "initial_posts" in overrides:
        posts = _initial_posts(overrides["initial_posts"], config)
        config.setdefault("event_config", {})["initial_posts"] = posts
    posters = [p.get("poster_agent_id")
               for p in (config.get("event_config") or {}).get("initial_posts") or []]
    if "initial_posts" in overrides and enabled["twitter"] and len(set(posters)) != len(posters):
        raise PublicError("Twitter publishes one initial post per agent; use distinct posters")

    state = manager.create_simulation(
        project_id=source.project_id,
        graph_id=source.graph_id,
        enable_twitter=enabled["twitter"],
        enable_reddit=enabled["reddit"],
    )
    target = data_module.simulation_dir(state.simulation_id)
    try:
        for filename in PROFILE_FILES.values():
            path = os.path.join(source_dir, filename)
            if os.path.exists(path):
                shutil.copyfile(path, os.path.join(target, filename))
        config.update(simulation_id=state.simulation_id, forked_from=source_id)
        write_text_atomic(
            os.path.join(target, "simulation_config.json"),
            json.dumps(config, ensure_ascii=False, indent=2),
        )
        for name in ("entities_count", "profiles_count", "entity_types", "config_reasoning"):
            setattr(state, name, getattr(source, name))
        state.profiles_generated = state.config_generated = True
        state.status = SimulationStatus.READY
        manager._save_simulation_state(state)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return {
        **state.to_dict(),
        "forked_from": source_id,
        "overrides": {k: overrides[k] for k in OVERRIDES if k in overrides},
    }

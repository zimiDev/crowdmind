"""Load a simulation's config and action logs."""

import json
import os
from collections import Counter

from ...utils.ids import safe_id_path
from ..simulation_manager import SimulationManager

PLATFORMS = ("twitter", "reddit")
TEXT_ACTIONS = ("CREATE_POST", "CREATE_COMMENT", "QUOTE_POST")


def simulation_dir(simulation_id: str) -> str:
    return safe_id_path(SimulationManager.SIMULATION_DATA_DIR, simulation_id)


def read_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f)
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def action_log_path(sim_dir: str, platform: str) -> str:
    return os.path.join(sim_dir, platform, "actions.jsonl")


def _text(action_type: str, args: dict) -> str | None:
    if action_type not in TEXT_ACTIONS:
        return None
    value = args.get("quote_content") or args.get("content") if action_type == "QUOTE_POST" \
        else args.get("content")
    return value if isinstance(value, str) and value.strip() else None


def _read_platform(path: str, platform: str) -> tuple[list[dict], dict[int, int]]:
    actions, hours = [], {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue  # a line still being written
                if not isinstance(entry, dict) or type(entry.get("round")) is not int:
                    continue
                if "event_type" in entry:
                    if entry["event_type"] == "round_start":
                        hours[entry["round"]] = entry.get("simulated_hour")
                    continue
                if type(entry.get("agent_id")) is not int:
                    continue
                args = entry.get("action_args")
                args = args if isinstance(args, dict) else {}
                action_type = str(entry.get("action_type", ""))
                actions.append({
                    "platform": platform,
                    "round": entry["round"],
                    "timestamp": entry.get("timestamp"),
                    "agent_id": entry["agent_id"],
                    "agent_name": str(entry.get("agent_name", "")),
                    "action_type": action_type,
                    "action_args": args,
                    "content": _text(action_type, args),
                    "success": entry.get("success", True) is not False,
                    "duplicate_seed_record": False,
                })
    except OSError:
        pass
    return actions, hours


def _mark_seed_relogs(actions: list[dict]) -> None:
    """The runner logs seed posts in round 0 and again when it first reads the database."""

    seeds = Counter(
        (a["agent_id"], a["content"]) for a in actions
        if a["round"] == 0 and a["action_type"] == "CREATE_POST"
    )
    for action in actions:
        key = (action["agent_id"], action["content"])
        if action["round"] > 0 and action["action_type"] == "CREATE_POST" and seeds[key] > 0:
            seeds[key] -= 1
            action["duplicate_seed_record"] = True


def load(simulation_id: str) -> dict:
    sim_dir = simulation_dir(simulation_id)
    config = read_json(os.path.join(sim_dir, "simulation_config.json"))
    agents = {}
    for agent in config.get("agent_configs") or []:
        if isinstance(agent, dict) and type(agent.get("agent_id")) is int:
            agents[agent["agent_id"]] = agent

    all_actions, rounds, platforms = [], {}, []
    for platform in PLATFORMS:
        path = action_log_path(sim_dir, platform)
        if not os.path.exists(path):
            continue
        platforms.append(platform)
        actions, hours = _read_platform(path, platform)
        _mark_seed_relogs(actions)
        all_actions += actions
        for number, hour in hours.items():
            rounds.setdefault(number, hour)
    for action in all_actions:
        rounds.setdefault(action["round"], None)

    return {
        "simulation_id": simulation_id,
        "sim_dir": sim_dir,
        "state": read_json(os.path.join(sim_dir, "state.json")),
        "config": config,
        "agents": agents,
        "platforms": platforms,
        "rounds": dict(sorted(rounds.items())),
        "raw_actions": all_actions,
        # What actually happened: no failed actions, no re-logged seed posts
        "actions": [a for a in all_actions if a["success"] and not a["duplicate_seed_record"]],
    }


def agent_name(data: dict, agent_id: int) -> str:
    name = data["agents"].get(agent_id, {}).get("entity_name")
    if name:
        return str(name)
    return next(
        (a["agent_name"] for a in data["raw_actions"] if a["agent_id"] == agent_id),
        f"Agent_{agent_id}",
    )

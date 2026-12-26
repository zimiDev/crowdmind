"""Side-by-side comparison of recorded simulation runs."""

from collections import Counter

from . import data as data_module
from .manifest import host_only, planned_rounds
from .report import analytics

ENGAGEMENT_ACTIONS = (
    "LIKE_POST", "DISLIKE_POST", "LIKE_COMMENT", "DISLIKE_COMMENT",
    "REPOST", "QUOTE_POST", "CREATE_COMMENT", "FOLLOW",
)
MIN_SIMULATIONS, MAX_SIMULATIONS = 2, 5


def top_agents(data: dict, limit: int = 5) -> list[dict]:
    """By actions taken, then by reactions received on their content."""

    taken = Counter(a["agent_id"] for a in data["actions"] if a["round"] > 0)
    names = {data_module.agent_name(data, i): i for i in set(data["agents"]) | set(taken)}
    received = Counter()
    for action in data["actions"]:
        if action["action_type"] not in ENGAGEMENT_ACTIONS:
            continue
        author = (action["action_args"].get("post_author_name")
                  or action["action_args"].get("comment_author_name"))
        if author in names:
            received[names[author]] += 1
    ranked = sorted(set(taken) | set(received), key=lambda i: (-taken[i], -received[i], i))
    return [
        {"agent_id": i, "agent_name": data_module.agent_name(data, i),
         "actions": taken[i], "reactions_received": received[i]}
        for i in ranked[:limit]
    ]


def metrics(simulation_id: str) -> dict:
    data = data_module.load(simulation_id)
    result = analytics(simulation_id)
    agent_actions = [a for a in data["actions"] if a["round"] > 0]
    per_round = Counter(a["round"] for a in agent_actions)
    counts = Counter(a["action_type"] for a in agent_actions)
    engagement = sum(counts[k] for k in ENGAGEMENT_ACTIONS)
    rounds = result["evolution"]["rounds"]
    observed = [r for r in rounds if r["source"] == "observed"]
    return {
        "has_run_results": bool(data["platforms"]),
        "total_actions": len(agent_actions),
        "actions_per_round": [{"round": n, "actions": per_round[n]} for n in data["rounds"] if n > 0],
        "action_types": dict(sorted(counts.items())),
        "engagement": {
            "total": engagement,
            "per_agent": round(engagement / len(data["agents"]), 4) if data["agents"] else None,
        },
        "sentiment": result["distribution"]["overall"],
        "evolution": [
            {k: r[k] for k in ("round", "source", "mean_sentiment", "stance_shares", "polarization")}
            for r in rounds
        ],
        "final_polarization": observed[-1]["polarization"] if observed else None,
        "shifts": len(result["evolution"]["shifts"]),
        "top_agents": top_agents(data),
        "limitations": result["limitations"],
    }


def comparable_parameters(simulation_id: str) -> dict:
    data = data_module.load(simulation_id)
    config, state = data["config"], data["state"]
    options = data_module.read_json(f"{data['sim_dir']}/run_options.json")
    events = config.get("event_config") or {}
    params = {
        "rounds": planned_rounds(config, options.get("max_rounds")),
        "agents": len(data["agents"]),
        "platforms": [options["platform"]] if options.get("platform") in data_module.PLATFORMS
        else [p for p in data_module.PLATFORMS if state.get(f"enable_{p}", True)],
        "model": config.get("llm_model"),
        "base_url_host": host_only(config.get("llm_base_url")),
        "seed": options.get("seed") if options else config.get("seed"),
        "scenario": config.get("simulation_requirement"),
        "initial_posts": events.get("initial_posts"),
        "hot_topics": events.get("hot_topics"),
        "narrative_direction": events.get("narrative_direction"),
        "population": {
            str(i): [a.get("entity_name"), a.get("stance"), a.get("sentiment_bias"),
                     a.get("activity_level"), a.get("influence_weight")]
            for i, a in sorted(data["agents"].items())
        },
    }
    for group in ("time_config", "twitter_config", "reddit_config"):
        for key, value in (config.get(group) or {}).items():
            params[f"{group}.{key}"] = value
    return params


def config_diff(simulation_ids: list[str]) -> list[dict]:
    params = {i: comparable_parameters(i) for i in simulation_ids}
    keys = sorted({k for p in params.values() for k in p})
    diff = []
    for key in keys:
        values = [params[i].get(key) for i in simulation_ids]
        if all(v == values[0] for v in values):
            continue
        if key == "population":
            agents = sorted({a for v in values for a in (v or {})}, key=int)
            differing = [a for a in agents if len({str((v or {}).get(a)) for v in values}) > 1]
            diff.append({"parameter": key, "differing_agent_ids": [int(a) for a in differing]})
        else:
            diff.append({"parameter": key,
                         "values": {i: params[i].get(key) for i in simulation_ids}})
    return diff


def compare(simulation_ids: list[str]) -> dict:
    return {
        "simulation_ids": simulation_ids,
        "simulations": [{"simulation_id": i, **metrics(i)} for i in simulation_ids],
        "config_diff": config_diff(simulation_ids),
        "notes": [
            "each simulation is a single run: differences can come from chance, "
            "not from the changed parameters",
        ],
    }

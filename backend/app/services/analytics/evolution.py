"""Opinion per round, agent trajectories, polarization and shifts."""

from statistics import fmean, pvariance

from .data import agent_name
from .sentiment import aggregate, label_for, stance_for, stance_score


def bimodality_coefficient(values: list[float]) -> float | None:
    """Sarle's bimodality coefficient with sample-corrected skew and excess kurtosis.

    ``(g^2 + 1) / (k + 3(n-1)^2 / ((n-2)(n-3)))``; above 5/9 suggests two camps.
    """

    n = len(values)
    if n < 4:
        return None
    mean = fmean(values)
    m2, m3, m4 = (fmean((v - mean) ** p for v in values) for p in (2, 3, 4))
    if m2 < 1e-12:
        return None
    skew = (m3 / m2 ** 1.5) * (n * (n - 1)) ** 0.5 / (n - 2)
    kurtosis = ((n + 1) * (m4 / m2 ** 2 - 3) + 6) * (n - 1) / ((n - 2) * (n - 3))
    return round((skew ** 2 + 1) / (kurtosis + 3 * (n - 1) ** 2 / ((n - 2) * (n - 3))), 4)


def _polarization(opinions: list[float], spoken: list[float]) -> dict:
    return {
        "variance": round(pvariance(opinions), 4) if opinions else None,
        "bimodality_coefficient": bimodality_coefficient(opinions),
        "text_only_variance": round(pvariance(spoken), 4) if len(spoken) > 1 else None,
    }


def _point(round_number: int, score: float, value: float, n: int) -> dict:
    return {
        "round": round_number,
        "sentiment": round(score, 4),
        "label": label_for(score),
        "stance_score": round(value, 4),
        "stance": stance_for(value),
        "n_items": n,
    }


def evolution(data: dict, items: list[dict]) -> dict:
    """Round 0 is the static priors from the config; later rounds are observed text.

    An agent's opinion carries forward until it writes again.
    """

    own = [i for i in items if not i["seed"]]
    ids = sorted(set(data["agents"]) | {i["agent_id"] for i in own})
    trajectories, opinions, spoken = {}, {}, {}
    for agent_id in ids:
        agent = data["agents"].get(agent_id, {})
        try:
            bias = max(-1.0, min(1.0, float(agent.get("sentiment_bias") or 0)))
        except (TypeError, ValueError):
            bias = 0.0
        value = stance_score(agent, bias)
        opinions[agent_id] = value
        trajectories[agent_id] = [_point(0, bias, value, 0)]

    baseline = [trajectories[a][0] for a in ids]
    rounds = [{
        "round": 0,
        "source": "static_priors",
        "simulated_hour": None,
        "n_items": 0,
        "active_agents": 0,
        "mean_sentiment": round(fmean(p["sentiment"] for p in baseline), 4) if baseline else None,
        "label_shares": {
            k: round(sum(p["label"] == k for p in baseline) / len(baseline), 4)
            for k in ("negative", "neutral", "positive")
        } if baseline else None,
        "stance_shares": {
            k: round(sum(p["stance"] == k for p in baseline) / len(baseline), 4)
            for k in ("support", "oppose", "neutral")
        } if baseline else None,
        "polarization": _polarization(list(opinions.values()), []),
    }]

    shifts = []
    for number, hour in data["rounds"].items():
        if number == 0:
            continue
        here = [i for i in own if i["round"] == number]
        authors = []
        for agent_id in sorted({i["agent_id"] for i in here}):
            mine = [i for i in here if i["agent_id"] == agent_id]
            score = fmean(i["score"] for i in mine)
            point = _point(number, score, fmean(i["stance_score"] for i in mine), len(mine))
            previous = trajectories[agent_id][-1]
            if (previous["label"], previous["stance"]) != (point["label"], point["stance"]):
                shifts.append({
                    "agent_id": agent_id,
                    "agent_name": agent_name(data, agent_id),
                    "from_round": previous["round"],
                    "to_round": number,
                    "from_label": previous["label"],
                    "to_label": point["label"],
                    "from_stance": previous["stance"],
                    "to_stance": point["stance"],
                    "from_static_prior": previous["round"] == 0,
                })
            trajectories[agent_id].append(point)
            opinions[agent_id] = point["stance_score"]
            spoken[agent_id] = point["sentiment"]
            authors.append(point)

        total = aggregate(here)
        rounds.append({
            "round": number,
            "source": "observed",
            "simulated_hour": hour,
            "n_items": total["n"],
            "active_agents": len({a["agent_id"] for a in data["actions"] if a["round"] == number}),
            "mean_sentiment": total["mean_score"],
            "label_shares": total["label_shares"],
            # Share of authoring agents, not of texts
            "stance_shares": {
                k: round(sum(p["stance"] == k for p in authors) / len(authors), 4)
                for k in ("support", "oppose", "neutral")
            } if authors else None,
            "polarization": _polarization(list(opinions.values()), list(spoken.values())),
        })

    return {
        "rounds": rounds,
        "agents": [
            {"agent_id": a, "agent_name": agent_name(data, a), "trajectory": trajectories[a]}
            for a in ids
        ],
        "shifts": shifts,
    }

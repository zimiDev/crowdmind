"""Structured uncertainty and limitations of a simulation's results."""

import numpy as np

from .sentiment import LEXICON, LEXICON_VERSION

DISCLAIMER = "Synthetic simulation \u2014 not a validated prediction of real-world opinion."
BOOTSTRAP_SEED = 12345
BOOTSTRAP_RESAMPLES = 1000
RECOMMENDED_RUNS = 5


def bootstrap_ci(values: list[float]) -> list[float] | None:
    """Percentile 95% CI of the mean; None below two values."""

    if len(values) < 2:
        return None
    sample = np.asarray(values, dtype=float)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    indices = rng.integers(0, len(sample), size=(BOOTSTRAP_RESAMPLES, len(sample)))
    low, high = np.percentile(sample[indices].mean(axis=1), [2.5, 97.5])
    return [round(float(low), 4), round(float(high), 4)]


def _fallbacks(data: dict) -> dict:
    agents = list(data["agents"].values())
    rule_agents = sum(a.get("generated_by") == "rule_fallback" for a in agents)
    listed = [str(x) for x in data["config"].get("fallbacks") or []]
    rule_profiles = 0
    for entry in listed:
        if entry.startswith("profiles:") and entry[9:].isdigit():
            rule_profiles = int(entry[9:])
    n = len(agents)
    return {
        "agent_configs_rule_based": rule_agents,
        "agent_config_share": round(rule_agents / n, 4) if n else None,
        "profiles_rule_based": rule_profiles,
        "profile_share": round(min(rule_profiles, n) / n, 4) if n else None,
        "config_parts": listed,
    }


def build(data: dict, items: list[dict], method: str = "lexicon") -> dict:
    own = [i for i in items if not i["seed"]]
    sample = {
        "agents": len(data["agents"]),
        "agents_with_text": len({i["agent_id"] for i in own}),
        "actions": len([a for a in data["actions"] if a["round"] > 0]),
        "agent_texts": len(own),
        "rounds": len([r for r in data["rounds"] if r > 0]),
    }
    intervals = [
        {
            "round": number,
            "n": len(scores),
            "mean": round(sum(scores) / len(scores), 4),
            "ci95": bootstrap_ci(scores),
        }
        for number in data["rounds"] if number > 0
        for scores in [[i["score"] for i in own if i["round"] == number]] if scores
    ]
    fallbacks = _fallbacks(data)
    caveats = (
        [
            f"lexicon scorer v{LEXICON_VERSION} ({len(LEXICON)} English words); accuracy unknown, "
            "not validated on this domain",
            "no sarcasm, irony or target detection; non-English text scores neutral",
        ] if method == "lexicon" else [
            "LLM classifier; accuracy unknown, not validated on this domain",
            "scores can differ between runs and models",
        ]
    )
    caveats.append("stance is a heuristic that mixes the configured prior with text sentiment"
                   if method == "lexicon" else "stance is the model's judgement of each text")

    warnings = []
    if sample["agent_texts"] < 30:
        warnings.append(f"very small sample: {sample['agent_texts']} agent-written texts")
    if sample["agents"] < 30:
        warnings.append(f"small population: {sample['agents']} agents")
    if fallbacks["agent_configs_rule_based"] or fallbacks["profiles_rule_based"] or fallbacks["config_parts"]:
        warnings.append("part of the configuration or profiles is rule-based fallback, not model-generated")

    return {
        "disclaimer": DISCLAIMER,
        "sample": sample,
        "fallbacks": fallbacks,
        "sentiment_method": {"method": method, "caveats": caveats},
        "confidence_intervals": {
            "description": "bootstrap 95% CI of mean text sentiment per round "
                           f"({BOOTSTRAP_RESAMPLES} resamples, fixed seed). It reflects spread between "
                           "texts in this run only, not run-to-run or real-world uncertainty; texts "
                           "are not independent.",
            "rounds": intervals,
        },
        "single_run": "These results come from one run. Run-to-run variance cannot be estimated; "
                      f"run at least {RECOMMENDED_RUNS} variants and compare before drawing conclusions.",
        "llm_nondeterminism": "Agent behaviour comes from LLM calls, which are not reproducible; a "
                              "random seed fixes only the runner's own sampling.",
        "warnings": warnings,
    }


def to_markdown(block: dict) -> str:
    sample, fallbacks = block["sample"], block["fallbacks"]
    lines = [
        "## Limitations",
        "",
        f"**{block['disclaimer']}**",
        "",
        f"- Sample: {sample['agents']} agents ({sample['agents_with_text']} wrote text), "
        f"{sample['actions']} actions, {sample['agent_texts']} agent-written texts, "
        f"{sample['rounds']} rounds.",
        f"- Rule-based fallbacks: {fallbacks['agent_configs_rule_based']} agent configs, "
        f"{fallbacks['profiles_rule_based']} profiles.",
        *[f"- Sentiment: {c}." for c in block["sentiment_method"]["caveats"]],
        f"- {block['single_run']}",
        f"- {block['llm_nondeterminism']}",
        *[f"- Warning: {w}." for w in block["warnings"]],
    ]
    return "\n".join(lines) + "\n"

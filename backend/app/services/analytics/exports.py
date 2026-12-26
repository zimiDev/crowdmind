"""CSV, JSON and zip exports, built in memory."""

import csv
import io
import json
import zipfile
from collections import Counter

from ..report_agent import ReportManager
from . import data as data_module
from .evolution import evolution
from .limitations import build, to_markdown
from .manifest import build as build_manifest
from .sentiment import aggregate, score_items

WHAT = ("actions", "posts", "agents", "rounds", "sentiment", "all")
_TABLES = WHAT[:-1]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value):
    """Neutralize spreadsheet formula injection; numbers stay numbers."""

    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


_COLUMNS = {
    "actions": ["platform", "round", "timestamp", "agent_id", "agent_name", "action_type",
                "action_args", "success", "duplicate_seed_record"],
    "posts": ["platform", "round", "agent_id", "agent_name", "action_type", "seed", "content"],
    "agents": ["agent_id", "agent_name", "entity_type", "stance_prior", "sentiment_bias",
               "influence_weight", "activity_level", "generated_by", "actions", "texts",
               "mean_score", "final_stance"],
    "rounds": ["round", "source", "simulated_hour", "active_agents", "actions", "n_items",
               "mean_sentiment", "share_support", "share_oppose", "share_neutral",
               "polarization_variance", "bimodality_coefficient"],
    "sentiment": ["platform", "round", "agent_id", "agent_name", "action_type", "seed", "score",
                  "label", "stance_score", "stance", "content"],
}


def _rows(data: dict, items: list[dict], what: str) -> list[dict]:
    if what == "actions":
        return data["raw_actions"]
    if what in ("posts", "sentiment"):
        return items
    series = evolution(data, items)
    if what == "rounds":
        counts = Counter(a["round"] for a in data["actions"])
        rows = []
        for entry in series["rounds"]:
            shares = entry["stance_shares"] or {}
            rows.append({
                **entry,
                "actions": counts[entry["round"]] if entry["round"] else 0,
                "share_support": shares.get("support"),
                "share_oppose": shares.get("oppose"),
                "share_neutral": shares.get("neutral"),
                "polarization_variance": entry["polarization"]["variance"],
                "bimodality_coefficient": entry["polarization"]["bimodality_coefficient"],
            })
        return rows
    rows = []
    for entry in series["agents"]:
        agent_id = entry["agent_id"]
        config = data["agents"].get(agent_id, {})
        mine = [i for i in items if i["agent_id"] == agent_id and not i["seed"]]
        rows.append({
            **{k: config.get(k) for k in ("entity_type", "sentiment_bias", "influence_weight",
                                          "activity_level", "generated_by")},
            "agent_id": agent_id,
            "agent_name": entry["agent_name"],
            "stance_prior": config.get("stance"),
            "actions": sum(a["agent_id"] == agent_id and a["round"] > 0 for a in data["actions"]),
            "texts": len(mine),
            "mean_score": aggregate(mine)["mean_score"],
            "final_stance": entry["trajectory"][-1]["stance"],
        })
    return rows


def to_csv(rows: list[dict], what: str) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    columns = _COLUMNS[what]
    writer.writerow(columns)
    for row in rows:
        writer.writerow([safe_cell(row.get(c)) for c in columns])
    return buffer.getvalue()


def _load(simulation_id: str):
    data = data_module.load(simulation_id)
    return data, score_items(data)


def csv_export(simulation_id: str, what: str) -> bytes:
    data, items = _load(simulation_id)
    return to_csv(_rows(data, items, what), what).encode("utf-8")


def json_export(simulation_id: str, what: str) -> dict:
    data, items = _load(simulation_id)
    tables = _TABLES if what == "all" else (what,)
    result = {"simulation_id": simulation_id}
    for table in tables:
        result[table] = [
            {c: row.get(c) for c in _COLUMNS[table]} for row in _rows(data, items, table)
        ]
    result["manifest"] = build_manifest(simulation_id)
    result["limitations"] = build(data, items)
    return result


def zip_export(simulation_id: str) -> bytes:
    data, items = _load(simulation_id)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for table in _TABLES:
            archive.writestr(f"{table}.csv", to_csv(_rows(data, items, table), table))
        archive.writestr(
            "manifest.json",
            json.dumps(build_manifest(simulation_id), ensure_ascii=False, indent=2),
        )
        archive.writestr("limitations.md", to_markdown(build(data, items)))
        report = ReportManager.get_report_by_simulation(simulation_id)
        if report and report.markdown_content:
            archive.writestr("report.md", report.markdown_content)
    return buffer.getvalue()

"""Where usage records are stored, and their aggregation."""

import json
import math
import os

from ...models.project import ProjectManager
from ...utils.ids import InvalidIdError, safe_id_path
from ...utils.usage import usage_scope

USAGE_FILE = "usage.jsonl"


def _directory(simulation_id=None, report_id=None, project_id=None) -> str | None:
    """The most specific directory named: report, then simulation, then project."""

    from ..report_agent import ReportManager
    from ..simulation_manager import SimulationManager

    try:
        if report_id:
            return safe_id_path(ReportManager.REPORTS_DIR, report_id)
        if simulation_id:
            return safe_id_path(SimulationManager.SIMULATION_DATA_DIR, simulation_id)
        if project_id:
            return safe_id_path(ProjectManager.PROJECTS_DIR, project_id)
    except InvalidIdError:
        pass
    return None


def track(stage: str, *, simulation_id=None, report_id=None, project_id=None):
    """Context manager recording the LLM/Zep calls made inside it."""

    directory = _directory(simulation_id, report_id, project_id)
    return usage_scope(stage, os.path.join(directory, USAGE_FILE) if directory else None)


def read_records(directory: str | None) -> list[dict]:
    if not directory:
        return []
    records = []
    try:
        with open(os.path.join(directory, USAGE_FILE), "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict):
                    records.append(entry)
    except OSError:
        pass
    return records


def _price(name: str) -> float | None:
    try:
        value = float(os.environ.get(name, "").strip())
    except ValueError:
        return None
    return value if math.isfinite(value) and value >= 0 else None


def prices() -> dict:
    return {
        "input_per_mtok": _price("LLM_PRICE_INPUT_PER_MTOK"),
        "output_per_mtok": _price("LLM_PRICE_OUTPUT_PER_MTOK"),
    }


def percentile(values: list[float], fraction: float) -> float | None:
    """Nearest-rank percentile."""

    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def _summarize(records: list[dict]) -> dict:
    llm = [r for r in records if r.get("kind") == "llm"]
    zep = [r for r in records if r.get("kind") == "zep"]

    def latency(items):
        values = [r["latency_ms"] for r in items if isinstance(r.get("latency_ms"), (int, float))]
        return {
            "p50_ms": percentile(values, 0.5),
            "p95_ms": percentile(values, 0.95),
            "total_ms": round(sum(values), 1),
        }

    prompt = sum(r.get("prompt_tokens") or 0 for r in llm)
    completion = sum(r.get("completion_tokens") or 0 for r in llm)
    missing = sum(
        r.get("ok", True)
        and (r.get("prompt_tokens") is None or r.get("completion_tokens") is None)
        for r in llm
    )
    price = prices()
    cost = None
    if None not in price.values():
        cost = round(
            prompt / 1e6 * price["input_per_mtok"]
            + completion / 1e6 * price["output_per_mtok"],
            6,
        )
    return {
        "llm": {
            "calls": len(llm),
            "failed_calls": sum(not r.get("ok", True) for r in llm),
            "calls_without_token_usage": missing,
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": prompt + completion,
            "cost": cost,
            "latency": latency(llm),
        },
        "zep": {
            "calls": len(zep),
            "failed_calls": sum(not r.get("ok", True) for r in zep),
            "latency": latency(zep),
        },
    }


def summarize(records: list[dict]) -> dict:
    stages = sorted({r.get("stage", "unknown") for r in records if r.get("kind") in ("llm", "zep")})
    return {
        "totals": _summarize(records),
        "by_stage": {s: _summarize([r for r in records if r.get("stage") == s]) for s in stages},
        "models": sorted({r["model"] for r in records if r.get("model")}),
        "price_per_mtok": prices(),
        "notes": [
            "cost is null unless LLM_PRICE_INPUT_PER_MTOK and LLM_PRICE_OUTPUT_PER_MTOK are set; "
            "it is an estimate that ignores caching discounts and calls without token usage",
            "records accumulate across restarts of a simulation",
            "only calls made since usage tracking was added are included",
        ],
    }


def agent_call_tracking(records: list[dict]) -> str:
    """Whether OASIS agent calls were instrumented: tracked, not_tracked or unknown."""

    markers = [r for r in records if r.get("kind") == "marker"]
    if not markers:
        return "unknown"
    return "tracked" if markers[-1].get("tracked") else "not_tracked"


def simulation_usage(simulation_id: str, project_id: str | None = None) -> dict:
    from ..report_agent import ReportManager

    records = read_records(_directory(simulation_id=simulation_id))
    agent_tracking = agent_call_tracking(records)
    reports = [
        report.report_id
        for report in ReportManager.list_reports(simulation_id=simulation_id, limit=1000)
    ]
    for report_id in reports:
        records += read_records(_directory(report_id=report_id))
    project = read_records(_directory(project_id=project_id)) if project_id else []
    return {
        "simulation_id": simulation_id,
        "report_ids": reports,
        "agent_llm_tracking": agent_tracking,
        **summarize(records),
        "project": {
            "project_id": project_id,
            "note": "ontology and graph build, shared by all simulations of the project; not in totals",
            **_summarize(project),
        },
    }


def report_usage(report_id: str) -> dict:
    return {"report_id": report_id, **summarize(read_records(_directory(report_id=report_id)))}

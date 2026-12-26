"""Analytics, comparison, fork, export, manifest and usage endpoints."""

import io
import threading
from collections import defaultdict

from flask import current_app, jsonify, request, send_file

from . import report_bp, simulation_bp
from ..services.analytics import compare as compare_module
from ..services.analytics import exports, fork as fork_module, manifest, report, usage
from ..services.report_agent import ReportManager
from ..services.simulation_manager import SimulationManager
from ..utils.errors import PublicError, internal_error_response
from ..utils.ids import is_valid_id
from ..utils.locale import t

_llm_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)


def _fail(message: str, status: int = 400):
    return jsonify(success=False, error=message), status


def _ok(data):
    return jsonify(success=True, data=data)


def _simulation(simulation_id: str):
    return SimulationManager().get_simulation(simulation_id)


def _not_found(simulation_id: str):
    return _fail(t("api.simulationNotFound", id=simulation_id), 404)


def _for_simulation(simulation_id: str, handler):
    try:
        state = _simulation(simulation_id)
        if not state:
            return _not_found(simulation_id)
        return handler(state)
    except PublicError as error:
        return _fail(str(error))
    except Exception:
        return internal_error_response()


@simulation_bp.route("/<simulation_id>/analytics", methods=["GET", "POST"])
def simulation_analytics(simulation_id: str):
    """GET ?method=lexicon computes; method=llm is computed by POST only (it spends quota)."""

    method = request.args.get("method", "lexicon")
    if method not in report.METHODS:
        return _fail("method must be lexicon or llm")

    def handle(_state):
        if method == "lexicon":
            return _ok(report.analytics(simulation_id))
        result = report.cached(simulation_id, method)
        if result is not None:
            return _ok(result)
        if request.method != "POST":
            return _fail("No llm analysis for the current data; POST to this URL to compute it", 409)
        lock = _llm_locks[simulation_id]
        if not lock.acquire(blocking=False):
            return _fail("This analysis is already running", 409)
        try:
            limits = current_app.extensions["rate_limits"]["expensive"]
            wait = limits.consume(request.remote_addr or "unknown") if limits else 0
            if wait:
                response, status = _fail("Too many requests; try again later", 429)
                response.headers["Retry-After"] = str(wait)
                return response, status
            with usage.track("sentiment", simulation_id=simulation_id):
                return _ok(report.analytics(simulation_id, method))
        finally:
            lock.release()

    return _for_simulation(simulation_id, handle)


@simulation_bp.route("/<simulation_id>/limitations", methods=["GET"])
def simulation_limitations(simulation_id: str):
    return _for_simulation(simulation_id, lambda _: _ok(report.limitations(simulation_id)))


@simulation_bp.route("/compare", methods=["GET"])
def compare_simulations():
    """?ids=sim_a,sim_b (2 to 5 simulations)."""

    ids = [i for i in request.args.get("ids", "").split(",") if i]
    low, high = compare_module.MIN_SIMULATIONS, compare_module.MAX_SIMULATIONS
    if not all(is_valid_id("simulation", i) for i in ids):
        return _fail("Invalid simulation id")
    if len(set(ids)) != len(ids) or not low <= len(ids) <= high:
        return _fail(f"ids must list {low} to {high} different simulations")
    try:
        for simulation_id in ids:
            if not _simulation(simulation_id):
                return _not_found(simulation_id)
        return _ok(compare_module.compare(ids))
    except Exception:
        return internal_error_response()


@simulation_bp.route("/<simulation_id>/fork", methods=["POST"])
def fork_simulation(simulation_id: str):
    """Body: any of max_rounds, platform, initial_posts, seed."""

    overrides = request.get_json(silent=True) or {}
    return _for_simulation(
        simulation_id, lambda _: _ok(fork_module.fork(simulation_id, overrides))
    )


@simulation_bp.route("/<simulation_id>/manifest", methods=["GET"])
def simulation_manifest(simulation_id: str):
    return _for_simulation(simulation_id, lambda _: _ok(manifest.build(simulation_id)))


@simulation_bp.route("/<simulation_id>/export", methods=["GET"])
def export_simulation(simulation_id: str):
    """?format=json|csv|zip&what=actions|posts|agents|rounds|sentiment|all"""

    fmt = request.args.get("format", "json")
    what = request.args.get("what", "all")
    if fmt not in ("json", "csv", "zip"):
        return _fail("format must be json, csv or zip")
    if what not in exports.WHAT:
        return _fail(f"what must be one of: {', '.join(exports.WHAT)}")
    if fmt == "csv" and what == "all":
        return _fail("csv holds one table; choose what=, or use format=zip")
    if fmt == "zip" and what != "all":
        return _fail("zip always contains everything; omit what")

    def handle(_state):
        if fmt == "json":
            return _ok(exports.json_export(simulation_id, what))
        if fmt == "csv":
            body, mimetype = exports.csv_export(simulation_id, what), "text/csv"
            name = f"{simulation_id}_{what}.csv"
        else:
            body, mimetype = exports.zip_export(simulation_id), "application/zip"
            name = f"{simulation_id}_export.zip"
        return send_file(io.BytesIO(body), mimetype=mimetype, as_attachment=True,
                         download_name=name)

    return _for_simulation(simulation_id, handle)


@simulation_bp.route("/<simulation_id>/usage", methods=["GET"])
def simulation_usage(simulation_id: str):
    return _for_simulation(
        simulation_id, lambda state: _ok(usage.simulation_usage(simulation_id, state.project_id))
    )


@report_bp.route("/<report_id>/usage", methods=["GET"])
def report_usage(report_id: str):
    try:
        if not ReportManager.get_report(report_id):
            return _fail(t("api.reportNotFound", id=report_id), 404)
        return _ok(usage.report_usage(report_id))
    except Exception:
        return internal_error_response()

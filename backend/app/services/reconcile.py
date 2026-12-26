"""Startup reconciliation of state left behind by a previous backend process.

Background work lives in threads and child processes of the backend, so after a
restart nothing that was "in progress" can still be. Runs once per data
directory per process, and only while holding its server lock, so a second
process (a shell, another worker) never ends a live server's simulations.
"""

import json
import os
from datetime import datetime

from ..models.project import ProjectManager, ProjectStatus
from ..models.task import TaskManager
from ..utils.atomic_write import write_json_atomic
from ..utils.logger import get_logger
from ..utils.process import is_simulation_process, terminate_orphan
from .report_agent import ReportManager, ReportStatus
from .simulation_manager import SimulationManager, SimulationStatus
from .simulation_runner import ACTIVE_RUNNER_STATUSES, SimulationRunner

logger = get_logger('socimorrow.reconcile')

RESTART_MESSAGE = "Backend restarted while this was running; start it again"

# data directory -> lock file handle, held for the life of the process
_locks: dict = {}


def _acquire(uploads_dir: str) -> bool:
    if uploads_dir in _locks:
        return False  # already reconciled by this process
    os.makedirs(uploads_dir, exist_ok=True)
    handle = open(os.path.join(uploads_dir, ".server.lock"), "a")
    try:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        pass  # Windows: no cross-process guard
    except OSError:
        handle.close()
        logger.warning("Another backend is using this data directory; not reconciling")
        return False
    _locks[uploads_dir] = handle
    return True


def reconcile_on_startup() -> None:
    uploads_dir = os.path.dirname(os.path.abspath(SimulationRunner.RUN_STATE_DIR))
    if not _acquire(uploads_dir):
        return
    for step in (_tasks, _simulations, _projects, _reports):
        try:
            step()
        except Exception:
            logger.exception("Startup reconciliation step failed: %s", step.__name__)


def _tasks() -> None:
    TaskManager().fail_interrupted_tasks()


def _simulations() -> None:
    root = SimulationRunner.RUN_STATE_DIR
    if not os.path.isdir(root):
        return
    for simulation_id in os.listdir(root):
        if os.path.isdir(os.path.join(root, simulation_id)):
            try:
                _simulation(simulation_id)
            except Exception:
                logger.exception("Could not reconcile simulation %s", simulation_id)


def _simulation(simulation_id: str) -> None:
    sim_dir = os.path.join(SimulationRunner.RUN_STATE_DIR, simulation_id)
    run_state = SimulationRunner.get_run_state(simulation_id)

    env_file = os.path.join(sim_dir, "env_status.json")
    env = {}
    if os.path.exists(env_file):
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                env = json.load(f)
        except (OSError, ValueError):
            env = {"status": "alive"}  # unreadable: rewrite it below

    # An orphaned simulation cannot be re-adopted: end it.
    terminated = False
    for pid in {getattr(run_state, "process_pid", None), env.get("pid")}:
        if is_simulation_process(pid, simulation_id):
            logger.warning("Terminating orphaned simulation %s (pid %s)", simulation_id, pid)
            terminated = terminate_orphan(pid) or terminated

    if env and env.get("status") != "stopped":
        write_json_atomic(env_file, {
            **env, "status": "stopped", "timestamp": datetime.now().isoformat()
        })

    if run_state and run_state.runner_status in ACTIVE_RUNNER_STATUSES:
        SimulationRunner.close_interrupted_run(run_state, terminated=terminated)

    manager = SimulationManager()
    state = manager.get_simulation(simulation_id)
    if state is None:
        return
    if state.status == SimulationStatus.PREPARING:
        complete = state.config_generated and all(
            os.path.exists(os.path.join(sim_dir, name))
            for name in ("simulation_config.json", "reddit_profiles.json", "twitter_profiles.csv")
        )
        state.status = SimulationStatus.READY if complete else SimulationStatus.FAILED
        state.error = None if complete else RESTART_MESSAGE
        manager._save_simulation_state(state)
    elif run_state is None and state.status in (
        SimulationStatus.RUNNING, SimulationStatus.STOPPING
    ):
        state.status = SimulationStatus.FAILED
        state.error = RESTART_MESSAGE
        manager._save_simulation_state(state)


def _projects() -> None:
    for project in ProjectManager.list_projects(limit=None):
        if project.status != ProjectStatus.GRAPH_BUILDING:
            continue
        if project.graph_id and project.zep_batch_id and project.zep_batch_operation_id:
            continue  # the Cloud batch survives; /build resumes it
        project.status = ProjectStatus.FAILED
        project.error = "Backend restarted during the graph build; build the graph again"
        ProjectManager.save_project(project)


def _reports() -> None:
    unfinished = {ReportStatus.PENDING, ReportStatus.PLANNING, ReportStatus.GENERATING}
    for report in ReportManager.list_reports(limit=10 ** 9):
        if report.status not in unfinished:
            continue
        report.status = ReportStatus.FAILED
        report.error = RESTART_MESSAGE
        ReportManager.save_report(report)
        ReportManager.update_progress(report.report_id, "failed", -1, RESTART_MESSAGE)

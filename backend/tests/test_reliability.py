"""Regression tests for lifecycle, persistence and recovery bugs.

Storage is redirected to a temporary directory by ``conftest.py``; simulation
processes and LLM calls are fakes.
"""

import asyncio
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import create_app
from app.api import graph as graph_api
from app.api import report as report_api
from app.api import simulation as simulation_api
from app.config import Config
from app.models.project import ProjectManager, ProjectStatus
from app.models.task import TaskManager, TaskStatus
from app.runtime import env_flag, is_reloader_parent
from app.services import reconcile
from app.services import simulation_runner as runner_module
from app.services.report_agent import Report, ReportManager, ReportStatus
from app.services.simulation_ipc import CommandType, SimulationIPCClient
from app.services.simulation_manager import SimulationManager, SimulationStatus
from app.services.simulation_runner import RunnerStatus, SimulationRunState, SimulationRunner
from app.utils.atomic_write import write_json_atomic
from app.utils.llm_retry import retry_delay
from app.utils.process import pid_alive

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from action_logger import PlatformActionLogger  # noqa: E402
from ipc_wait import idle_timeout_seconds, wait_for_commands  # noqa: E402

SIM = "sim_0123456789ab"
GRAPH = "socimorrow_0123456789abcdef"
DEAD_PID = 2 ** 22 + 12345  # above the default pid_max


@pytest.fixture(autouse=True)
def clean_runner(monkeypatch):
    for name in ("_run_states", "_processes", "_action_queues", "_monitor_threads",
                 "_stdout_files", "_stderr_files", "_graph_memory_enabled"):
        monkeypatch.setattr(SimulationRunner, name, {})
    monkeypatch.setattr(SimulationRunner, "_manual_stop_requests", set())
    simulation_api._preparing.clear()
    report_api._report_tasks.clear()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(Config, "ACCESS_USERNAME", "")
    monkeypatch.setattr(Config, "ACCESS_PASSWORD", "")
    monkeypatch.setattr(Config, "ZEP_API_KEY", "test-key")
    monkeypatch.setenv("RATE_LIMIT_EXPENSIVE", "1000/60")
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


class FakeProcess:
    def __init__(self, pid=DEAD_PID, returncode=None):
        self.pid, self.returncode = pid, returncode

    def poll(self):
        return self.returncode


@pytest.fixture
def terminated(monkeypatch):
    calls = []

    def terminate(_cls, process, simulation_id, timeout=10):
        calls.append(process)
        process.returncode = -15

    monkeypatch.setattr(SimulationRunner, "_terminate_process", classmethod(terminate))
    return calls


def sim_dir() -> Path:
    path = Path(SimulationRunner.RUN_STATE_DIR) / SIM
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_state(status, **kwargs):
    state = SimulationRunState(simulation_id=SIM, runner_status=status, **kwargs)
    sim_dir()
    SimulationRunner._save_run_state(state)
    return state


def save_simulation(status, project_id="proj_0123456789ab", **kwargs):
    manager = SimulationManager()
    state = manager.create_simulation(project_id, GRAPH)
    old = Path(manager._get_simulation_dir(state.simulation_id))
    state.simulation_id = SIM
    state.status = status
    for key, value in kwargs.items():
        setattr(state, key, value)
    manager._save_simulation_state(state)
    for item in old.iterdir():
        item.unlink()
    old.rmdir()
    return state


def write_log(platform, *events, tail=""):
    directory = sim_dir() / platform
    directory.mkdir(exist_ok=True)
    text = "".join(json.dumps(e) + "\n" for e in events) + tail
    (directory / "actions.jsonl").write_text(text, encoding="utf-8")


def write_config(**extra):
    config = {"time_config": {"total_simulation_hours": 10, "minutes_per_round": 60},
              "agent_configs": [], **extra}
    (sim_dir() / "simulation_config.json").write_text(json.dumps(config))


def write_prepared():
    write_config()
    (sim_dir() / "reddit_profiles.json").write_text("[]")
    (sim_dir() / "twitter_profiles.csv").write_text("user_id\n")


END = {"event_type": "simulation_end"}


# 1 + 11: completion, restart, partial platforms

def test_monitor_exits_after_completion_and_keeps_the_interview_process():
    process = FakeProcess()
    save_state(RunnerStatus.RUNNING, expected_platforms=["twitter"])
    write_log("twitter", END)
    SimulationRunner._processes[SIM] = process

    SimulationRunner._monitor_simulation(SIM)  # returns instead of looping forever

    assert SimulationRunner.get_run_state(SIM).runner_status == RunnerStatus.COMPLETED
    assert SimulationRunner._processes[SIM] is process


def test_monitor_stops_saving_once_replaced(monkeypatch):
    old, new = FakeProcess(), FakeProcess()
    save_state(RunnerStatus.RUNNING, expected_platforms=["twitter"])
    SimulationRunner._processes[SIM] = old

    def replace(_seconds):
        SimulationRunner._processes[SIM] = new
        save_state(RunnerStatus.STARTING)

    monkeypatch.setattr(runner_module.time, "sleep", replace)
    SimulationRunner._monitor_simulation(SIM)

    saved = json.loads((sim_dir() / "run_state.json").read_text())
    assert saved["runner_status"] == "starting"
    assert SimulationRunner._processes[SIM] is new


def test_restart_requires_force_and_ends_the_old_process(client, terminated, monkeypatch):
    save_simulation(SimulationStatus.COMPLETED, config_generated=True)
    write_prepared()
    save_state(RunnerStatus.COMPLETED)
    write_log("twitter", END)
    old = SimulationRunner._processes[SIM] = FakeProcess()

    response = client.post("/api/simulation/start", json={"simulation_id": SIM})
    assert response.status_code == 409 and response.json["has_results"] is True
    assert terminated == [] and (sim_dir() / "twitter" / "actions.jsonl").exists()

    monkeypatch.setattr(
        SimulationRunner, "start_simulation",
        classmethod(lambda _cls, **_kw: SimulationRunState(simulation_id=SIM)),
    )
    response = client.post("/api/simulation/start", json={"simulation_id": SIM, "force": True})
    assert response.status_code == 200 and response.json["data"]["force_restarted"]
    assert terminated == [old] and SIM not in SimulationRunner._processes
    assert not (sim_dir() / "twitter" / "actions.jsonl").exists()


@pytest.mark.parametrize("platforms,expected", [
    (["twitter", "reddit"], RunnerStatus.FAILED), (["twitter"], RunnerStatus.COMPLETED),
])
def test_completed_only_when_every_requested_platform_finished(platforms, expected):
    save_state(RunnerStatus.RUNNING, expected_platforms=platforms)
    write_log("twitter", END)
    SimulationRunner._processes[SIM] = FakeProcess(returncode=0)

    SimulationRunner._monitor_simulation(SIM)

    state = SimulationRunner.get_run_state(SIM)
    assert state.runner_status == expected
    if expected == RunnerStatus.FAILED:
        assert "reddit" in state.error


def test_idle_command_loop_closes(monkeypatch):
    class Handler:
        commands = [{"command_type": "interview"}]

        def poll_command(self):
            return self.commands[0] if self.commands else None

        async def process_commands(self):
            if self.commands:
                self.commands.pop()
            return True

    async def run():
        return await wait_for_commands(Handler(), asyncio.Event(), 0.05, poll_interval=0.01)

    assert asyncio.run(run()) == "idle"
    monkeypatch.delenv("SIMULATION_IDLE_TIMEOUT_MINUTES", raising=False)
    assert idle_timeout_seconds() == 1800
    monkeypatch.setenv("SIMULATION_IDLE_TIMEOUT_MINUTES", "1")
    assert idle_timeout_seconds() == 60


# 2: reports

def test_concurrent_report_generation_returns_the_running_task(client, monkeypatch):
    project = ProjectManager.create_project(name="p")
    project.graph_id, project.status = GRAPH, ProjectStatus.GRAPH_COMPLETED
    project.simulation_requirement = "r"
    ProjectManager.save_project(project)
    save_simulation(SimulationStatus.COMPLETED, project_id=project.project_id)
    save_state(RunnerStatus.COMPLETED, started_at="2026-02-01T00:00:00")
    # A report older than the latest run must not be reused
    ReportManager.save_report(Report(
        report_id="report_0123456789ab", simulation_id=SIM, graph_id=GRAPH,
        simulation_requirement="r", status=ReportStatus.COMPLETED,
        created_at="2026-01-01T00:00:00",
    ))
    monkeypatch.setattr(report_api.threading, "Thread",
                        lambda **_kw: SimpleNamespace(start=lambda: None))
    monkeypatch.setattr(report_api, "register_graph_reader", lambda *_a: None)

    first = client.post("/api/report/generate", json={"simulation_id": SIM})
    assert first.status_code == 200 and first.json["data"]["already_generated"] is False
    second = client.post(
        "/api/report/generate", json={"simulation_id": SIM, "force_regenerate": True}
    )
    assert second.status_code == 409
    assert second.json["task_id"] == first.json["data"]["task_id"]
    assert second.json["report_id"] == first.json["data"]["report_id"]


def test_report_by_simulation_is_the_latest():
    for report_id, created in (("report_00000000000b", "2026-03-01"),
                               ("report_00000000000a", "2026-01-01"),
                               ("report_00000000000c", "2026-02-01")):
        ReportManager.save_report(Report(
            report_id=report_id, simulation_id=SIM, graph_id=GRAPH,
            simulation_requirement="r", status=ReportStatus.COMPLETED, created_at=created,
        ))
    assert ReportManager.get_report_by_simulation(SIM).report_id == "report_00000000000b"


# 3: restart recovery

def test_startup_reconciliation_closes_interrupted_work():
    save_simulation(SimulationStatus.RUNNING)
    save_state(RunnerStatus.RUNNING, process_pid=DEAD_PID, twitter_running=True)
    (sim_dir() / "env_status.json").write_text('{"status": "alive"}')
    project = ProjectManager.create_project(name="p")
    project.status = ProjectStatus.GRAPH_BUILDING
    ProjectManager.save_project(project)
    ReportManager.save_report(Report(
        report_id="report_0123456789ab", simulation_id=SIM, graph_id=GRAPH,
        simulation_requirement="r", status=ReportStatus.GENERATING,
    ))
    tasks = TaskManager()
    task_id = tasks.create_task("t")
    tasks._tasks.clear()  # "restart"
    SimulationRunner._run_states.clear()

    reconcile.reconcile_on_startup()
    reconcile.reconcile_on_startup()  # idempotent

    state = SimulationRunner.get_run_state(SIM)
    assert state.runner_status == RunnerStatus.FAILED and not state.twitter_running
    assert state.error == "Backend restarted during the run"
    assert SimulationManager().get_simulation(SIM).status == SimulationStatus.FAILED
    assert json.loads((sim_dir() / "env_status.json").read_text())["status"] == "stopped"
    assert ProjectManager.get_project(project.project_id).status == ProjectStatus.FAILED
    assert ReportManager.get_report("report_0123456789ab").status == ReportStatus.FAILED
    assert tasks.get_task(task_id).status == TaskStatus.FAILED


@pytest.mark.parametrize("complete,expected", [
    (True, SimulationStatus.READY), (False, SimulationStatus.FAILED),
])
def test_startup_reconciliation_of_preparation(complete, expected):
    save_simulation(SimulationStatus.PREPARING, config_generated=complete)
    if complete:
        write_prepared()
    reconcile.reconcile_on_startup()
    assert SimulationManager().get_simulation(SIM).status == expected


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX process groups")
def test_startup_reconciliation_terminates_a_verified_orphan(tmp_path):
    script = tmp_path / "run_parallel_simulation.py"
    script.write_text("import time\ntime.sleep(60)\n")
    orphan = subprocess.Popen([sys.executable, str(script), "--config", SIM],
                              start_new_session=True)
    bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        time.sleep(0.2)
        save_state(RunnerStatus.RUNNING, process_pid=orphan.pid)
        reconcile.reconcile_on_startup()
        assert orphan.wait(timeout=5) is not None
        assert SimulationRunner.get_run_state(SIM).runner_status == RunnerStatus.STOPPED

        # A recycled PID belonging to something else is never signalled
        SimulationRunner._run_states.clear()
        save_state(RunnerStatus.RUNNING, process_pid=bystander.pid)
        reconcile._locks.clear()
        reconcile.reconcile_on_startup()
        assert bystander.poll() is None
    finally:
        for process in (orphan, bystander):
            process.kill()
            process.wait()


def test_dead_process_does_not_block_reports_forever():
    save_state(RunnerStatus.RUNNING, process_pid=DEAD_PID)
    assert SimulationRunner.reconcile_stale(SIM).runner_status == RunnerStatus.FAILED


# 4 + 6: starting

@pytest.fixture
def startable(monkeypatch):
    write_config()
    monkeypatch.setattr(runner_module.threading, "Thread",
                        lambda **_kw: SimpleNamespace(start=lambda: None, is_alive=lambda: False))


@pytest.mark.parametrize("platform,flags", [
    ("twitter", ["--twitter-only"]), ("reddit", ["--reddit-only"]), ("parallel", []),
])
def test_single_platforms_use_the_logging_script(startable, monkeypatch, platform, flags):
    commands = []
    monkeypatch.setattr(runner_module.subprocess, "Popen",
                        lambda cmd, **_kw: commands.append(cmd) or FakeProcess())
    state = SimulationRunner.start_simulation(SIM, platform=platform)
    assert commands[0][1].endswith("run_parallel_simulation.py")
    assert Path(commands[0][1]).is_file()
    assert [a for a in commands[0] if a.endswith("-only")] == flags
    assert state.expected_platforms == (
        ["twitter", "reddit"] if platform == "parallel" else [platform]
    )


def test_stop_before_launch_prevents_the_process(startable, monkeypatch):
    launched = []
    monkeypatch.setattr(runner_module.subprocess, "Popen",
                        lambda *_a, **_kw: launched.append(1) or FakeProcess())
    monkeypatch.setattr(runner_module.ZepGraphMemoryManager, "create_updater",
                        classmethod(lambda _cls, sid, _gid: SimulationRunner.stop_simulation(sid)))
    state = SimulationRunner.start_simulation(SIM, enable_graph_memory_update=True, graph_id=GRAPH)
    assert launched == [] and state.runner_status == RunnerStatus.STOPPED


def test_stop_during_launch_terminates_the_process(startable, monkeypatch, terminated):
    def popen(*_a, **_kw):
        SimulationRunner.stop_simulation(SIM)
        return FakeProcess()

    monkeypatch.setattr(runner_module.subprocess, "Popen", popen)
    state = SimulationRunner.start_simulation(SIM)
    assert state.runner_status == RunnerStatus.STOPPED
    assert len(terminated) == 1 and SIM not in SimulationRunner._processes


# 5: persistence

def test_atomic_write_keeps_the_old_file_on_failure(tmp_path, monkeypatch):
    target = tmp_path / "state.json"
    write_json_atomic(str(target), {"v": 1})
    monkeypatch.setattr("os.replace", lambda *_a: (_ for _ in ()).throw(OSError("disk")))
    with pytest.raises(OSError):
        write_json_atomic(str(target), {"v": 2})
    assert json.loads(target.read_text()) == {"v": 1}
    assert list(tmp_path.iterdir()) == [target]


def test_corrupt_state_files_are_treated_as_missing(client):
    (sim_dir() / "state.json").write_text('{"status": "rea')
    (sim_dir() / "run_state.json").write_text("{")
    assert client.get(f"/api/simulation/{SIM}").status_code == 404
    assert client.get(f"/api/simulation/{SIM}/run-status").json["data"]["runner_status"] == "idle"


# 7: concurrent prepare

def test_second_prepare_is_rejected(client):
    save_simulation(SimulationStatus.PREPARING)
    simulation_api._preparing[SIM] = "task-1"
    response = client.post(
        "/api/simulation/prepare", json={"simulation_id": SIM, "force_regenerate": True}
    )
    assert response.status_code == 409 and response.json["task_id"] == "task-1"
    assert client.post("/api/simulation/start", json={"simulation_id": SIM}).status_code == 409
    assert client.delete(f"/api/simulation/{SIM}").status_code == 409


def test_no_forced_prepare_while_running_and_claim_is_released(client):
    save_simulation(SimulationStatus.RUNNING)
    save_state(RunnerStatus.RUNNING)
    response = client.post(
        "/api/simulation/prepare", json={"simulation_id": SIM, "force_regenerate": True}
    )
    assert response.status_code == 409
    assert simulation_api._preparing == {}


# 8: tasks

def test_tasks_survive_a_restart_as_failed(client):
    tasks = TaskManager()
    done, running = tasks.create_task("t"), tasks.create_task("t")
    tasks.complete_task(done, {"ok": True})
    tasks._tasks.clear()
    assert client.get(f"/api/graph/task/{done}").json["data"]["result"] == {"ok": True}
    lost = client.get(f"/api/graph/task/{running}").json["data"]
    assert lost["status"] == "failed" and "restarted" in lost["error"]
    unknown = client.get("/api/graph/task/0b0e9f7e-1111-2222-3333-444455556666")
    assert unknown.status_code == 404 and unknown.json["error_code"] == "task_lost"


# 9: bad input

@pytest.mark.parametrize("path", [
    "/api/simulation/create", "/api/simulation/start", "/api/simulation/stop",
    "/api/simulation/prepare/status", "/api/report/chat", "/api/graph/build",
])
def test_non_object_bodies_are_400(client, path):
    for kwargs in (
        {"data": "x=1", "content_type": "application/x-www-form-urlencoded"},
        {"data": "{broken", "content_type": "application/json"},
        {"data": "null", "content_type": "application/json"},
        {"json": [1]},
    ):
        assert client.post(path, **kwargs).status_code == 400, kwargs


@pytest.mark.parametrize("path", ["/api/simulation/create", "/api/report/generate"])
def test_empty_bodies_are_400(client, path):
    assert client.post(path, content_type="application/json").status_code == 400
    assert client.post(path).status_code == 400


@pytest.mark.parametrize("path,body", [
    ("/api/simulation/create", {"enable_twitter": "false"}),
    ("/api/simulation/prepare", {"force_regenerate": 1}),
    ("/api/simulation/interview", {"agent_id": "1", "prompt": "q"}),
    ("/api/simulation/interview", {"agent_id": 1, "prompt": 5}),
    ("/api/simulation/interview/batch", {"interviews": ["x"]}),
])
def test_wrong_types_are_400(client, path, body):
    assert client.post(path, json=body).status_code == 400


def test_stopping_an_unknown_simulation_is_404(client):
    assert client.post("/api/simulation/stop", json={"simulation_id": SIM}).status_code == 404


# 10: LLM

def test_retry_delay_honors_retry_after_and_backs_off():
    def error(status, headers=None):
        return SimpleNamespace(
            status_code=status, response=SimpleNamespace(headers=headers or {})
        )

    assert retry_delay(error(429, {"retry-after": "7"}), 0) == 7
    assert retry_delay(error(429, {"retry-after": "9999"}), 0) == 60
    assert retry_delay(error(503), 2) == 20
    assert retry_delay(ValueError(), 1) == 2


def test_generation_clients_do_not_stack_retries_and_mark_fallbacks(monkeypatch):
    from app.services import oasis_profile_generator as profiles
    from app.services.simulation_config_generator import SimulationConfigGenerator

    monkeypatch.setattr(Config, "ZEP_API_KEY", None)
    generator = profiles.OasisProfileGenerator(api_key="k")
    config = SimulationConfigGenerator(api_key="k")
    assert generator.client.max_retries == 0 == config.client.max_retries

    requests = []

    def unavailable(_client, **kwargs):
        requests.append(kwargs)
        raise RuntimeError("down")

    monkeypatch.setattr(profiles, "create_chat_completion", unavailable)
    monkeypatch.setattr(profiles.time, "sleep", lambda _s: None)
    data = generator._generate_profile_with_llm("A", "student", "s", {}, "")
    assert data["generated_by"] == "rule_fallback"
    assert len(requests) == 3
    assert requests[0]["max_tokens"] == Config.LLM_MAX_OUTPUT_TOKENS
    profile = profiles.OasisAgentProfile(
        user_id=0, user_name="a", name="A", bio="b", persona="p", generated_by="rule_fallback"
    )
    assert profile.to_reddit_format()["generated_by"] == "rule_fallback"


# 12 + 13: action logs

def test_partial_last_line_is_read_again():
    state = SimulationRunState(simulation_id=SIM)
    write_log("twitter", {"round": 1, "agent_id": 1}, tail='{"round": 2, "agent_')
    path = sim_dir() / "twitter" / "actions.jsonl"
    position = SimulationRunner._read_action_log(str(path), 0, state, "twitter")
    assert state.twitter_actions_count == 1
    with path.open("a") as f:
        f.write('id": 2, "agent_name": "é"}\n')
    SimulationRunner._read_action_log(str(path), position, state, "twitter")
    assert state.twitter_actions_count == 2 and state.current_round == 2


def test_round_log_carries_simulated_hours(tmp_path):
    logger = PlatformActionLogger("twitter", str(tmp_path))
    logger.log_simulation_start({}, 10)
    logger.log_round_end(3, 1, 3)
    state = SimulationRunState(simulation_id=SIM)
    SimulationRunner._read_action_log(logger.log_path, 0, state, "twitter")
    assert state.simulated_hours == 3
    first = json.loads(Path(logger.log_path).read_text().splitlines()[0])
    assert first["total_rounds"] == 10


# 14: IPC

def test_ipc_timeout_leaves_no_files(tmp_path):
    client = SimulationIPCClient(str(tmp_path))
    with pytest.raises(TimeoutError):
        client.send_command(CommandType.INTERVIEW, {}, timeout=0.05, poll_interval=0.01)
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_env_is_not_alive_when_its_process_is_gone(tmp_path):
    status = tmp_path / "env_status.json"
    client = SimulationIPCClient(str(tmp_path))
    status.write_text(json.dumps({"status": "alive", "pid": DEAD_PID}))
    assert client.check_env_alive() is False and not pid_alive(DEAD_PID)
    status.write_text(json.dumps({"status": "alive", "pid": __import__("os").getpid()}))
    assert client.check_env_alive() is True


# 15: reloader

def test_reloader_is_opt_in(monkeypatch):
    monkeypatch.delenv("WERKZEUG_RUN_MAIN", raising=False)
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.delenv("FLASK_USE_RELOADER", raising=False)
    assert env_flag("FLASK_DEBUG") and not is_reloader_parent()
    monkeypatch.setenv("FLASK_USE_RELOADER", "true")
    assert is_reloader_parent()
    monkeypatch.setenv("WERKZEUG_RUN_MAIN", "true")
    assert not is_reloader_parent()


# 17: deletion

def test_delete_simulation_removes_only_that_directory(client, terminated):
    save_simulation(SimulationStatus.COMPLETED)
    save_state(RunnerStatus.RUNNING)
    assert client.delete(f"/api/simulation/{SIM}").status_code == 409

    SimulationRunner._run_states.clear()
    save_state(RunnerStatus.COMPLETED)
    process = SimulationRunner._processes[SIM] = FakeProcess()
    other = Path(SimulationRunner.RUN_STATE_DIR) / "sim_ffffffffffff"
    other.mkdir()
    assert client.delete(f"/api/simulation/{SIM}").status_code == 200
    assert terminated == [process] and other.is_dir()
    assert not (Path(SimulationRunner.RUN_STATE_DIR) / SIM).exists()
    assert client.delete(f"/api/simulation/{SIM}").status_code == 404
    assert client.delete("/api/simulation/..").status_code in (400, 404, 405)


def test_project_delete_removes_its_simulations(client, monkeypatch):
    monkeypatch.setattr(graph_api, "_delete_cloud_graph_if_present", lambda _g: None)
    project = ProjectManager.create_project(name="p")
    save_simulation(SimulationStatus.COMPLETED, project_id=project.project_id)
    save_state(RunnerStatus.RUNNING)
    assert client.delete(f"/api/graph/project/{project.project_id}").status_code == 409
    assert ProjectManager.get_project(project.project_id)

    SimulationRunner._run_states.clear()
    save_state(RunnerStatus.COMPLETED)
    assert client.delete(f"/api/graph/project/{project.project_id}").status_code == 200
    assert not (Path(SimulationRunner.RUN_STATE_DIR) / SIM).exists()

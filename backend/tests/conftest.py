"""Keep every test away from the real uploads directory.

``create_app`` reconciles persisted run, task and report state at startup, so the
storage roots must point at a temporary directory before any test builds an app.
"""

import pytest

from app.config import Config
from app.models.project import ProjectManager
from app.models.task import TaskManager
from app.services.report_agent import ReportManager
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import SimulationRunner


@pytest.fixture(autouse=True)
def isolated_uploads(tmp_path_factory, monkeypatch):
    uploads = tmp_path_factory.mktemp("isolated-uploads")
    simulations = str(uploads / "simulations")
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(uploads))
    monkeypatch.setattr(Config, "OASIS_SIMULATION_DATA_DIR", simulations)
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(uploads / "projects"))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(uploads / "reports"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", simulations)
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", simulations)
    monkeypatch.setattr(TaskManager, "TASKS_DIR", str(uploads / "tasks"), raising=False)
    TaskManager()._tasks.clear()
    return uploads

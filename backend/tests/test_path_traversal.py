"""Regression tests for the v0.1.2 hotfix: identifiers must not escape uploads/."""
import pytest

from app import create_app
from app.config import Config
from app.models.project import ProjectManager
from app.services.report_agent import ReportManager
from app.services.simulation_manager import SimulationManager
from app.services.simulation_runner import SimulationRunner
from app.utils.ids import InvalidIdError, safe_id_path

BAD = ["..", ".", "../x", "../../etc", "a/b", "a\\b", ""]


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    root = tmp_path / "uploads"
    for sub in ("projects", "reports", "simulations"):
        (root / sub).mkdir(parents=True)
    (root / "keep.txt").write_text("keep")
    (root / "reports" / "keep.txt").write_text("keep")
    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(root / "projects"))
    monkeypatch.setattr(ReportManager, "REPORTS_DIR", str(root / "reports"))
    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", str(root / "simulations"))
    monkeypatch.setattr(SimulationRunner, "RUN_STATE_DIR", str(root / "simulations"))
    return root


@pytest.fixture
def client(uploads, monkeypatch):
    monkeypatch.setattr(Config, "ACCESS_USERNAME", "")
    monkeypatch.setattr(Config, "ACCESS_PASSWORD", "")
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


@pytest.mark.parametrize("bad", BAD)
def test_safe_id_path_rejects_traversal(tmp_path, bad):
    with pytest.raises(InvalidIdError):
        safe_id_path(str(tmp_path), bad)


def _refused(call):
    """A traversal id must either raise InvalidIdError or be refused without effect."""
    try:
        result = call()
    except InvalidIdError:
        return True
    return result in (False, None)


@pytest.mark.parametrize("bad", ["..", ".", "../x"])
def test_services_refuse_traversal(uploads, bad):
    assert _refused(lambda: ReportManager.delete_report(bad))
    assert _refused(lambda: ProjectManager.delete_project(bad))
    with pytest.raises(InvalidIdError):
        SimulationManager()._get_simulation_dir(bad)
    assert (uploads / "keep.txt").exists()
    assert (uploads / "reports" / "keep.txt").exists()


def test_delete_report_dotdot_does_not_remove_uploads(client, uploads):
    for path in ("/api/report/..", "/api/report/%2E%2E", "/api/report/."):
        response = client.delete(path)
        assert response.status_code in (400, 404, 405), path
    assert (uploads / "keep.txt").read_text() == "keep"
    assert (uploads / "reports" / "keep.txt").read_text() == "keep"


def test_body_and_query_ids_are_validated(client, uploads):
    assert client.post("/api/simulation/start", json={"simulation_id": "../../x"}).status_code == 400
    assert client.post("/api/simulation/prepare", json={"simulation_id": ".."}).status_code == 400
    assert client.post("/api/report/generate", json={"simulation_id": "a/b"}).status_code == 400
    assert client.get("/api/report/list?simulation_id=../x").status_code == 400
    assert not (uploads.parent / "x").exists()
    assert (uploads / "keep.txt").exists()

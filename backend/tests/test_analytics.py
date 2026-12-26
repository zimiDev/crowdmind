"""Analytics, comparison, fork, export, manifest, usage and limitations.

Everything is synthetic and lives in the temporary storage set up by
``conftest.py``; no LLM or Zep call is made.
"""

import csv
import io
import json
import os
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from app import create_app
from app.config import Config
from app.services.analytics import data as data_module
from app.services.analytics import exports, limitations, manifest, sentiment, usage
from app.services.analytics.evolution import bimodality_coefficient, evolution
from app.services.report_agent import ReportAgent, ReportManager, ReportStatus
from app.services.simulation_manager import SimulationManager, SimulationStatus
from app.services.simulation_runner import SimulationRunner
from app.utils import usage as usage_core
from app.utils.llm_client import LLMResponseError

SIM = "sim_0123456789ab"
OTHER = "sim_ba9876543210"
SEED_POST = "The city will raise bus fares next month."


def agent(agent_id, name, stance, bias, **extra):
    return {
        "agent_id": agent_id, "entity_name": name, "entity_type": "Person", "stance": stance,
        "sentiment_bias": bias, "influence_weight": 1.0, "activity_level": 0.5,
        "active_hours": [8, 9], "generated_by": "llm", **extra,
    }


def write_jsonl(path: Path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")


def action(round_number, agent_id, name, action_type, **args):
    return {"round": round_number, "timestamp": "2026-01-01T00:00:00", "agent_id": agent_id,
            "agent_name": name, "action_type": action_type, "action_args": args,
            "result": None, "success": True}


def make_simulation(simulation_id=SIM, **config_overrides):
    manager = SimulationManager()
    state = manager._load_simulation_state(simulation_id)
    from app.services.simulation_manager import SimulationState

    state = SimulationState(
        simulation_id=simulation_id, project_id="proj_0123456789ab",
        graph_id="socimorrow_0123456789abcdef", status=SimulationStatus.READY,
        config_generated=True, profiles_generated=True,
    )
    manager._save_simulation_state(state)
    sim_dir = Path(manager._get_simulation_dir(simulation_id))
    config = {
        "simulation_id": simulation_id,
        "simulation_requirement": "Bus fares rise",
        "time_config": {"total_simulation_hours": 4, "minutes_per_round": 60},
        "agent_configs": [
            agent(0, "Ana", "supportive", 0.6),
            agent(1, "Ben", "opposing", -0.6),
            agent(2, "Cleo", "neutral", 0.0, generated_by="rule_fallback"),
            agent(3, "Dev", "observer", 0.0),
        ],
        "event_config": {"initial_posts": [
            {"content": SEED_POST, "poster_agent_id": 0, "poster_type": "Person"}]},
        "llm_model": "test-model",
        "llm_base_url": "https://user:hunter2@llm.example.test:8443/v1?key=abc",
        "fallbacks": ["profiles:1"],
        **config_overrides,
    }
    (sim_dir / "simulation_config.json").write_text(json.dumps(config), encoding="utf-8")
    (sim_dir / "twitter_profiles.csv").write_text("user_id,name\n0,Ana\n", encoding="utf-8")
    (sim_dir / "reddit_profiles.json").write_text("[]", encoding="utf-8")
    write_jsonl(sim_dir / "twitter" / "actions.jsonl", [
        {"event_type": "simulation_start", "timestamp": "x"},
        {"event_type": "round_start", "round": 0, "simulated_hour": 0},
        action(0, 0, "Ana", "CREATE_POST", content=SEED_POST),
        {"event_type": "round_start", "round": 1, "simulated_hour": 8},
        # the runner re-logs the seed post when it first reads the database
        action(1, 0, "Ana", "CREATE_POST", content=SEED_POST),
        action(1, 0, "Ana", "CREATE_POST", content="This is a great and fair plan."),
        action(1, 1, "Ben", "CREATE_POST", content="This is a terrible, unfair hike."),
        action(1, 3, "Dev", "LIKE_POST", post_id=1, post_author_name="Ben"),
        {"event_type": "round_start", "round": 2, "simulated_hour": 9},
        action(2, 1, "Ben", "CREATE_COMMENT", content="Actually I welcome the excellent new buses."),
        action(2, 2, "Cleo", "QUOTE_POST", quote_content='=HYPERLINK("http://x") worried'),
        {"event_type": "round_end", "round": 2, "actions_count": 2},
    ])
    with open(sim_dir / "twitter" / "actions.jsonl", "a", encoding="utf-8") as f:
        f.write('{"half written')
    return sim_dir


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(Config, "ACCESS_USERNAME", "")
    monkeypatch.setattr(Config, "ACCESS_PASSWORD", "")
    monkeypatch.setenv("RATE_LIMIT_EXPENSIVE", "1000/60")
    monkeypatch.delenv("LLM_PRICE_INPUT_PER_MTOK", raising=False)
    monkeypatch.delenv("LLM_PRICE_OUTPUT_PER_MTOK", raising=False)
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def get(client, url):
    response = client.get(url)
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()["data"]


# --- sentiment ---------------------------------------------------------------


def test_lexicon_polarity_negation_and_intensifiers():
    score = sentiment.score_text
    assert score("This is good") > 0 > score("This is bad")
    assert score("The meeting is on Tuesday") == 0
    assert score("This is not good") < 0 < score("This is not bad")
    assert score("It isn't good") < 0
    assert score("This is very good") > score("This is good") > score("This is slightly good") > 0
    assert score("This is extremely bad") < score("This is bad")
    # negation stops at the end of the clause
    assert score("Not today, good plan") > 0
    assert -1 <= score("terrible awful worst disaster hate " * 20) < -0.9
    assert [sentiment.label_for(v) for v in (0.5, 0.0, -0.5)] == ["positive", "neutral", "negative"]


def test_stance_heuristic_leans_on_the_prior():
    supportive, opposing = {"stance": "supportive"}, {"stance": "opposing"}
    assert sentiment.stance_for(sentiment.stance_score(supportive, 0.0)) == "support"
    assert sentiment.stance_for(sentiment.stance_score(opposing, 0.0)) == "oppose"
    assert sentiment.stance_for(sentiment.stance_score(supportive, -0.8)) == "neutral"
    assert sentiment.stance_for(sentiment.stance_score({}, 0.2)) == "neutral"


class FakeJSONClient:
    def __init__(self, reply=None):
        self.reply, self.calls = reply, []

    def chat_json(self, messages, **_):
        items = json.loads(messages[1]["content"])["items"]
        self.calls.append(len(items))
        return self.reply or {"results": [
            {"id": i["id"], "score": 0.5, "stance": "support"} for i in items]}


def test_llm_classifier_batches_and_validates_strictly():
    fake = FakeJSONClient()
    assert sentiment.classify_llm(["a"] * 25, "s", fake) == [(0.5, "support")] * 25
    assert fake.calls == [20, 5]
    for reply in (
        {"results": []},
        {"results": [{"id": 0, "score": 2, "stance": "support"}]},
        {"results": [{"id": 0, "score": 0, "stance": "maybe"}]},
        {"results": [{"id": 0, "score": 0, "stance": "neutral", "extra": 1}]},
    ):
        with pytest.raises(LLMResponseError):
            sentiment.classify_llm(["a"], "s", FakeJSONClient(reply))


# --- loading and evolution ---------------------------------------------------


def test_loader_drops_relogged_seed_posts_and_bad_lines():
    make_simulation()
    data = data_module.load(SIM)
    assert len(data["raw_actions"]) == 7
    assert sum(a["duplicate_seed_record"] for a in data["raw_actions"]) == 1
    assert len(data["actions"]) == 6


def test_evolution_baseline_rounds_polarization_and_shifts():
    make_simulation()
    data = data_module.load(SIM)
    result = evolution(data, sentiment.score_items(data))
    baseline, first, second = result["rounds"]
    assert baseline["source"] == "static_priors"
    assert baseline["stance_shares"] == {"support": 0.25, "oppose": 0.25, "neutral": 0.5}
    assert baseline["mean_sentiment"] == 0
    assert first["n_items"] == 2 and first["active_agents"] == 3
    assert first["stance_shares"] == {"support": 0.5, "oppose": 0.5, "neutral": 0.0}
    assert second["polarization"]["variance"] < first["polarization"]["variance"]
    ben = [s for s in result["shifts"] if s["agent_id"] == 1 and s["to_round"] == 2]
    assert ben[0]["from_label"] == "negative" and ben[0]["to_label"] == "positive"
    assert ben[0]["from_stance"] == "oppose" and ben[0]["to_stance"] != "oppose"
    trajectory = next(a for a in result["agents"] if a["agent_id"] == 3)["trajectory"]
    assert [p["round"] for p in trajectory] == [0]  # liked only: opinion carries forward


def test_bimodality_coefficient():
    assert bimodality_coefficient([1, 2]) is None
    assert bimodality_coefficient([1, 1, 1, 1]) is None
    two_camps = bimodality_coefficient([-1, -0.9, -1, 1, 0.9, 1] * 5)
    one_camp = bimodality_coefficient([-1, -0.1, 0, 0, 0.1, 1] * 5)
    assert two_camps > 5 / 9 > one_camp


def test_bootstrap_ci_is_deterministic():
    values = [0.1, -0.4, 0.5, 0.9, -0.2]
    interval = limitations.bootstrap_ci(values)
    assert interval == limitations.bootstrap_ci(values)
    assert interval[0] <= sum(values) / len(values) <= interval[1]
    assert limitations.bootstrap_ci([0.3]) is None


# --- API ---------------------------------------------------------------------


def test_analytics_endpoint_and_cache(client):
    sim_dir = make_simulation()
    result = get(client, f"/api/simulation/{SIM}/analytics?method=lexicon")
    assert result["distribution"]["overall"]["n"] == 4
    assert result["distribution"]["seed_posts"]["n"] == 1
    assert set(result["distribution"]["by_stance_prior"]) == {"supportive", "opposing", "neutral"}
    assert result["distribution"]["by_platform"]["twitter"]["n"] == 4
    assert result["limitations"]["disclaimer"].startswith("Synthetic simulation")
    cache = sim_dir / "analytics_cache_lexicon.json"
    before = cache.stat().st_mtime_ns
    assert get(client, f"/api/simulation/{SIM}/analytics") == result
    assert cache.stat().st_mtime_ns == before

    with open(sim_dir / "twitter" / "actions.jsonl", "a", encoding="utf-8") as f:
        f.write("\n" + json.dumps(action(3, 0, "Ana", "CREATE_POST", content="good")) + "\n")
    assert get(client, f"/api/simulation/{SIM}/analytics")["distribution"]["overall"]["n"] == 5


def test_llm_method_is_computed_by_post_only(client, monkeypatch):
    make_simulation()
    url = f"/api/simulation/{SIM}/analytics?method=llm"
    assert client.get(url).status_code == 409
    real = sentiment.classify_llm
    monkeypatch.setattr(
        sentiment, "classify_llm",
        lambda texts, scenario: real(texts, scenario, FakeJSONClient()),
    )
    assert client.post(url, headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.post(url).status_code == 200
    assert get(client, url)["distribution"]["overall"]["stances"]["support"] == 4


def test_bad_requests(client):
    make_simulation()
    base = f"/api/simulation/{SIM}"
    assert client.get(f"{base}/analytics?method=magic").status_code == 400
    assert client.get("/api/simulation/sim_nope/analytics").status_code == 400
    assert client.get(f"/api/simulation/{OTHER}/analytics").status_code == 404
    assert client.get(f"{base}/export?format=csv").status_code == 400
    assert client.get(f"{base}/export?format=xml").status_code == 400
    assert client.get(f"{base}/export?what=secrets").status_code == 400
    assert client.get(f"/api/simulation/compare?ids={SIM}").status_code == 400
    assert client.get(f"/api/simulation/compare?ids={SIM},{SIM}").status_code == 400
    assert client.get(f"/api/simulation/compare?ids={SIM},../x").status_code == 400
    assert client.get(f"/api/simulation/compare?ids={SIM},{OTHER}").status_code == 404
    assert get(client, f"{base}/limitations")["sample"] == {
        "agents": 4, "agents_with_text": 3, "actions": 5, "agent_texts": 4, "rounds": 2}


def test_compare_and_config_diff(client):
    make_simulation()
    other = make_simulation(OTHER, llm_model="other-model", max_rounds=2)
    write_jsonl(other / "twitter" / "actions.jsonl", [
        action(1, 0, "Ana", "CREATE_POST", content="awful")])
    result = get(client, f"/api/simulation/compare?ids={SIM},{OTHER}")
    first, second = result["simulations"]
    assert first["total_actions"] == 5 and second["total_actions"] == 1
    assert first["actions_per_round"] == [{"round": 1, "actions": 3}, {"round": 2, "actions": 2}]
    assert first["engagement"]["total"] == 3
    assert first["top_agents"][0]["agent_name"] == "Ben"
    assert first["top_agents"][0]["reactions_received"] == 1
    diff = {d["parameter"]: d for d in result["config_diff"]}
    assert diff["model"]["values"] == {SIM: "test-model", OTHER: "other-model"}
    assert diff["rounds"]["values"] == {SIM: 4, OTHER: 2}
    assert "agents" not in diff and "population" not in diff


def test_fork_copies_population_and_applies_overrides(client):
    make_simulation()
    body = {"max_rounds": 3, "platform": "twitter", "seed": 7,
            "initial_posts": [{"content": "Fares are frozen.", "poster_agent_id": 1}]}
    response = client.post(f"/api/simulation/{SIM}/fork", json=body)
    assert response.status_code == 200, response.get_json()
    forked = response.get_json()["data"]
    assert forked["forked_from"] == SIM and forked["status"] == "ready"
    assert forked["enable_twitter"] is True and forked["enable_reddit"] is False
    data = data_module.load(forked["simulation_id"])
    assert data["config"]["max_rounds"] == 3 and data["config"]["seed"] == 7
    assert data["config"]["event_config"]["initial_posts"][0]["poster_agent_id"] == 1
    assert data["config"]["simulation_id"] == forked["simulation_id"]
    assert os.path.exists(os.path.join(data["sim_dir"], "twitter_profiles.csv"))
    assert not data["platforms"]  # no run results copied
    source = data_module.load(SIM)["config"]
    assert "max_rounds" not in source and source["event_config"]["initial_posts"][0]["content"] == SEED_POST


@pytest.mark.parametrize("body", [
    {"max_rounds": 0}, {"max_rounds": 10 ** 9}, {"max_rounds": True}, {"platform": "myspace"},
    {"seed": -1}, {"model": "x"}, {"initial_posts": []},
    {"initial_posts": [{"content": " "}]},
    {"initial_posts": [{"content": "x" * 2001}]},
    {"initial_posts": [{"content": "x", "poster_agent_id": 99}]},
    {"initial_posts": [{"content": "a"}, {"content": "b"}]},
])
def test_fork_rejects_bad_overrides(client, body):
    make_simulation()
    before = sorted(os.listdir(SimulationManager.SIMULATION_DATA_DIR))
    assert client.post(f"/api/simulation/{SIM}/fork", json=body).status_code == 400
    assert sorted(os.listdir(SimulationManager.SIMULATION_DATA_DIR)) == before


def test_runner_applies_forked_round_limit_and_seed(monkeypatch):
    sim_dir = make_simulation(max_rounds=2, seed=11)
    commands = []
    for name in ("_run_states", "_processes", "_action_queues", "_monitor_threads",
                 "_stdout_files", "_stderr_files", "_graph_memory_enabled"):
        monkeypatch.setattr(SimulationRunner, name, {})

    def popen(cmd, **_):
        commands.append(cmd)
        raise RuntimeError("not starting a process in tests")

    monkeypatch.setattr("app.services.simulation_runner.subprocess.Popen", popen)
    with pytest.raises(Exception):
        SimulationRunner.start_simulation(SIM, platform="twitter")
    assert commands[0][-4:] == ["--max-rounds", "2", "--seed", "11"]
    assert json.loads((sim_dir / "run_options.json").read_text())["seed"] == 11


def test_manifest_has_hashes_and_no_secrets(client, monkeypatch):
    make_simulation(api_key="sk-config-secret-000000")
    for name, value in {"LLM_API_KEY": "sk-env-secret-1111111111",
                        "ZEP_API_KEY": "z_env_secret_2222222222",
                        "SECRET_KEY": "flask-secret-3333333333"}.items():
        monkeypatch.setenv(name, value)
        monkeypatch.setattr(Config, name, value)
    files = Path(Config.UPLOAD_FOLDER) / "projects" / "proj_0123456789ab" / "files"
    files.mkdir(parents=True)
    (files / "abc.txt").write_text("private document body", encoding="utf-8")

    result = get(client, f"/api/simulation/{SIM}/manifest")
    text = json.dumps(result)
    for secret in ("sk-config", "sk-env", "z_env_secret", "flask-secret", "hunter2",
                   "key=abc", "private document body", "LLM_API_KEY", "ZEP_API_KEY", "api_key"):
        assert secret not in text
    assert result["llm"]["configured_at_prepare"] == {
        "model": "test-model", "base_url_host": "llm.example.test:8443"}
    assert result["app"]["version"] and result["runtime"]["packages"]["camel-oasis"]
    assert result["inputs"][0]["bytes"] == len("private document body")
    assert len(result["inputs"][0]["sha256"]) == len(result["prompts_sha256"]) == 64
    assert result["zep"]["used"] is True and result["run"]["planned_rounds"] == 4


def test_manifest_tolerates_missing_git(monkeypatch):
    make_simulation()

    def missing(*_, **__):
        raise FileNotFoundError("git")

    monkeypatch.setattr(manifest.subprocess, "run", missing)
    assert manifest.build(SIM)["app"]["git_commit"] is None


def test_csv_escaping_and_formula_injection(client):
    make_simulation()
    for prefix in "=+-@":
        assert exports.safe_cell(prefix + "1") == "'" + prefix + "1"
    assert exports.safe_cell(-0.5) == -0.5 and exports.safe_cell("a=b") == "a=b"
    nasty = 'He said "no", then\nleft'
    text = exports.to_csv([{"content": nasty, "agent_name": "@evil"}], "posts")
    row = next(csv.DictReader(io.StringIO(text)))
    assert row["content"] == nasty and row["agent_name"] == "'@evil"

    response = client.get(f"/api/simulation/{SIM}/export?format=csv&what=posts")
    assert response.mimetype == "text/csv" and "attachment" in response.headers["Content-Disposition"]
    rows = list(csv.DictReader(io.StringIO(response.get_data(as_text=True))))
    assert any(r["content"].startswith("'=HYPERLINK") for r in rows)
    for what in ("actions", "agents", "rounds", "sentiment"):
        response = client.get(f"/api/simulation/{SIM}/export?format=csv&what={what}")
        assert response.status_code == 200
        assert len(list(csv.DictReader(io.StringIO(response.get_data(as_text=True))))) > 1
    result = get(client, f"/api/simulation/{SIM}/export?format=json&what=all")
    assert len(result["actions"]) == 7 and result["manifest"] and result["limitations"]


def test_zip_contents_include_report_when_present(client):
    make_simulation()
    url = f"/api/simulation/{SIM}/export?format=zip"
    expected = {"actions.csv", "posts.csv", "agents.csv", "rounds.csv", "sentiment.csv",
                "manifest.json", "limitations.md"}
    assert set(zipfile.ZipFile(io.BytesIO(client.get(url).data)).namelist()) == expected

    from app.services.report_agent import Report

    ReportManager.save_report(Report(
        report_id="report_0123456789ab", simulation_id=SIM, graph_id="g",
        simulation_requirement="r", status=ReportStatus.COMPLETED,
        markdown_content="# Simulation Report\n", created_at="2026-01-01"))
    archive = zipfile.ZipFile(io.BytesIO(client.get(url).data))
    assert set(archive.namelist()) == expected | {"report.md"}
    assert "Synthetic simulation" in archive.read("limitations.md").decode()


# --- usage -------------------------------------------------------------------


class FakeCompletions:
    def __init__(self):
        self.fail = False

    def create(self, **_):
        if self.fail:
            raise TimeoutError("slow")
        return SimpleNamespace(usage=SimpleNamespace(
            prompt_tokens=1000, completion_tokens=500, total_tokens=1500))


def fake_openai():
    completions = FakeCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return usage_core.instrument_openai_client(client), completions


def test_usage_tracking_and_cost(client, monkeypatch):
    make_simulation()
    fake, completions = fake_openai()
    fake.chat.completions.create(model="m")  # outside a scope: not recorded
    with usage.track("config", simulation_id=SIM):
        fake.chat.completions.create(model="m")
        usage_core.record("zep", latency_ms=5)
    ReportManager._ensure_report_folder("report_0123456789ab")
    from app.services.report_agent import Report

    ReportManager.save_report(Report(
        report_id="report_0123456789ab", simulation_id=SIM, graph_id="g",
        simulation_requirement="r", status=ReportStatus.COMPLETED, created_at="2026-01-01"))
    with usage.track("report", report_id="report_0123456789ab"):
        completions.fail = True
        with pytest.raises(TimeoutError):
            fake.chat.completions.create(model="m")

    result = get(client, f"/api/simulation/{SIM}/usage")
    assert set(result["by_stage"]) == {"config", "report"}
    assert result["totals"]["llm"]["calls"] == 2 and result["totals"]["llm"]["failed_calls"] == 1
    assert result["totals"]["llm"]["total_tokens"] == 1500
    assert result["totals"]["zep"]["calls"] == 1
    assert result["totals"]["llm"]["cost"] is None
    assert result["agent_llm_tracking"] == "unknown"
    assert get(client, "/api/report/report_0123456789ab/usage")["totals"]["llm"]["calls"] == 1
    assert client.get("/api/report/report_ffffffffffff/usage").status_code == 404

    monkeypatch.setenv("LLM_PRICE_INPUT_PER_MTOK", "2")
    assert get(client, f"/api/simulation/{SIM}/usage")["totals"]["llm"]["cost"] is None
    monkeypatch.setenv("LLM_PRICE_OUTPUT_PER_MTOK", "10")
    assert get(client, f"/api/simulation/{SIM}/usage")["totals"]["llm"]["cost"] == 0.007


def test_usage_percentiles_and_concurrent_appends(tmp_path):
    assert usage.percentile([], 0.5) is None
    assert usage.percentile(list(range(1, 101)), 0.95) == 95
    path = str(tmp_path / "usage.jsonl")
    threads = [
        threading.Thread(target=lambda: [
            usage_core.append_record(path, {"x": "y" * 500}) for _ in range(50)])
        for _ in range(8)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    lines = Path(path).read_text().splitlines()
    assert len(lines) == 400 and all(json.loads(line) for line in lines)


def test_camel_model_instrumentation_records_agent_calls(tmp_path):
    import asyncio

    class Model:
        def run(self, messages):
            return None

        async def arun(self, messages):
            return SimpleNamespace(usage=SimpleNamespace(
                prompt_tokens=3, completion_tokens=4, total_tokens=7))

    model = Model()
    assert usage_core.instrument_camel_model(model, "m")
    assert not usage_core.instrument_camel_model(object())
    path = str(tmp_path / "usage.jsonl")

    async def main():
        with usage_core.usage_scope("simulation", path):
            usage_core.record("marker", tracked=True)
            await asyncio.gather(model.arun([]), model.arun([]))

    asyncio.run(main())
    records = usage.read_records(str(tmp_path))
    assert usage.agent_call_tracking(records) == "tracked"
    assert usage.summarize(records)["by_stage"]["simulation"]["llm"]["total_tokens"] == 14


def test_factories_are_instrumented(tmp_path):
    from app.utils.llm_client import create_openai_client
    from app.utils.zep import clear_zep_client_cache, get_zep_client

    client = create_openai_client("sk-test", "http://127.0.0.1:1/v1", max_retries=0)
    assert client.chat.completions.create.__qualname__.startswith("instrument_openai_client")
    clear_zep_client_cache()
    zep = get_zep_client("z_test_key")
    assert zep._client_wrapper.httpx_client.httpx_client.event_hooks["response"]
    clear_zep_client_cache()

    http = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(500)))
    usage_core.instrument_httpx_client(http)
    with usage_core.usage_scope("graph_build", str(tmp_path / "usage.jsonl")):
        http.get("http://zep.test/x")
    (entry,) = usage.read_records(str(tmp_path))
    assert entry["kind"] == "zep" and entry["ok"] is False and entry["latency_ms"] >= 0


# --- report ------------------------------------------------------------------


class FailingLLM:
    def chat_json(self, **_):
        raise RuntimeError("no model in tests")


def test_report_title_and_limitations_section(monkeypatch):
    make_simulation()
    zep = SimpleNamespace(get_simulation_context=lambda **_: {})
    report_agent = ReportAgent(
        graph_id="socimorrow_0123456789abcdef", simulation_id=SIM,
        simulation_requirement="Bus fares rise", llm_client=FailingLLM(), zep_tools=zep)
    outline = report_agent.plan_outline()
    assert outline.title == "Simulation Report"
    assert not any("predict" in s.title.lower() for s in outline.sections)
    monkeypatch.setattr(report_agent, "_generate_section_react", lambda **_: "Body text.")
    report = report_agent.generate_report()
    assert report.status == ReportStatus.COMPLETED, report.error
    assert report.markdown_content.startswith("# Simulation Report")
    assert "\n## Limitations\n" in report.markdown_content
    assert "not a validated prediction of real-world opinion" in report.markdown_content
    saved = ReportManager.get_report(report.report_id)
    assert saved.markdown_content == report.markdown_content


def test_report_prompts_do_not_claim_prediction():
    from app.services import report_agent

    for prompt in (report_agent.PLAN_SYSTEM_PROMPT, report_agent.SECTION_SYSTEM_PROMPT_TEMPLATE):
        assert "future prediction report" not in prompt.lower()

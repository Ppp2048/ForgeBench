"""Phase 6: evaluation pipeline (no Docker, no Harbor run; synthetic Harbor job directories)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from forgebench.evaluation import calibration, config, control_agents, failures, feedback, metrics, orchestrator, \
    reports, store

TASK_A = "fastapi-template__F-1__list-filter"
TASK_B = "petclinic__F-2__csv-export"


# --------------------------------------------------------------------------- fixtures
def make_task(root: Path, name: str, language: str, pattern: str) -> Path:
    t = root / name
    (t / "solution" / "files" / "pkg").mkdir(parents=True)
    (t / "environment" / "app" / "pkg").mkdir(parents=True)
    (t / "environment" / "app" / "pkg" / "mod.py").write_bytes(b"a = 1\nb = 2\nc = 3\nd = 4\n")
    (t / "solution" / "files" / "pkg" / "mod.py").write_bytes(b"a = 10\nb = 2\nc = 30\nd = 4\ne = 5\n")
    (t / "task.toml").write_text(f'schema_version = "1.4"\n[metadata]\nlanguage = "{language}"\npattern = "{pattern}"\n'
                                 f'spec_review = "pending"\n', "utf-8")
    (t / "forgebench.json").write_text(json.dumps({
        "feature": {"id": name.split("__")[1], "name": "x", "pattern": pattern, "family": "f"},
        "repository": {"url": "https://example.invalid/r.git", "commit": "abc"},
        "validation": {"required_tests": {"feature": 2, "regression": 3}, "mutation_score": 1.0}}), "utf-8")
    return t


def make_trial(job: Path, name: str, task: Path, agent: dict, reward=1.0, exc=None, valid=True,
               feature=(2, 2), regression=(3, 3), failing=(), verifier_error=None, started="2026-11-24T10:00:00Z",
               control=None, tests_reported=None):
    d = job / name
    (d / "verifier" / "forgebench").mkdir(parents=True)
    (d / "agent").mkdir()
    res = {
        "id": f"id-{name}", "trial_name": name, "task_name": task.name, "task_id": {"path": str(task)},
        "task_checksum": "c" * 64,
        "config": {"agent": agent, "job_id": "job-1"},
        "agent_info": {"name": agent.get("name") or "forgebench-control", "version": "1.0.0"},
        "agent_result": {"n_input_tokens": None, "n_output_tokens": None, "cost_usd": None},
        "verifier_result": None if reward is None else {"rewards": {"reward": reward}},
        "reward_valid": valid,
        "exception_info": {"exception_type": exc, "exception_message": "boom"} if exc else None,
        "started_at": started, "finished_at": "2026-11-24T10:01:05Z",
        "agent_execution": {"started_at": "2026-11-24T10:00:10Z", "finished_at": "2026-11-24T10:00:20Z"},
        "verifier": {"started_at": "2026-11-24T10:00:30Z", "finished_at": "2026-11-24T10:01:00Z"},
    }
    (d / "result.json").write_text(json.dumps(res), "utf-8")
    (d / "config.json").write_text(json.dumps({"agent": agent, "task": {"path": str(task)}}), "utf-8")
    if feature is not None:
        fp, ft = feature
        rp, rt = regression
        nf = [{"test": f, "outcome": "failed", "message": "assert 1 == 2"} for k, f in failing if k == "feature"]
        nr = [{"test": f, "outcome": "failed", "message": "boom"} for k, f in failing if k == "regression"]
        (d / "verifier" / "forgebench" / "result.json").write_text(json.dumps({
            "reward": reward, "feature": {"passed": fp, "total": ft, "not_passed": nf},
            "regression": {"passed": rp, "total": rt, "not_passed": nr},
            "tests_reported": fp + rp + len(nf) + len(nr) if tests_reported is None else tests_reported}), "utf-8")
    if verifier_error:
        (d / "verifier" / "forgebench" / "verifier-error.txt").write_text(verifier_error, "utf-8")
    if control:
        (d / "agent" / "control.json").write_text(json.dumps(control), "utf-8")
    return d


EXP_TOML = """
[experiment]
name = "t"
tasks_dir = "{tasks}"
jobs_dir = "{jobs}"
db = "{db}"
[[agents]]
id = "oracle"
name = "oracle"
role = "baseline"
expect = "pass"
deterministic = true
[[agents]]
id = "nop"
name = "nop"
role = "baseline"
expect = "fail"
deterministic = true
[[agents]]
id = "coin"
import_path = "forgebench.evaluation.control_agents:CoinFlipAgent"
kwargs = {{ p = 0.5 }}
role = "control"
attempts = 2
[[agents]]
id = "mut"
import_path = "forgebench.evaluation.control_agents:MutantAgent"
kwargs = {{ pool = "survived" }}
role = "control"
expect = "fail"
[calibration]
agents = ["coin", "mut"]
min_samples = 2
"""


@pytest.fixture
def world(tmp_path):
    tasks = tmp_path / "tasks"
    a = make_task(tasks, TASK_A, "python", "list-filter")
    b = make_task(tasks, TASK_B, "java", "csv-export")
    cfg = tmp_path / "exp.toml"
    cfg.write_text(EXP_TOML.format(tasks=tasks.as_posix(), jobs=(tmp_path / "jobs").as_posix(),
                                   db=(tmp_path / "r.sqlite").as_posix()), "utf-8")
    return {"tmp": tmp_path, "a": a, "b": b, "cfg": cfg}


# --------------------------------------------------------------------------- config
def test_config_loads_and_plans_jobs(world):
    exp = config.load(world["cfg"])
    assert [a.id for a in exp.agents] == ["oracle", "nop", "coin", "mut"]
    assert all(a.free for a in exp.agents)
    jobs = orchestrator.plan_jobs(exp, "t@x", exp.task_dirs(), Path("C:/controls"))
    assert [j["config"]["n_attempts"] for j in jobs] == [1, 2]
    one = jobs[0]["config"]
    assert len(one["agents"]) == 3 and len(one["tasks"]) == 2 and one["n_concurrent_trials"] == 2
    mut = next(c for c in one["agents"] if c.get("import_path", "").endswith("MutantAgent"))
    assert mut["kwargs"] == {"pool": "survived", "controls_dir": str(Path("C:/controls"))}
    assert set(jobs[0]["agent_ids"].values()) == {"oracle", "nop", "mut"}


def test_config_rejects_bad_input(world):
    base = config.tomllib.loads(world["cfg"].read_text("utf-8"))
    bad = json.loads(json.dumps(base))
    bad["agents"].append({"id": "oracle", "name": "nop"})
    with pytest.raises(config.ConfigError, match="unique"):
        config.from_dict(bad)
    bad = json.loads(json.dumps(base))
    bad["calibration"]["bands"] = [{"name": "x", "min": 0, "max": 0.5}]
    with pytest.raises(config.ConfigError, match="cover"):
        config.from_dict(bad)
    bad = json.loads(json.dumps(base))
    bad["agents"][0] = {"id": "x", "name": "oracle", "import_path": "a:b"}
    with pytest.raises(config.ConfigError, match="exactly one"):
        config.from_dict(bad)


def test_model_agents_need_both_gates(world):
    raw = config.tomllib.loads(world["cfg"].read_text("utf-8"))
    raw["agents"].append({"id": "cc", "name": "claude-code", "model": "some-model", "role": "candidate"})
    exp = config.from_dict(raw)
    with pytest.raises(config.ConfigError, match="approval"):
        config.check_policy(exp, environ={})
    raw["policy"] = {"allow_model_calls": True}
    exp = config.from_dict(raw)
    with pytest.raises(config.ConfigError):
        config.check_policy(exp, environ={})                 # config alone is not enough
    config.check_policy(exp, environ={"FORGEBENCH_ALLOW_MODEL_CALLS": "1"})
    assert not exp.agent("cc").free
    # a custom agent outside the control module is treated as model-capable
    assert not config.AgentSpec(id="x", import_path="my.agent:Agent").free


def test_harbor_env_strips_credentials(world, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("SOME_TOKEN", "t")
    exp = config.load(world["cfg"])
    env = orchestrator.harbor_env(exp)
    assert "ANTHROPIC_API_KEY" not in env and "SOME_TOKEN" not in env
    assert str(orchestrator.SRC) in env["PYTHONPATH"]


# --------------------------------------------------------------------------- calibration
def test_wilson_and_bands():
    lo, hi = calibration.wilson(5, 10)
    assert 0.23 < lo < 0.24 and 0.76 < hi < 0.77
    assert calibration.wilson(0, 0) == (0.0, 1.0)
    assert calibration.wilson(10, 10)[1] == 1.0
    bands = config.DEFAULT_BANDS
    assert calibration.band_for(1.0, bands) == "trivial"
    assert calibration.band_for(0.0, bands) == "very-hard"
    assert calibration.band_for(0.5, bands) == "medium"
    assert calibration.band_for(0.7, bands) == "easy"
    assert calibration.bands_spanned(0.45, 0.65, bands) == ["medium"]
    assert calibration.bands_spanned(0.3, 0.75, bands) == ["easy", "medium", "hard"]
    assert calibration.samples_for(0.5, 0.1) == 97


def test_calibrate_status():
    rows = [{"task_name": "t", "agent_id": "a", "outcome": "pass"}] * 40 + \
           [{"task_name": "u", "agent_id": "a", "outcome": "pass"}] * 3 + \
           [{"task_name": "v", "agent_id": "a", "outcome": o} for o in ["pass", "fail"] * 6] + \
           [{"task_name": "v", "agent_id": "z", "outcome": "infrastructure"}]
    cal = calibration.calibrate(rows, ["a"], config.DEFAULT_BANDS, 0.95, 10)
    assert cal["t"]["band"] == "trivial" and cal["t"]["status"] == "confident"
    assert cal["u"]["status"] == "insufficient"
    assert cal["v"]["band"] == "medium" and cal["v"]["status"] == "provisional" and cal["v"]["n"] == 12


# --------------------------------------------------------------------------- failure classification
def test_parse_and_classify(world):
    job = world["tmp"] / "job"
    a = world["a"]
    ag = {"name": "oracle", "kwargs": {}}
    cases = {
        "pass": make_trial(job, "p", a, ag),
        "missing": make_trial(job, "m", a, ag, reward=0.0, feature=(0, 2),
                              failing=[("feature", "t1"), ("feature", "t2")]),
        "edge": make_trial(job, "e", a, ag, reward=0.0, feature=(1, 2), failing=[("feature", "t2")]),
        "regr": make_trial(job, "r", a, ag, reward=0.0, regression=(2, 3), failing=[("regression", "old")]),
        "build": make_trial(job, "b", a, ag, reward=0.0, feature=(0, 2), regression=(0, 3), tests_reported=0),
        "timeout": make_trial(job, "to", a, ag, reward=0.0, exc="AgentTimeoutError", feature=(0, 2)),
        "crash": make_trial(job, "c", a, ag, reward=0.0, exc="RuntimeError", feature=(0, 2)),
        "infra": make_trial(job, "i", a, ag, reward=None, exc="EnvironmentStartTimeoutError", valid=False, feature=None),
        "grader": make_trial(job, "g", a, ag, reward=0.0, feature=None, verifier_error="forgebench verifier: the grader failed"),
    }
    got = {k: failures.parse_trial(d) for k, d in cases.items()}
    assert got["pass"]["outcome"] == "pass" and got["pass"]["agent_sec"] == 10.0 and got["pass"]["total_sec"] == 65.0
    assert got["missing"]["category"] == "missing-requirements"
    assert got["edge"]["category"] == "edge-cases"
    assert got["regr"]["category"] == "regression" and got["regr"]["regression_failed"]
    assert got["build"]["category"] == "implementation"
    assert got["timeout"]["category"] == "timeout" and got["timeout"]["outcome"] == "fail"
    assert got["crash"]["category"] == "tool-use"
    assert got["infra"]["outcome"] == "infrastructure"
    assert got["grader"]["outcome"] == "infrastructure"
    assert got["edge"]["failing_tests"] == [{"kind": "feature", "test": "t2", "outcome": "failed",
                                             "message": "assert 1 == 2"}]


def test_legacy_result_without_reward_valid(world):
    t = {"reward": None, "reward_valid": None, "exception_type": "VerifierTimeoutError"}
    t["reward_valid"] = t["reward"] is not None and t["exception_type"] not in failures.INVALID_REWARD
    assert failures.classify(t)["outcome"] == "infrastructure"


# --------------------------------------------------------------------------- control agent helpers
def test_partial_files(world):
    files, info = control_agents.partial_files(world["a"], 0.5)
    assert info["changed_blocks"] == 3 and info["applied_blocks"] == 1
    assert files["pkg/mod.py"] == "a = 10\nb = 2\nc = 3\nd = 4\n"
    files, info = control_agents.partial_files(world["a"], 1.0)
    assert files["pkg/mod.py"] == (world["a"] / "solution/files/pkg/mod.py").read_bytes().decode()


def test_apply_mutant():
    text = "x = 1\nif title:\n    y = 2\nif title:\n"
    op = {"kind": "operator", "line": 3, "original": "    y = 2", "mutated": "    y = 3"}
    assert control_agents.apply_mutant(text, op) == "x = 1\nif title:\n    y = 3\nif title:\n"
    assert control_agents.apply_mutant(text, {**op, "line": 2}) is None
    sem = {"kind": "semantic", "original": "if title:", "mutated": "if not title:", "spans": [[26, 35]]}
    assert control_agents.apply_mutant(text, sem) == "x = 1\nif title:\n    y = 2\nif not title:\n"
    amb = {"kind": "semantic", "original": "if title:", "mutated": "if not title:", "description": "negate"}
    assert control_agents.apply_mutant(text, amb) is None
    assert 0 <= control_agents.unit_draw("trial", "s") < 1
    assert control_agents.unit_draw("trial", "s") == control_agents.unit_draw("trial", "s")


# --------------------------------------------------------------------------- database, metrics, feedback, reports
def build_db(world):
    exp = config.load(world["cfg"])
    jobs = orchestrator.plan_jobs(exp, "t@1", exp.task_dirs(), None)
    a, b = world["a"], world["b"]
    j1 = world["tmp"] / "j1"
    cfg = {c.get("name") or c["import_path"].split(":")[1]: c for j in jobs for c in j["config"]["agents"]}
    for t in (a, b):
        make_trial(j1, f"or-{t.name[:5]}", t, cfg["oracle"])
        make_trial(j1, f"nop-{t.name[:5]}", t, cfg["nop"], reward=0.0, feature=(0, 2),
                   failing=[("feature", "f1"), ("feature", "f2")])
    # mutant survived on task A (tests too weak), killed on B
    make_trial(j1, "mut-a", a, cfg["MutantAgent"], control={"control": "mutant", "mutant": {"operator": "STR",
               "description": "string literal altered", "path": "x.py", "line": 3}})
    make_trial(j1, "mut-b", b, cfg["MutantAgent"], reward=0.0, feature=(1, 2), failing=[("feature", "f2")],
               control={"control": "mutant", "mutant": {"operator": "BOOL"}})
    j2 = world["tmp"] / "j2"
    for t in (a, b):
        make_trial(j2, f"coin1-{t.name[:5]}", t, cfg["CoinFlipAgent"], started="2026-11-24T10:00:00Z")
        make_trial(j2, f"coin2-{t.name[:5]}", t, cfg["CoinFlipAgent"], reward=0.0, feature=(1, 2),
                   failing=[("feature", "f2")], started="2026-11-24T11:00:00Z")
    make_trial(j2, "coin3-infra", b, cfg["CoinFlipAgent"], reward=None, valid=False,
               exc="EnvironmentStartTimeoutError", feature=None, started="2026-11-24T12:00:00Z")
    db = store.connect(world["tmp"] / "r.sqlite")
    store.put_experiment(db, "t@1", "t", "", "2026-11-24", exp.raw, {"forgebench": {"commit": "abc"}})
    for s in exp.agents:
        store.put_agent(db, "t@1", s)
    n = 0
    for job, jd in zip(jobs, (j1, j2)):
        n += orchestrator.ingest_job(db, "t@1", jd, job["agent_ids"], {}, job["config"])
    n += orchestrator.ingest_job(db, "t@1", j1, jobs[0]["agent_ids"], {}, jobs[0]["config"])   # idempotent
    store.number_attempts(db, "t@1")
    return db, n


def test_ingest_metrics_feedback_reports(world):
    db, n = build_db(world)
    assert db.execute("SELECT COUNT(*) FROM trials").fetchone()[0] == 11
    rows = store.trials(db, ["t@1"])
    assert {r["language"] for r in rows} == {"python", "java"}
    coin = [r for r in rows if r["agent_id"] == "coin"]
    assert sorted(r["attempt"] for r in coin) == [1, 1, 2, 2, 3]
    s = metrics.agent_summary(coin)
    assert s["success"]["n"] == 4 and s["success"]["k"] == 2 and s["success"]["infrastructure"] == 1
    assert s["pass@1"] == 0.5 and s["pass@2"] == 1.0
    assert s["variance"]["inconsistent_tasks"] == 2 and s["variance"]["round_scores"] == [1.0, 0.0]
    cmp = metrics.compare(rows, "oracle", "nop")
    assert cmp["a_better"] == 2 and cmp["b_better"] == 0

    rep = reports.build(db, ["t@1"])
    fb = rep["feedback"]
    flags_a = {f["flag"] for f in fb[TASK_A]}
    assert "needs-stronger-tests" in flags_a
    assert "infrastructure" in {f["flag"] for f in fb[TASK_B]}
    # f2 is the only failing feature test for both coin and ... only coin (mut expects fail) -> not ambiguous
    assert "ambiguous" not in {f["flag"] for f in fb[TASK_B]}
    assert rep["calibration"][TASK_A]["n"] == 3
    assert rep["leaderboard"]["oracle"]["success"]["rate"] == 1.0
    assert rep["failures"]["nop"] == {"missing-requirements": 2}
    assert rep["by_language"]["oracle"]["java"]["rate"] == 1.0
    paths = reports.write(rep, world["tmp"] / "rep")
    names = {p.name for p in paths}
    assert {"leaderboard.md", "comparison.md", "difficulty.md", "languages.md", "categories.md",
            "failures.md", "feedback.md", "report.json", "index.md"} <= names
    assert "needs-stronger-tests" in (world["tmp"] / "rep" / "feedback.md").read_text("utf-8")


def test_feedback_ambiguous_and_flaky():
    t = lambda a, o, ft=(), task="x": {"task_name": task, "agent_id": a, "outcome": o, "trial_name": a,
                                       "failing_tests": [{"kind": "feature", "test": f} for f in ft],
                                       "regression_failed": False, "reason": "", "control": None}
    rows = [t("a", "fail", ["t9"]), t("b", "fail", ["t9"]), t("c", "pass"), t("c", "fail", ["t1", "t2"])]
    agents = {"a": {"role": "candidate"}, "b": {"role": "candidate"}, "c": {"role": "candidate", "deterministic": 1}}
    cal = calibration.calibrate(rows, ["a", "b", "c"], config.DEFAULT_BANDS, 0.95, 2)
    fl = feedback.analyse(rows, cal, ["a", "b", "c"], agents, config.DEFAULT_FEEDBACK, 2)["x"]
    kinds = {f["flag"] for f in fl}
    assert "ambiguous" in kinds and "flaky" in kinds


def test_annotation(world):
    db, _ = build_db(world)
    store.annotate(db, "id-nop-fasta", "architecture", "wrong layer")
    rows = store.trials(db)
    assert metrics.failure_table(rows)["nop"]["annotated:architecture"] == 1
    with pytest.raises(KeyError):
        store.annotate(db, "nope", "architecture")


def test_progress_measured_against_fail_to_pass():
    base = {"reward": 0.0, "reward_valid": True, "tests_reported": 64, "regression_total": 58,
            "regression_passed": 58, "feature_total": 6}
    # 1 of 6 feature tests already passes on the starting code (5 fail-to-pass)
    assert failures.classify({**base, "feature_passed": 1, "feature_fail_to_pass": 5})["category"] == "missing-requirements"
    assert failures.classify({**base, "feature_passed": 3, "feature_fail_to_pass": 5})["category"] == "edge-cases"
    assert failures.classify({**base, "feature_passed": 1})["category"] == "edge-cases"      # unknown f2p
    assert failures._failing("feature", "plain::name") == {"kind": "feature", "test": "plain::name",
                                                           "outcome": None, "message": None}

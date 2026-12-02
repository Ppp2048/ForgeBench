import json
import os
import subprocess
import sys
import tomllib
from xml.etree import ElementTree as ET

import pytest

from forgebench.harbor import exporter, oracle
from test_harbor_portable import FEATURE, REGRESSION, TASK_ID, _git, _make_inputs, _put


def track1_inputs(tmp_path):
    repo, commit, pkg = _make_inputs(tmp_path)
    _git(repo, "checkout", "--detach", commit)
    _put(repo, "pyproject.toml", b'[project]\nname = "click"\nlicense = "BSD-3-Clause"\n')
    _git(repo, "add", "pyproject.toml")
    _git(repo, "commit", "-qm", "Track 1 contract fixture metadata")
    commit = _git(repo, "rev-parse", "HEAD").decode().strip()
    doc = json.loads((pkg / "task.json").read_text())
    doc["repository"].update(url="https://github.com/pallets/click.git", commit=commit)
    _put(pkg, "task.json", doc)
    _put(pkg, "validation/runs/base-with-tests/results.json", {"results": {FEATURE: {"outcome": "failed"}}})
    return repo, commit, pkg


def test_track1_export_emits_pinned_metadata_and_required_test_lists(tmp_path):
    repo, commit, pkg = track1_inputs(tmp_path)
    out = tmp_path / "exported"
    meta = exporter.export(pkg, [repo], out, track1=True)
    task = out / TASK_ID
    with (task / "task.toml").open("rb") as stream:
        config = tomllib.load(stream)
    assert config["metadata"]["base_commit"] == commit
    assert config["metadata"]["license"] == "BSD-3-Clause"
    assert config["metadata"]["harbor_version"] == "0.25.0"
    assert config["metadata"]["contract"] == "india-track1"
    assert meta["harbor"]["contract"] == "india-track1"
    assert config["environment"]["network_mode"] == config["verifier"]["environment"]["network_mode"] == "no-network"
    assert config["verifier"]["environment_mode"] == "separate"
    assert json.loads((task / "tests/fail_to_pass.json").read_text()) == [FEATURE]
    assert json.loads((task / "tests/pass_to_pass.json").read_text()) == [REGRESSION]
    assert "evaluate_track1.py" in (task / "tests/test.sh").read_text()
    assert "COPY fail_to_pass.json pass_to_pass.json /tests/" in (task / "tests/Dockerfile").read_text()


def test_track1_export_refuses_unproven_fail_to_pass(tmp_path):
    repo, _, pkg = track1_inputs(tmp_path)
    _put(pkg, "validation/runs/base-with-tests/results.json", {"results": {FEATURE: {"outcome": "passed"}}})
    with pytest.raises(exporter.ExportError, match="report a failure"):
        exporter.export(pkg, [repo], tmp_path / "exported", track1=True)
    assert not (tmp_path / "exported" / TASK_ID).exists()


@pytest.mark.parametrize(
    ("outcomes", "exit_code", "expected"),
    [
        (("passed", "passed", "passed"), 0, 1.0),
        (("failure", "failure", "passed"), 1, 0.0),
        (("passed", "failure", "passed"), 1, 0.5),
        (("passed", "passed", "failure"), 1, 0.0),
        (("passed", "passed", "missing"), 1, 0.0),
        (("missing", "missing", "missing"), 1, None),
        (("passed", "missing", "passed"), 124, None),
    ],
)
def test_track1_grading_records_rewards_without_collapsing_infrastructure_errors(tmp_path, outcomes, exit_code, expected):
    tests = tmp_path / "tests"
    verifier = tmp_path / "verifier"
    junit = verifier / "forgebench/junit"
    junit.mkdir(parents=True)
    ids = [FEATURE, "tests.test_label::test_other_feature", REGRESSION]
    _put(tests, "fail_to_pass.json", ids[:2])
    _put(tests, "pass_to_pass.json", ids[2:])
    _put(verifier, "forgebench/suite-exit-code.txt", str(exit_code).encode())
    suite = ET.Element("testsuite")
    for test, outcome in zip(ids, outcomes, strict=True):
        if outcome != "missing":
            cls, name = test.split("::")
            case = ET.SubElement(suite, "testcase", classname=cls, name=name)
            if outcome != "passed":
                ET.SubElement(case, outcome)
    ET.ElementTree(suite).write(junit / "pytest.xml")
    _put(tests, "evaluate.py", exporter._tpl("evaluate.py").encode())
    _put(tests, "evaluate_track1.py", exporter._tpl("evaluate_track1.py").encode())

    proc = subprocess.run([sys.executable, str(tests / "evaluate_track1.py"), str(tests), str(junit), str(verifier)],
                          capture_output=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    record = json.loads((verifier / "forgebench/result.json").read_text())
    assert record["reward"] == expected
    if expected is None:
        assert proc.returncode == 1
        assert not (verifier / "reward.txt").exists()
    else:
        assert proc.returncode == 0
        assert float((verifier / "reward.txt").read_text()) == expected


def test_track1_validation_refuses_to_reuse_a_jobs_directory(tmp_path, monkeypatch):
    task = tmp_path / "task"
    _put(task, "task.toml", b'[metadata]\ncontract = "india-track1"\n')
    jobs = tmp_path / "jobs"
    _put(jobs, "task/oracle/result.json", {"running": True})
    monkeypatch.setattr(oracle, "version", lambda: "0.25.0")
    monkeypatch.setattr(oracle, "semantic_defects", lambda _: [{"operator": "semantic:fixture"}])
    with pytest.raises(oracle.HarborError, match="fresh jobs directory"):
        oracle.validate(task, tmp_path / "package", jobs)
    assert json.loads((jobs / "task/oracle/result.json").read_text()) == {"running": True}


@pytest.mark.parametrize(("negative", "valid"), [(0.5, True), (None, False)])
def test_track1_validation_credits_a_partial_reward_but_rejects_a_crash(tmp_path, monkeypatch, negative, valid):
    task = tmp_path / "task"
    _put(task, "task.toml", b'[metadata]\ncontract = "india-track1"\n')
    monkeypatch.setattr(oracle, "version", lambda: "0.25.0")
    monkeypatch.setattr(oracle, "lint", lambda *_: {"passed": True})
    monkeypatch.setattr(oracle, "semantic_defects", lambda _: [{
        "operator": "semantic:fixture", "description": "fixture variant",
    }])

    def variant(_, defect, dest):
        dest.mkdir(parents=True)
        return dest

    def run(_, agent, jobs, name, *, track1):
        assert track1
        vals = {"oracle": (1.0, 2), "nop": (0.0, 0), "neg-fixture": (negative, 1)}
        reward, passed = vals[name]
        return {
            "exit_code": 0, "exception": None, "reward": reward,
            "verifier_summary": "3 tests reported",
            "grade": {
                "reward": reward, "infrastructure_failure": reward is None,
                "feature": {"total": 2, "passed": passed, "not_passed": [{"outcome": "failed"}] * (2 - passed)},
                "regression": {"total": 1, "passed": 1, "not_passed": []},
            },
        }

    monkeypatch.setattr(oracle, "defect_variant", variant)
    monkeypatch.setattr(oracle, "run", run)
    report = oracle.validate(task, tmp_path / "package", tmp_path / "jobs")
    assert report["valid"] is valid
    assert report["checks"]["nop_features_fail"]
    assert report["checks"]["nop_regressions_pass"]
    assert report["checks"]["all_trials_complete"] is valid

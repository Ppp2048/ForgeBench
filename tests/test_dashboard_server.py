"""Local dashboard request and job-state tests."""

import hashlib
import http.client
import importlib.util
import json
import os
import threading
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "forgebench_dashboard", Path(__file__).resolve().parents[1] / "web" / "server.py"
)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


def test_request_guards_and_single_active_job(monkeypatch):
    monkeypatch.setattr(dashboard, "preflight", lambda: (True, ""))
    monkeypatch.setattr(dashboard, "locked_file", lambda: None)
    server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        connection.request("POST", "/api/runs", '{"preset":"click-analysis"}',
                           {"Origin": "https://example.invalid", "Content-Type": "application/json"})
        assert connection.getresponse().status == 403
        connection.request("POST", "/api/runs", '{"preset":"arbitrary"}',
                           {"Origin": origin, "Content-Type": "application/json"})
        assert connection.getresponse().status == 400
        connection.request("POST", "/api/runs", '{"preset":"click-analysis"}',
                           {"Origin": origin, "Content-Type": "application/json"})
        response = connection.getresponse()
        assert response.status == 409
        assert "already running" in json.loads(response.read())["error"]
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_interrupted_run_is_not_reported_as_running(monkeypatch, tmp_path):
    monkeypatch.setattr(dashboard, "RUNS", tmp_path)
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard, "saved_runs", lambda: [])
    job_id = "run-" + "a" * 32
    job = tmp_path / job_id
    job.mkdir()
    (job / "state.json").write_text(json.dumps({"id": job_id, "status": "running"}))
    result = dashboard.runs()
    assert result[0]["status"] == "failed"
    assert "before its result" in result[0]["summary"]


def test_runs_are_sorted_by_start_time(monkeypatch, tmp_path):
    monkeypatch.setattr(dashboard, "RUNS", tmp_path)
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard, "saved_runs", lambda: [])
    for suffix, started in [("f", "2026-12-02T10:00:00+00:00"),
                            ("a", "2026-12-02T11:00:00+00:00")]:
        job_id = "run-" + suffix * 32
        job = tmp_path / job_id
        job.mkdir()
        (job / "state.json").write_text(json.dumps({
            "id": job_id, "status": "succeeded", "started_at": started,
        }))
    assert [item["id"] for item in dashboard.runs()] == ["run-" + "a" * 32, "run-" + "f" * 32]



def test_captured_evidence_requires_known_digest(monkeypatch, tmp_path):
    saved = tmp_path / "audit.json"
    packages = []
    for index in range(5):
        trials = [{
            "case": "oracle" if number == 0 else f"control-{number}", "reward": 1 if number == 0 else 0,
            "feature_passes": 2 if number == 0 else 0, "regression_passes": 10,
            "test_counts": {"tests": 12, "skipped": 0},
            "trial": "private/path", "trial_lock_digest": "private-digest",
        } for number in range(5 if index == 0 else 4)]
        packages.append({"feature": "F-test" if index == 0 else f"F-test{index}", "trials": trials})
    saved.write_text(json.dumps({
        "input_commit": dashboard.COMMIT,
        "technical_packages_verified": 5, "trials_verified": 21, "infrastructure_errors": 0,
        "packages": packages,
    }))
    monkeypatch.setattr(dashboard, "SAVED", saved)
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard, "SAVED_SHA256", hashlib.sha256(saved.read_bytes()).hexdigest())
    report = dashboard.saved_runs()[0]["report"]
    assert report["trials"] == 21
    package = report["package_rewards"][0]
    assert package["rewards"] == [1, 0, 0, 0, 0]
    assert set(package["trials"][0]) == {
        "case", "reward", "feature_passes", "regression_passes", "test_counts",
    }
    saved.write_text(saved.read_text() + " ")
    assert dashboard.saved_runs() == []


def test_malformed_saved_and_run_state_are_ignored(monkeypatch, tmp_path):
    saved = tmp_path / "audit.json"
    saved.write_text("[]")
    monkeypatch.setattr(dashboard, "SAVED", saved)
    monkeypatch.setattr(dashboard, "SAVED_SHA256", hashlib.sha256(saved.read_bytes()).hexdigest())
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard, "RUNS", tmp_path)
    for suffix, contents in [("a", "[]"), ("b", '{"id":"run-' + "b" * 32 + '","started_at":3}')]:
        job = tmp_path / ("run-" + suffix * 32)
        job.mkdir()
        (job / "state.json").write_text(contents)
    assert dashboard.runs() == []


def test_worker_releases_lock_if_state_read_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(dashboard, "RUNS", tmp_path)
    read_fd, write_fd = os.pipe()
    try:
        with pytest.raises(OSError):
            dashboard.run_worker("run-" + "a" * 32, write_fd)
        with pytest.raises(OSError):
            os.fstat(write_fd)
    finally:
        os.close(read_fd)


def test_preflight_handles_disk_usage_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard, "CHECKOUT", tmp_path)
    (tmp_path / ".git").mkdir()
    def fail_usage(_path):
        raise OSError("disk unavailable")
    monkeypatch.setattr(dashboard.shutil, "disk_usage", fail_usage)
    assert dashboard.preflight() == (False, "Internal free space could not be checked.")


def test_local_model_selection_is_limited_to_audited_tasks(monkeypatch):
    monkeypatch.setattr(dashboard, "saved_runs", lambda: [{
        "report": {"package_rewards": [{"id": "F-19dcac5d9c"}]},
    }])

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, limit):
            return json.dumps({"response": json.dumps({"task": self.task})}).encode()

    response = Response()
    monkeypatch.setattr(dashboard, "open_local_model", lambda request, timeout: response)
    response.task = "echo"
    assert dashboard.suggest_task("Which control broke regressions?") == "F-19dcac5d9c"
    response.task = "F-unverified"
    with pytest.raises(ValueError):
        dashboard.suggest_task("Show an unknown task")


def test_view_plan_is_bound_to_audited_snapshot_and_known_components(monkeypatch):
    packages = [{"id": "F-19dcac5d9c", "rewards": [1, 0], "trials": []}]
    monkeypatch.setattr(dashboard, "saved_runs", lambda: [{"report": {"package_rewards": packages}}])

    class Response:
        payload = {"scope": "echo", "components": ["regression_comparison", "task_detail"]}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, _limit): return json.dumps({"response": json.dumps(self.payload)}).encode()

    response = Response()
    monkeypatch.setattr(dashboard, "open_local_model", lambda request, timeout: response)
    snapshot = dashboard.evidence_snapshot_id(packages)
    assert dashboard.suggest_view_plan("Which implementation broke existing behavior?", snapshot) == {
        "snapshot": snapshot, "scope": "F-19dcac5d9c",
        "components": ["regression_comparison", "task_detail"],
    }
    for bad in [
        {"scope": "F-unknown", "components": ["matrix"]},
        {"scope": "all", "components": ["task_detail"]},
        {"scope": "echo", "components": ["matrix", "matrix"]},
        {"scope": "echo", "components": ["arbitrary_html"]},
        {"scope": "echo", "components": ["summary"], "numbers": [999]},
    ]:
        response.payload = bad
        with pytest.raises(ValueError):
            dashboard.suggest_view_plan("Show evidence", snapshot)


def test_view_plan_rejects_stale_snapshot_and_model_timeout(monkeypatch):
    packages = [{"id": "F-19dcac5d9c", "rewards": [1, 0], "trials": []}]
    monkeypatch.setattr(dashboard, "saved_runs", lambda: [{"report": {"package_rewards": packages}}])
    snapshot = dashboard.evidence_snapshot_id(packages)
    packages[0]["rewards"][1] = 0.5
    with pytest.raises(dashboard.StaleEvidence):
        dashboard.suggest_view_plan("Show evidence", snapshot)
    def timeout(_request, timeout):
        assert timeout == 20
        raise TimeoutError("offline")
    monkeypatch.setattr(dashboard, "open_local_model", timeout)
    with pytest.raises(TimeoutError):
        dashboard.suggest_view_plan("Show evidence", dashboard.evidence_snapshot_id(packages))


def test_view_plan_rejects_evidence_changed_during_model_call(monkeypatch):
    packages = [{"id": "F-19dcac5d9c", "rewards": [1, 0], "trials": []}]
    monkeypatch.setattr(dashboard, "saved_runs", lambda: [{"report": {"package_rewards": packages}}])
    snapshot = dashboard.evidence_snapshot_id(packages)
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, _limit):
            packages[0]["rewards"][1] = 0.5
            return json.dumps({"response": '{"scope":"echo","components":["task_detail"]}'}).encode()
    monkeypatch.setattr(dashboard, "open_local_model", lambda request, timeout: Response())
    with pytest.raises(dashboard.StaleEvidence):
        dashboard.suggest_view_plan("Show echo", snapshot)


def test_plan_failures_do_not_block_manual_evidence(monkeypatch):
    packages = [{"id": "F-19dcac5d9c", "rewards": [1, 0], "trials": []}]
    snapshot = dashboard.evidence_snapshot_id(packages)
    captured = [{"id": "saved-click-validation", "preset": "click-captured",
                 "report": {"snapshot_id": snapshot, "package_rewards": packages}}]
    monkeypatch.setattr(dashboard, "saved_runs", lambda: captured)
    monkeypatch.setattr(dashboard, "runs", lambda: captured)
    monkeypatch.setattr(dashboard, "open_local_model", lambda request, timeout: (_ for _ in ()).throw(TimeoutError()))
    server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
    origin = f"http://127.0.0.1:{server.server_port}"
    headers = {"Origin": origin, "Content-Type": "application/json"}
    try:
        connection.request("POST", "/api/evidence-plan", json.dumps({"question": "show echo", "snapshot": "0" * 64}), headers)
        response = connection.getresponse()
        assert response.status == 409
        response.read()
        connection.request("POST", "/api/evidence-plan", json.dumps({"question": "show echo", "snapshot": snapshot}), headers)
        response = connection.getresponse()
        assert response.status == 503
        response.read()
        connection.request("GET", "/api/runs")
        response = connection.getresponse()
        assert response.status == 200
        assert json.loads(response.read())["runs"][0]["report"]["package_rewards"] == packages
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_preauthorized_snapshot_refreshes_without_server_restart(monkeypatch, tmp_path):
    audit = tmp_path / "audit.json"
    index = tmp_path / "trusted-audits.json"
    def fixture(regression_passes):
        return json.dumps({
            "input_commit": dashboard.COMMIT, "technical_packages_verified": 1,
            "trials_verified": 2, "infrastructure_errors": 0,
            "packages": [{"feature": "F-19dcac5d9c", "trials": [
                {"case": "oracle", "reward": 1, "feature_passes": 2, "regression_passes": 10,
                 "test_counts": {"tests": 12, "skipped": 0}},
                {"case": "semantic:bad", "reward": 0, "feature_passes": 1,
                 "regression_passes": regression_passes, "test_counts": {"tests": 12, "skipped": 0}},
            ]}],
        }).encode()
    first, second = fixture(7), fixture(6)
    first_hash = hashlib.sha256(first).hexdigest()
    index.write_text(json.dumps({"version": 1, "sha256": [first_hash, hashlib.sha256(second).hexdigest()]}))
    audit.write_bytes(first)
    monkeypatch.setattr(dashboard, "SAVED", audit)
    monkeypatch.setattr(dashboard, "SAVED_SHA256", first_hash)
    monkeypatch.setattr(dashboard, "TRUSTED_MANIFEST", index)
    monkeypatch.setattr(dashboard, "TRUSTED_MANIFEST_SHA256", hashlib.sha256(index.read_bytes()).hexdigest())
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard, "RUNS", tmp_path / "no-runs")
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, _limit):
            return b'{"response":"{\\"scope\\":\\"echo\\",\\"components\\":[\\"regression_comparison\\",\\"task_detail\\"]}"}'
    monkeypatch.setattr(dashboard, "open_local_model", lambda request, timeout: Response())
    server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
    headers = {"Origin": f"http://127.0.0.1:{server.server_port}", "Content-Type": "application/json"}
    def get_report():
        connection.request("GET", "/api/runs")
        response = connection.getresponse()
        assert response.status == 200
        return json.loads(response.read())["runs"][0]["report"]
    def ask(snapshot):
        connection.request("POST", "/api/evidence-plan", json.dumps({"question": "Which broke existing behavior?", "snapshot": snapshot}), headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    try:
        before = get_report()
        assert before["package_rewards"][0]["trials"][1]["regression_passes"] == 7
        assert ask(before["snapshot_id"])[0] == 200
        replacement = tmp_path / "next.json"
        replacement.write_bytes(second)
        replacement.replace(audit)
        after = get_report()
        assert after["package_rewards"][0]["trials"][1]["regression_passes"] == 6
        assert after["snapshot_id"] != before["snapshot_id"]
        assert ask(before["snapshot_id"])[0] == 409
        status, plan = ask(after["snapshot_id"])
        assert status == 200 and plan["snapshot"] == after["snapshot_id"]
        assert plan["components"] == ["regression_comparison", "task_detail"]
        index.write_text(json.dumps({"version": 1, "sha256": [hashlib.sha256(second).hexdigest()]}))
        assert dashboard.saved_runs() == []  # An altered index cannot grant trust.
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_invalid_or_unknown_counts_are_not_shown_as_zero(monkeypatch, tmp_path):
    audit = tmp_path / "audit.json"
    data = {"input_commit": dashboard.COMMIT, "technical_packages_verified": 1,
            "trials_verified": 1, "infrastructure_errors": 0,
            "packages": [{"feature": "F-19dcac5d9c", "trials": [
                {"case": "oracle", "reward": 1, "feature_passes": 2,
                 "regression_passes": None, "test_counts": {"tests": 12, "skipped": 0}}]}]}
    audit.write_text(json.dumps(data))
    monkeypatch.setattr(dashboard, "SAVED", audit)
    monkeypatch.setattr(dashboard, "SAVED_SHA256", hashlib.sha256(audit.read_bytes()).hexdigest())
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    assert dashboard.saved_runs() == []

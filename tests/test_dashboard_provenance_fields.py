"""Evidence identifiers shown in the local dashboard must remain bounded data."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location(
    "forgebench_dashboard_provenance", Path(__file__).resolve().parents[1] / "web" / "server.py"
)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


@pytest.mark.parametrize(
    ("task", "digest", "expected_task", "expected_digest"),
    [
        ("click-echo_123", "sha256:" + "a" * 64, "click-echo_123", "sha256:" + "a" * 64),
        ("../../private/file", "https://example.invalid/private", None, None),
        (None, "sha256:" + "A" * 64, None, None),
        ("x" * 161, "sha256:" + "f" * 63, None, None),
    ],
)
def test_saved_provenance_is_allowlisted(monkeypatch, tmp_path, task, digest, expected_task, expected_digest):
    audit = tmp_path / "audit.json"
    payload = {
        "input_commit": dashboard.COMMIT,
        "technical_packages_verified": 1,
        "trials_verified": 1,
        "infrastructure_errors": 0,
        "packages": [{
            "feature": "F-echo", "task": task, "harbor_export_digest": digest,
            "trials": [{"case": "oracle", "reward": 1, "feature_passes": 2,
                        "regression_passes": 10, "test_counts": {"tests": 12, "skipped": 0}}],
        }],
    }
    audit.write_text(json.dumps(payload))
    monkeypatch.setattr(dashboard, "SAVED", audit)
    monkeypatch.setattr(dashboard, "SAVED_SHA256", hashlib.sha256(audit.read_bytes()).hexdigest())
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    result = dashboard.saved_runs()[0]["report"]["package_rewards"][0]
    assert result["task_id"] == expected_task
    assert result["export_digest"] == expected_digest
    assert result["trials"][0]["reward"] == 1


def test_authorized_audit_can_be_read_without_original_ssd(monkeypatch, tmp_path):
    audit = tmp_path / "captured.json"
    payload = {"input_commit": dashboard.COMMIT, "technical_packages_verified": 1,
               "trials_verified": 1, "infrastructure_errors": 0,
               "packages": [{"feature": "F-echo", "trials": [{"case": "oracle", "reward": 1,
                   "feature_passes": 2, "regression_passes": 10,
                   "test_counts": {"tests": 12, "skipped": 0}}]}]}
    audit.write_text(json.dumps(payload))
    monkeypatch.setattr(dashboard, "SAVED", audit)
    monkeypatch.setattr(dashboard, "SAVED_SHA256", hashlib.sha256(audit.read_bytes()).hexdigest())
    monkeypatch.setattr(dashboard, "storage_ready", lambda: False)
    assert dashboard.saved_runs()[0]["report"]["trials"] == 1
    audit.write_text(json.dumps({**payload, "infrastructure_errors": 1}))
    assert dashboard.saved_runs() == []

"""Exercise the Harbor export boundary with a tiny local fixture, without Docker or Harbor."""

import hashlib
import json
import os
import subprocess
import tomllib

from forgebench.harbor import exporter
from forgebench.tasks import package

TASK_ID = "toy__F-0123456789__format-label"
FEATURE_PATH = "tests/test_label.py"
BASE_PATH = "tests/test_existing.py"
FEATURE = "tests.test_label::test_label_is_uppercase"
REGRESSION = "tests.test_existing::test_keep_default"
LABEL_BEFORE = b'def label(name):\n    return name\n'
LABEL_AFTER = b'def label(name):\n    return name.upper()\n'
DEFAULT_TEST = b'from labels import label\n\ndef test_keep_default():\n    assert label("") == ""\n'
FEATURE_TEST = b'from labels import label\n\ndef test_label_is_uppercase():\n    assert label("tea") == "TEA"\n'
SUITE = "cd /work && python -m pytest --junitxml=/out/junit/results.xml tests/"


def _git(repo, *args):
    # Isolate fixture creation from user configuration, signing and hooks.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(
        [
            "git", "-C", str(repo), "-c", "user.name=ForgeBench Fixture",
            "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=" + os.devnull, "-c", "core.autocrlf=false",
            *args,
        ],
        check=True, capture_output=True, env=env,
    ).stdout


def _put(root, relative, value):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _make_inputs(tmp_path):
    repo = tmp_path / "checkout"
    repo.mkdir()
    _git(repo, "init", "-q", "--object-format=sha1")
    lock = b"version = 1\n"
    for rel, data in {
        "labels.py": LABEL_BEFORE,
        BASE_PATH: DEFAULT_TEST,
        "uv.lock": lock,
        "LICENSE": b"Synthetic test fixture, offered under CC0-1.0.\n",
    }.items():
        _put(repo, rel, data)
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "Fixture baseline")
    commit = _git(repo, "rev-parse", "HEAD").decode().strip()

    _put(repo, "labels.py", LABEL_AFTER)
    reference = _git(repo, "diff", "HEAD", "--", "labels.py")
    _put(repo, FEATURE_PATH, FEATURE_TEST)
    _git(repo, "add", FEATURE_PATH)
    tests_patch = _git(repo, "diff", "--cached", "HEAD", "--", FEATURE_PATH)

    # Move the checkout beyond the input commit so the export must honor its pin.
    _put(repo, "labels.py", b'def label(name):\n    return "new checkout tip"\n')
    _git(repo, "add", "labels.py")
    _git(repo, "commit", "-qm", "Newer checkout tip")

    feature = {
        "id": "F-0123456789", "name": "Format a label", "pattern": "format-label",
        "family": "labels", "entity": "Label",
    }
    task = {
        "schema": "forgebench.task", "schema_version": "1.0.0",
        "engine": {"name": "forgebench-tasks", "version": "0.1.0", "adapter": "fixture"},
        "task_id": TASK_ID, "verdict": "accepted", "failed_checks": [],
        "repository": {
            "url": repo.as_uri(), "commit": commit, "snapshot_id": "fixture",
            "phase2_manifest_sha256": _sha(b"synthetic manifest"),
            "phase3_features_sha256": _sha(b"synthetic features"),
        },
        "feature": feature,
        "spec": {
            "title": "Format a label", "problem_statement": "Display labels in a consistent uppercase style.",
            "interface": {"method": "label(name)"}, "requirements": ["Return the supplied label in uppercase."],
            "acceptance_criteria": [{
                "id": "AC1", "given": "A lowercase label", "when": "Formatting tea",
                "then": "The result is TEA", "source": "fixture",
            }],
            "non_functional": [], "edge_cases": ["An empty label stays empty."],
            "out_of_scope": ["Changing callers."], "preserve": ["The function signature."],
            "decisions": [], "source_feature": feature,
        },
        "spec_file": "spec.md", "environment": "environment/environment.json",
        "commands": {
            "setup": [], "apply_reference": "git apply reference.patch", "apply_tests": "git apply tests.patch",
            "feature_tests": "python -m pytest tests/test_label.py", "full_suite": SUITE,
            "container": "Not executed by this export fixture.",
        },
        "reference": {"patch": "reference.patch", "sha256": _sha(reference), "files": ["labels.py"], "edits": []},
        "tests": {
            "patch": "tests.patch", "sha256": _sha(tests_patch), "files": [FEATURE_PATH],
            "framework": "pytest", "selection": [FEATURE_PATH], "acceptance_map": {"AC1": [FEATURE]},
            "kinds": {"test_label_is_uppercase": "feature"}, "fail_to_pass": [FEATURE],
            "justified_base_passes": {}, "pass_to_pass_count": 1, "pass_to_pass_file": "validation/pass_to_pass.json",
        },
        "validation": {
            "report": "validation/report.json", "report_md": "validation/report.md",
            "mutants": "validation/mutants.json",
            "mutation": {"score": 1, "killed": 1, "survived": 0, "invalid": 0, "equivalent": 0,
                         "semantic_killed": 1, "semantic_valid": 1},
            "checks": [],
        },
    }
    pkg = tmp_path / "package"
    for rel, data in {
        "task.json": task, "spec.md": b"# Format a label\n",
        "reference.patch": reference, "tests.patch": tests_patch, f"tests/{FEATURE_PATH}": FEATURE_TEST,
        "environment/Dockerfile": b"FROM python:3.14-slim@sha256:" + b"0" * 64 + b"\nCOPY . .\n",
        "environment/environment.json": {
            "profile": {"name": "python-uv", "language": "python"},
            "lockfiles": [{"path": "uv.lock", "sha256": _sha(lock)}],
        },
        "validation/report.json": {"verdict": {"verdict": "accepted"}},
        "validation/mutants.json": {"mutants": []},
        "validation/pass_to_pass.json": [REGRESSION],
        "validation/runs/reference-full/results.json": {
            "results": {FEATURE: {"outcome": "passed"}, REGRESSION: {"outcome": "passed"}},
        },
    }.items():
        _put(pkg, rel, data)
    return repo, commit, pkg


def test_harbor_export_preserves_pinned_source_solution_and_required_tests(tmp_path):
    repo, commit, pkg = _make_inputs(tmp_path)
    assert package.check_package(pkg) == []

    result = exporter.export(pkg, [repo], tmp_path / "exports")
    task = tmp_path / "exports" / TASK_ID
    cfg = tomllib.loads((task / "task.toml").read_text())
    assert cfg["metadata"]["commit"] == result["repository"]["commit"] == commit
    assert cfg["artifacts"][0]["source"] == "/app"
    assert cfg["agent"]["user"] == "agent"
    assert cfg["verifier"]["environment_mode"] == "separate"

    for rel in (
        "instruction.md", "environment/Dockerfile", "tests/Dockerfile", "tests/test.sh",
        "solution/solve.sh", "LICENSES/LICENSE", "LICENSES/NOTICE.md", "forgebench.json",
    ):
        assert (task / rel).is_file(), rel

    assert (task / "environment/app/labels.py").read_bytes() == LABEL_BEFORE
    assert not (task / "environment/app" / FEATURE_PATH).exists()
    assert (task / "solution/files/labels.py").read_bytes() == LABEL_AFTER
    patch = (task / "solution/reference.patch").read_bytes()
    assert patch == (pkg / "reference.patch").read_bytes()
    assert _sha(patch) == result["package"]["reference_patch_sha256"] == result["files"]["solution/reference.patch"]
    assert _sha((pkg / "tests.patch").read_bytes()) == result["package"]["tests_patch_sha256"]
    assert (task / "tests/forgebench/base" / BASE_PATH).read_bytes() == DEFAULT_TEST
    assert (task / "tests/forgebench/feature" / FEATURE_PATH).read_bytes() == FEATURE_TEST
    assert set((task / "tests/forgebench/expected.tsv").read_text().splitlines()) == {
        f"feature\t{FEATURE}", f"regression\t{REGRESSION}",
    }
    assert result["validation"]["required_tests"] == {"feature": 1, "regression": 1}

"""Phase 5: Harbor exporter, environment generator, grader and validation helpers (no Docker needed).

The end-to-end test at the bottom exports a real validated package when one is available locally
(FORGEBENCH_PACKAGES / FORGEBENCH_FASTAPI_CHECKOUT) and runs `harbor lint` on it when Harbor is installed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from forgebench.harbor import environment as envgen
from forgebench.harbor import exporter, oracle
from forgebench.tasks import mutation, package, validate

PY_DF = """FROM python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
COPY --from=ghcr.io/astral-sh/uv:0.9.7@sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142 /uv /uvx /bin/
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH
WORKDIR /deps
COPY . .
RUN uv sync --frozen --no-install-workspace --package app && rm -rf /deps /root/.cache/uv
"""
MVN_DF = """FROM maven:3.9-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584
WORKDIR /seed
COPY src/ .
RUN chmod +x mvnw && ./mvnw -B -ntp verify
"""
PG = "pgvector/pgvector:pg16@sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6"


def py_env():
    return {"profile": {"name": "python-uv", "language": "python", "project_dir": "backend", "prestart": "scripts/prestart.sh"},
            "services": [{"image": PG, "alias": "db", "env": {"POSTGRES_DB": "app", "POSTGRES_USER": "postgres",
                                                              "POSTGRES_PASSWORD": "forgebench"}}],
            "test_env": {"PYTHONPATH": "/work/backend", "DATABASE_URL": "postgresql://postgres:forgebench@db:5432/app"},
            "lockfiles": [{"path": "uv.lock"}, {"path": "backend/pyproject.toml"}]}


def mvn_env():
    return {"profile": {"name": "maven-wrapper", "language": "java"}, "services": [], "test_env": {}, "lockfiles": []}


# --------------------------------------------------------------------------- environment generator
def test_dependency_recipe_is_reused_with_context_moved_under_deps():
    s = envgen.Stack(py_env(), PY_DF)
    r = s.deps_recipe()
    assert "COPY deps/ ." in r and "COPY . ." not in r
    assert r.replace("COPY deps/ .", "COPY . .") == PY_DF          # nothing else changes
    m = envgen.Stack(mvn_env(), MVN_DF).deps_recipe()
    assert "COPY deps/src/ ." in m and m.replace("COPY deps/src/ .", "COPY src/ .") == MVN_DF


@pytest.mark.parametrize("df", [PY_DF.replace("@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f", ""),
                                PY_DF.replace("uv:0.9.7@sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142", "uv:0.9.7")])
def test_unpinned_base_images_are_refused(df):
    with pytest.raises(envgen.EnvironmentError_, match="unpinned"):
        envgen.Stack(py_env(), df).deps_recipe()


def test_agent_image_is_non_root_and_holds_repo_but_no_tests():
    df = envgen.agent_dockerfile(envgen.Stack(py_env(), PY_DF), "t")
    assert "useradd --create-home --shell /bin/bash agent" in df
    assert df.index("install -d -o agent -g agent /app") < df.index("WORKDIR /app")   # /app itself is the agent's
    assert "COPY --chown=agent:agent app/ /app/" in df
    assert "PYTHONPATH=/app/backend" in df and "/work" not in df
    assert "tests" not in df.lower().replace("tests/", "")    # grading files never enter the agent image
    jdf = envgen.agent_dockerfile(envgen.Stack(mvn_env(), MVN_DF), "t")
    assert "chmod -R a+rwX /root/.m2" in jdf and "MAVEN_OPTS=-Dmaven.repo.local=/root/.m2/repository" in jdf


def test_verifier_image_bundles_grading_files_but_no_repository():
    df = envgen.verifier_dockerfile(envgen.Stack(py_env(), PY_DF), "t")
    assert "COPY deps/ ." in df
    assert "COPY test.sh /tests/test.sh" in df and "COPY forgebench/ /tests/forgebench/" in df   # Harbor: bundled tests
    assert "COPY app/" not in df


def test_compose_adds_pinned_healthchecked_sidecar():
    c = envgen.compose(envgen.Stack(py_env(), PY_DF))
    assert f"image: {PG}" in c and "condition: service_healthy" in c and "pg_isready" in c
    assert "privileged" not in c and "volumes" not in c
    assert envgen.compose(envgen.Stack(mvn_env(), MVN_DF)) is None


def test_suite_command_maps_sandbox_paths():
    s = envgen.Stack(py_env(), PY_DF)
    cmd = s.suite_command("mkdir -p /out/junit && cd /work/backend && pytest --junitxml=/out/junit/pytest.xml tests/", "/logs/v/fb")
    assert cmd == "mkdir -p /logs/v/fb/junit && cd /app/backend && pytest --junitxml=/logs/v/fb/junit/pytest.xml tests/"
    assert s.test_roots == ["backend/tests"]
    assert envgen.Stack(mvn_env(), MVN_DF).test_roots == ["src/test"]


def test_export_tree_keeps_lf_line_endings(tmp_path):
    repo = tmp_path / "r"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitattributes").write_text("* text=auto\n")
    (repo / "a.py").write_bytes(b"x = 1\ny = 2\n")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c"], check=True)
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    envgen.export_tree(repo, sha, tmp_path / "out")
    assert (tmp_path / "out" / "a.py").read_bytes() == b"x = 1\ny = 2\n"
    assert envgen.has_commit(repo, sha) and not envgen.has_commit(repo, "0" * 40)


# --------------------------------------------------------------------------- graders
JUNIT = """<?xml version="1.0"?><testsuites><testsuite>
<testcase classname="tests.test_a" name="test_feature_one"/>
<testcase classname="tests.test_a" name="test_feature_two"><failure message="assert 1 == 2"/></testcase>
<testcase classname="tests.test_old" name="test_kept"/>
<testcase classname="tests.test_old" name="test_extra"><error message="boom"/></testcase>
</testsuite></testsuites>"""


def _grade(tmp_path, expected: str, junit: str = JUNIT) -> dict:
    (tmp_path / "junit").mkdir()
    (tmp_path / "junit" / "r.xml").write_text(junit)
    (tmp_path / "expected.tsv").write_text(expected)
    grader = Path(exporter.__file__).parent / "templates" / "evaluate.py"
    subprocess.run([sys.executable, str(grader), str(tmp_path / "expected.tsv"), str(tmp_path / "junit"), str(tmp_path)],
                   check=True)
    return {"reward": (tmp_path / "reward.txt").read_text().strip(),
            "result": json.loads((tmp_path / "forgebench" / "result.json").read_text())}


def test_grader_rewards_only_when_every_required_test_passes(tmp_path):
    g = _grade(tmp_path, "feature\ttests.test_a::test_feature_one\nregression\ttests.test_old::test_kept\n")
    assert g["reward"] == "1"
    assert g["result"]["unrequired_failures"] == ["tests.test_a::test_feature_two", "tests.test_old::test_extra"]


def test_grader_fails_on_a_failing_feature_test(tmp_path):
    g = _grade(tmp_path, "feature\ttests.test_a::test_feature_two\nregression\ttests.test_old::test_kept\n")
    assert g["reward"] == "0" and g["result"]["feature"]["not_passed"][0]["outcome"] == "failed"


def test_grader_fails_when_a_required_test_is_missing(tmp_path):
    g = _grade(tmp_path, "feature\ttests.test_a::test_feature_one\nregression\ttests.test_old::test_removed_by_agent\n")
    assert g["reward"] == "0" and g["result"]["regression"]["not_passed"][0]["outcome"] == "missing"


def test_grader_fails_without_reports(tmp_path):
    g = _grade(tmp_path, "feature\ttests.test_a::test_feature_one\n", junit="not xml")
    assert g["reward"] == "0"


def test_verifier_script_defaults_to_zero_and_restores_tests():
    t = (Path(exporter.__file__).parent / "templates" / "test.sh").read_text()
    assert t.index('echo 0 > "$V/reward.txt"') < t.index("@@SUITE_COMMAND@@")
    assert 'rm -rf "/app/$root"' in t and "/tests/forgebench/base/" in t
    assert "\r" not in t


# --------------------------------------------------------------------------- oracle helpers
def test_clean_env_strips_credentials(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "x")
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setenv("LLM_API_KEY", "x")
    monkeypatch.setenv("FORGEBENCH_TMP", "D:/tmp")
    e = oracle.clean_env()
    assert not {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "LLM_API_KEY"} & set(e)
    assert e["PYTHONUTF8"] == "1" and e["TMP"] == "D:/tmp"
    assert "GITHUB_TOKEN" not in e         # anything token-like is dropped too


def test_defect_variant_changes_only_the_solution(tmp_path):
    task = tmp_path / "t"
    (task / "solution" / "files" / "app").mkdir(parents=True)
    (task / "solution" / "files" / "app" / "x.py").write_text("if title:\n    q = q.where(a)\n")
    (task / "tests").mkdir()
    (task / "tests" / "test.sh").write_text("t")
    d = {"path": "app/x.py", "original": "q = q.where(a)", "mutated": " q = q ", "description": "drop the filter"}
    v = oracle.defect_variant(task, d, tmp_path / "v")
    assert (v / "solution" / "files" / "app" / "x.py").read_text() == "if title:\n    q = q\n"
    assert (task / "solution" / "files" / "app" / "x.py").read_text() == "if title:\n    q = q.where(a)\n"
    assert (v / "tests" / "test.sh").read_text() == "t"
    amb = {**d, "original": "q"}
    assert oracle.defect_variant(task, amb, tmp_path / "v2") is None       # ambiguous anchor: skipped, not guessed


def test_defect_variant_formats_java_like_a_developer(tmp_path):
    task = tmp_path / "t"
    (task / "solution" / "files").mkdir(parents=True)
    (task / "solution" / "files" / "A.java").write_bytes(b"if (a || b) {}\n")
    (task / "solution" / "solve.sh").write_bytes(b"#!/bin/bash\ncp -R /solution/files/. /app/\n")
    (task / "environment" / "app").mkdir(parents=True)
    (task / "environment" / "app" / "pom.xml").write_text("<plugin>spring-javaformat-maven-plugin</plugin>")
    d = {"path": "A.java", "original": "a ||", "mutated": "", "description": "drop a"}
    v = oracle.defect_variant(task, d, tmp_path / "v")
    assert v and (v / "solution" / "solve.sh").read_bytes().endswith(b"spring-javaformat:apply\n")
    assert (task / "solution" / "solve.sh").read_bytes().endswith(b"/app/\n")       # the real task is untouched


def test_defect_variant_uses_recorded_sites(tmp_path):
    task = tmp_path / "t"
    (task / "solution" / "files").mkdir(parents=True)
    src = "if title:\n    a()\nif title:\n    b()\n"
    (task / "solution" / "files" / "x.py").write_bytes(src.encode())
    last = src.rindex("if title:")
    d = {"path": "x.py", "original": "if title:", "mutated": "if False:", "description": "only the last branch",
         "spans": [[last, last + len("if title:")]]}
    v = oracle.defect_variant(task, d, tmp_path / "v")
    assert (v / "solution" / "files" / "x.py").read_text() == "if title:\n    a()\nif False:\n    b()\n"
    assert oracle.defect_variant(task, {**d, "spans": [[0, 3]]}, tmp_path / "v2") is None   # sites do not match


# --------------------------------------------------------------------------- Phase 4.5 hardening
def test_mutation_sites_are_limited_to_changed_tokens():
    patch = ("diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1,2 +1,6 @@\n"
             "-def f(skip: int = 0, limit: int = 100):\n"
             "+def f(\n+    skip: int = 0,\n+    limit: int = 100,\n+    title: str | None = None,\n+):\n"
             "     pass\n")
    spans = mutation.changed_spans(patch, lambda p: False)
    text = "def f(\n    skip: int = 0,\n    limit: int = 100,\n    title: str | None = None,\n):\n    pass\n"
    muts, _ = mutation.generate({"a.py": text}, mutation.added_lines(patch, lambda p: False), "python", spans)
    assert not any("101" in m.mutated for m in muts)          # the unchanged default is not mutated
    unrestricted, _ = mutation.generate({"a.py": text}, mutation.added_lines(patch, lambda p: False), "python")
    assert any("101" in m.mutated for m in unrestricted)


@pytest.mark.parametrize("msg,outcome,mode", [
    ("assert 200 == 400  +  where 200 = <Response [200 OK]>.status_code", "failed", "http-status"),
    ("Status expected:<200> but was:<404>", "failed", "http-status"),
    ("AssertionError: assert [1] == [2]", "failed", "assertion"),
    ("Expecting code to raise a throwable.", "failed", "assertion"),
    ("RuntimeError: StaticFiles directory '/work/backend/app/frontend' does not exist.", "failed", "exception"),
    ("fixture 'x' not found", "error", "error"),
    ("", "failed", "unknown")])
def test_fail_to_pass_failure_modes(msg, outcome, mode):
    assert validate.failure_mode({"outcome": outcome, "message": msg}) == mode


def test_governance_marks_invented_rules_and_pending_review():
    spec = {"decisions": [{"topic": "match", "choice": "c", "basis": "phase3 rule"},
                          {"topic": "unknown owner", "choice": "c", "basis": "repository convention (OwnerController)"},
                          {"topic": "flash", "choice": "c", "basis": "adapter: mirrors create/update"}]}
    g = package.governance(spec, {"pattern": "uniqueness-rule"})
    assert g["rule_origins"] == {"match": "invented", "unknown owner": "upstream", "flash": "inferred"}
    assert g["spec_review"]["status"] == "pending" and g["changes_existing_behaviour"] and not g["publishable"]


# --------------------------------------------------------------------------- end to end (local data only)
PKGS = Path(os.environ.get("FORGEBENCH_PACKAGES", r"D:\sideproject\tool-builds\phase5\packages"))
FASTAPI = Path(os.environ.get("FORGEBENCH_FASTAPI_CHECKOUT", r"D:\sideproject\tool-builds\phase2\final\_work\fastapi\checkout"))


def _pinned_fastapi_package():
    for d in sorted(PKGS.glob("fastapi-template__*")) if PKGS.exists() else []:
        if (d / "task.json").exists() and "@sha256:" in (d / "environment" / "Dockerfile").read_text("utf-8"):
            return d
    return None


@pytest.mark.skipif(_pinned_fastapi_package() is None or not FASTAPI.exists(), reason="no pinned package / checkout locally")
def test_export_end_to_end(tmp_path):
    pkg = _pinned_fastapi_package()
    meta = exporter.export(pkg, [FASTAPI], tmp_path)
    t = tmp_path / pkg.name
    cfg = tomllib.loads((t / "task.toml").read_text("utf-8"))
    assert cfg["schema_version"] == "1.4" and cfg["verifier"]["environment_mode"] == "separate"
    assert cfg["agent"]["user"] == "agent" and cfg["artifacts"][0]["source"] == "/app"
    for rel in ("instruction.md", "environment/Dockerfile", "environment/docker-compose.yaml", "solution/solve.sh",
                "tests/test.sh", "tests/Dockerfile", "tests/forgebench/expected.tsv", "LICENSES/LICENSE", "LICENSES/NOTICE.md"):
        assert (t / rel).is_file(), rel
    instr = (t / "instruction.md").read_text("utf-8")
    for name in json.loads((pkg / "task.json").read_text("utf-8"))["tests"]["kinds"]:
        assert name not in instr                                  # no test names leak into the instruction
    for p in t.rglob("*.sh"):
        assert b"\r" not in p.read_bytes()
    exp = (t / "tests" / "forgebench" / "expected.tsv").read_text("utf-8").splitlines()
    assert meta["validation"]["required_tests"]["feature"] == sum(1 for x in exp if x.startswith("feature\t")) > 0
    # the solution is exactly the reference patch applied to the starting tree
    rec = json.loads((t / "forgebench.json").read_text("utf-8"))
    assert all(k.startswith(("solution/", "tests/", "environment/", "LICENSES/")) or "/" not in k for k in rec["files"])
    harbor = oracle.DEFAULT_HARBOR
    if harbor.exists():
        lint = oracle.lint(t)
        assert lint["passed"], lint

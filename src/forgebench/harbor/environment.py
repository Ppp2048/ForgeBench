"""Environment generator: Harbor agent and verifier images from a validated package's dependency recipe.

Both images start from the package's own `environment/Dockerfile` (the digest-pinned dependency recipe the task was
validated with), so the language, framework version, package manager, system and test dependencies are exactly the
validated ones. Only the build-context paths change (`COPY . .` -> `COPY deps/ .`), and the copied files are
byte-identical to ForgeBench's own build context, so Docker can reuse the validated layers.

* agent image    = dependency recipe + the repository at the starting commit in /app, owned by a non-root user
* verifier image = dependency recipe only; the agent's /app arrives as a Harbor artifact and the grading files
                   are uploaded to /tests by Harbor after the agent has finished (separate verifier environment)
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

from ..tasks.profiles import UV_EDITABLE_INSTALL

AGENT_USER = "agent"
APP = "/app"

# Build outputs and caches an agent may leave behind; never collected, never graded.
ARTIFACT_EXCLUDES = ["target", "node_modules", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                     "*.pyc", ".gradle", "build/tmp"]


class EnvironmentError_(RuntimeError):
    pass


# --------------------------------------------------------------------------- repository tree
def export_tree(checkout: Path, commit: str, dest: Path) -> None:
    """The starting commit's tree, byte for byte (no .git; no CRLF conversion, whatever core.autocrlf says)."""
    # text=auto files are stored with LF; force LF on the way out, as a Linux checkout (and ForgeBench's clones) has it
    p = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "-C", str(checkout), "archive",
                        "--format=tar", commit],
                       capture_output=True)
    if p.returncode != 0:
        raise EnvironmentError_(f"git archive {commit[:12]} failed in {checkout}: {p.stderr.decode(errors='replace')[-500:]}")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tf:
        tf.extractall(dest, filter="data")


def has_commit(checkout: Path, commit: str) -> bool:
    p = subprocess.run(["git", "-C", str(checkout), "cat-file", "-e", f"{commit}^{{commit}}"], capture_output=True)
    return p.returncode == 0


# --------------------------------------------------------------------------- profile facts
class Stack:
    """What the exporter needs to know about a package's stack, read from environment/environment.json."""

    def __init__(self, env: dict, dockerfile: str):
        self.env, self.dockerfile = env, dockerfile
        prof = env["profile"]
        self.name = prof["name"]
        if self.name == "python-uv":
            self.project_dir = prof.get("project_dir") or "."
            self.test_roots = [f"{self.project_dir}/tests".lstrip("./") if self.project_dir != "." else "tests"]
            self.cleanup = []
            self.grader = "python"
        elif self.name == "maven-wrapper":
            self.project_dir = "."
            self.test_roots = ["src/test"]
            self.cleanup = ["target"]        # stale build output from the agent is never reused
            self.grader = "java"
        else:
            raise EnvironmentError_(f"no Harbor environment generator for profile {self.name!r}")
        self.services = env.get("services", [])
        self.test_env = {k: _to_app(v) for k, v in env.get("test_env", {}).items()}

    def deps_recipe(self) -> str:
        """The validated dependency recipe with its build-context paths moved under deps/."""
        if self.name == "python-uv":
            new, n = re.subn(r"(?m)^COPY \. \.$", "COPY deps/ .", self.dockerfile)
        else:
            new, n = re.subn(r"(?m)^COPY src/ \.$", "COPY deps/src/ .", self.dockerfile)
        if n != 1:
            raise EnvironmentError_("unexpected dependency recipe: cannot locate its build-context COPY line")
        if re.search(r"(?m)^FROM\s+(?!\S+@sha256:[0-9a-f]{64})", new) or re.search(r"COPY --from=(?!\S+@sha256:)", new):
            raise EnvironmentError_("dependency recipe has an unpinned base image; re-validate the package with pinned "
                                    "images first (Phase 4.5 decision D8)")
        return new.rstrip("\n") + "\n"

    def deps_context(self, tree: Path, dest: Path) -> None:
        """Files the dependency recipe copies, identical to ForgeBench's own image build context."""
        dest.mkdir(parents=True, exist_ok=True)
        if self.name == "python-uv":
            for lf in self.env["lockfiles"]:
                (dest / lf["path"]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(tree / lf["path"], dest / lf["path"])
            # ForgeBench's context also held the recipe itself; keeping it makes `COPY deps/ .` hit the same cache
            (dest / "Dockerfile.forgebench").write_text(self.dockerfile, encoding="utf-8", newline="\n")
        else:
            shutil.copytree(tree, dest / "src", ignore=shutil.ignore_patterns(".git", "target"), dirs_exist_ok=True)

    def base_images(self) -> list[str]:
        refs = re.findall(r"(?m)^FROM\s+(\S+)", self.dockerfile) + re.findall(r"COPY --from=(\S+)", self.dockerfile)
        return refs + [s["image"] for s in self.services]

    def suite_command(self, recorded: str, out: str) -> str:
        """The validated full-suite command with ForgeBench's sandbox paths mapped to Harbor's."""
        cmd = _to_app(recorded)
        return re.sub(r"(?<![\w.])/out(?=[/\s]|$)", out, cmd)


def _to_app(s: str) -> str:
    return re.sub(r"(?<![\w.])/work(?=[/\s:'\"]|$)", APP, s)


# --------------------------------------------------------------------------- Dockerfiles and compose
def _env_line(env: dict) -> str:
    if not env:
        return ""
    return "ENV " + " ".join(f"{k}={_q(v)}" for k, v in sorted(env.items())) + "\n"


def _q(v: str) -> str:
    v = str(v)
    return v if re.fullmatch(r"[\w./:@=+,-]+", v) else '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def agent_dockerfile(stack: Stack, task_id: str) -> str:
    lines = [f"# Agent environment for ForgeBench task {task_id} (generated; see README.md).",
             "# Dependency recipe validated by ForgeBench, base images pinned by digest:",
             stack.deps_recipe().rstrip("\n"),
             "", "# Task layer: the repository at the starting commit, owned by a non-root user."]
    if stack.name == "maven-wrapper":
        # the offline Maven repository and wrapper distribution were resolved as root at build time
        lines += ["RUN chmod 755 /root && chmod -R a+rwX /root/.m2",
                  "ENV MAVEN_USER_HOME=/root/.m2 MAVEN_OPTS=-Dmaven.repo.local=/root/.m2/repository"]
    # /app itself must belong to the agent (COPY --chown only covers what it copies): builds write target/, caches, ...
    lines += [f"RUN useradd --create-home --shell /bin/bash {AGENT_USER} && install -d -o {AGENT_USER} -g {AGENT_USER} {APP}",
              _env_line({**stack.test_env, "CI": "1"}).rstrip("\n"),
              f"WORKDIR {APP}",
              f"COPY --chown={AGENT_USER}:{AGENT_USER} app/ {APP}/"]
    if stack.env["profile"].get("editable_project"):
        lines.append(f"RUN {UV_EDITABLE_INSTALL}")
    return "\n".join(x for x in lines if x is not None) + "\n"


def verifier_dockerfile(stack: Stack, task_id: str) -> str:
    lines = [f"# Verifier environment for ForgeBench task {task_id} (generated; see README.md).",
             "# Same validated dependency recipe as the agent image. Harbor 0.27 treats a tests/Dockerfile as bundling",
             "# the tests: the grading files are baked into this image (never into the agent's), and the agent's /app",
             "# arrives as an artifact after the agent has finished.",
             stack.deps_recipe().rstrip("\n"),
             _env_line({**stack.test_env, "CI": "1", "PYTHONDONTWRITEBYTECODE": "1"}).rstrip("\n"),
             "COPY test.sh /tests/test.sh",
             "COPY forgebench/ /tests/forgebench/",
             "RUN chmod 755 /tests/test.sh",
             f"WORKDIR {APP}"]
    return "\n".join(lines) + "\n"


def compose(stack: Stack) -> str | None:
    """docker-compose.yaml adding the stack's services as sidecars of Harbor's reserved `main` service."""
    if not stack.services:
        return None
    L = ["# Service sidecars for ForgeBench (generated). Harbor defines `main` (built from Dockerfile);",
         "# images are pinned by digest and reached by service name.", "services:", "  main:", "    depends_on:"]
    for s in stack.services:
        L += [f"      {s['alias']}:", "        condition: service_healthy"]
    for s in stack.services:
        L += [f"  {s['alias']}:", f"    image: {s['image']}", "    environment:"]
        L += [f"      {k}: {_yaml_str(v)}" for k, v in sorted(s.get("env", {}).items())]
        if "postgres" in s["image"] or "pgvector" in s["image"]:
            user = s.get("env", {}).get("POSTGRES_USER", "postgres")
            db = s.get("env", {}).get("POSTGRES_DB", "postgres")
            L += ["    healthcheck:", f'      test: ["CMD", "pg_isready", "-U", "{user}", "-d", "{db}"]',
                  "      interval: 2s", "      timeout: 5s", "      retries: 60"]
    return "\n".join(L) + "\n"


def _yaml_str(v) -> str:
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'

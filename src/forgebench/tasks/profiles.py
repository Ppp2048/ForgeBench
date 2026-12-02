"""Environment profiles: how a stack's dependencies are installed (in an image build, the only networked
step), which services it needs, and how its native test runner is invoked and its results collected."""

from __future__ import annotations

import hashlib
import re
import shlex
import shutil
import tomllib
from pathlib import Path

from .sandbox import Service

# Base images are pinned by digest (Phase 4.5 decision D8). Each digest is the one the Phase 4 images were
# built on (BuildKit build logs, the local image store, or `docker buildx history inspect` for maven), so pinning
# changes the recipe text but not what is built. Tags are kept for readability.
POSTGRES = "pgvector/pgvector:pg16@sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6"
PY_BASE = "python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f"
UV_IMAGE = "ghcr.io/astral-sh/uv:0.9.7@sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142"
UV_EDITABLE_INSTALL = "/bin/uv pip install --python /opt/venv/bin/python --offline --no-deps --no-build-isolation -e ."
FLIT_CORE = "flit-core==3.12.0"
MAVEN_BASE = "maven:3.9-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584"
# Python bases a repository may ask for (its own Dockerfile `FROM python:X.Y...`); only digest-pinned ones are offered
PY_BASES = {
    "3.14": PY_BASE,
    "3.12": "python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b",
}


def _sha(*parts: bytes) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p)
    return h.hexdigest()


class Profile:
    name = "base"
    language = None
    test_layout = None

    def __init__(self, ix, slug: str):
        self.ix, self.slug = ix, slug

    # dependency image -------------------------------------------------------------------------
    def image_spec(self, base_tree: Path, ctx: Path) -> tuple[str, str]:
        raise NotImplementedError

    def services(self) -> list[Service]:
        return []

    def env(self) -> dict:
        return {}

    def test_script(self, selection: list[str] | None) -> str:
        raise NotImplementedError

    def versions_script(self) -> str:
        raise NotImplementedError

    def excluded_tests(self, tree: Path) -> list[dict]:
        return []

    def lockfiles(self, tree: Path) -> list[dict]:
        out = []
        for rel in self.lockfile_paths:
            p = tree / rel
            if p.exists():
                out.append({"path": rel, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
        return out

    def to_json(self) -> dict:
        return {"name": self.name, "language": self.language}


class PythonUv(Profile):
    """uv workspace with a lockfile; optional Postgres; alembic migrations applied before tests."""
    name = "python-uv"
    language = "python"

    def __init__(self, ix, slug, project_dir: str, needs_postgres: bool, migrate: bool, members: list[str],
                 prestart: str | None = None, test_env: dict | None = None, uv_root: str = "",
                 py_base: str = PY_BASE, env_example: str | None = None, source_dir: str | None = None,
                 editable_project: bool = False):
        super().__init__(ix, slug)
        self.project_dir, self.needs_postgres, self.migrate, self.members = project_dir, needs_postgres, migrate, members
        self.prestart, self.test_env = prestart, dict(test_env or {})
        # uv_root: directory holding uv.lock ("" = repository root, a workspace); otherwise a single uv project
        self.uv_root, self.py_base, self.env_example = uv_root, py_base, env_example
        self.source_dir = source_dir
        self.editable_project = editable_project
        pre = f"{uv_root}/" if uv_root else ""
        self.lockfile_paths = [f"{pre}uv.lock", f"{pre}pyproject.toml"] + [f"{m}/pyproject.toml" for m in members]

    def image_spec(self, base_tree: Path, ctx: Path) -> tuple[str, str]:
        files = [p for p in self.lockfile_paths if (base_tree / p).exists()]
        blobs = []
        for rel in files:
            (ctx / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(base_tree / rel, ctx / rel)
            blobs.append(rel.encode() + b"\0" + (base_tree / rel).read_bytes())
        pkg = self.project_dir.rsplit("/", 1)[-1]
        pkg_name = re.search(r'(?m)^name\s*=\s*"([^"]+)"', (base_tree / self.project_dir / "pyproject.toml").read_text("utf-8")).group(1)
        if self.uv_root:   # single (non-workspace) uv project in a subdirectory: dependencies only, not the project
            df = f"""FROM {self.py_base}
COPY --from={UV_IMAGE} /uv /uvx /bin/
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH=/opt/venv/bin:$PATH
WORKDIR /deps
COPY . .
RUN cd /deps/{self.uv_root} && uv sync --frozen --no-install-project && rm -rf /deps /root/.cache/uv
"""
            tag = f"forgebench-env-{self.slug}:{_sha(df.encode(), *blobs)[:12]}"
            return tag, df
        # Preserve the dependency recipe for existing workspaces.
        backend = (f" && /bin/uv pip install --python /opt/venv/bin/python --no-deps {FLIT_CORE}"
                   if self.editable_project else "")
        pager = ""
        if pkg_name == "click" and (base_tree / "tests/test_utils/test_echo_via_pager.py").is_file():
            pager = ("RUN apt-get update && apt-get install -y --no-install-recommends less=668-1"
                     " && rm -rf /var/lib/apt/lists/*\n")
        df = f"""FROM {PY_BASE}
{pager}COPY --from={UV_IMAGE} /uv /uvx /bin/
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH=/opt/venv/bin:$PATH
WORKDIR /deps
COPY . .
RUN uv sync --frozen --no-install-workspace --package {pkg_name}{backend} && rm -rf /deps /root/.cache/uv
"""
        tag = f"forgebench-env-{self.slug}:{_sha(df.encode(), *blobs)[:12]}"
        del pkg
        return tag, df

    def services(self) -> list[Service]:
        if not self.needs_postgres:
            return []
        return [Service(POSTGRES, "db", {"POSTGRES_PASSWORD": "forgebench", "POSTGRES_DB": "app", "POSTGRES_USER": "postgres"},
                        ready_cmd=["pg_isready", "-U", "postgres", "-d", "app"])]

    def env(self) -> dict:
        # the workspace package is not installed into the image (it changes per task), so put it on the path
        import_dir = self.source_dir or self.project_dir
        e = {"PYTHONPATH": f"/work/{import_dir}".rstrip("/."), **self.test_env}
        if self.needs_postgres:
            if self.db_vars == "parts":   # settings read POSTGRES_SERVER/USER/PASSWORD/DB instead of one URL
                e.update(POSTGRES_SERVER="db", POSTGRES_PORT="5432", POSTGRES_USER="postgres",
                         POSTGRES_PASSWORD="forgebench", POSTGRES_DB="app")
            else:
                e["DATABASE_URL"] = "postgresql://postgres:forgebench@db:5432/app"
        return e

    db_vars = "url"

    def test_script(self, selection: list[str] | None) -> str:
        sel = " ".join(shlex.quote(s) for s in selection) if selection else "tests/"
        mig = f"bash {shlex.quote(self.prestart)} >/out/prestart.log 2>&1 && " if self.prestart else             ("alembic upgrade head && " if self.migrate else "")
        # the repository's CI copies its example settings file into place; do the same (never overwriting)
        envf = f"cp -n {shlex.quote(self.env_example)} .env && " if self.env_example else ""
        install = f"{UV_EDITABLE_INSTALL} && " if self.editable_project else ""
        return (f"set -o pipefail; mkdir -p /out/junit && cd /work/{self.project_dir} && {envf}{mig}"
                f"{install}python -m pytest -p no:cacheprovider -q -o junit_family=xunit1 --junitxml=/out/junit/pytest.xml {sel}")

    def _python_file_args(self, files: list[str]) -> str:
        prefix = "" if self.project_dir == "." else self.project_dir + "/"
        return " ".join(shlex.quote(f.removeprefix(prefix)) for f in files
                        if f.startswith(prefix) and f.endswith(".py"))

    def format_script(self, files: list[str]) -> str:
        args = self._python_file_args(files)
        return f"cd /work/{self.project_dir} && (ruff check --fix --no-cache {args}; ruff format --no-cache {args})"

    def lint_script(self, files: list[str]) -> str | None:
        args = self._python_file_args(files)
        if not args:
            return None
        return f"cd /work/{self.project_dir} && ruff check --no-cache {args} && ruff format --no-cache --check {args}"

    def base_images(self) -> list[str]:
        return [self.py_base, UV_IMAGE] + ([POSTGRES] if self.needs_postgres else [])

    def context_description(self) -> str:
        return "the lockfile and pyproject.toml files of the starting commit: " + ", ".join(self.lockfile_paths)

    def versions_script(self) -> str:
        return "python --version; uv --version; uv pip freeze --python /opt/venv/bin/python 2>/dev/null"

    def to_json(self) -> dict:
        return {**super().to_json(), "project_dir": self.project_dir, "services": [s.image for s in self.services()],
                "migrations": "alembic upgrade head" if self.migrate else None,
                "prestart": self.prestart, "test_env": self.test_env, "base_image": self.py_base, "uv_image": UV_IMAGE,
                **({"source_dir": self.source_dir} if self.source_dir else {}),
                **({"editable_project": True} if self.editable_project else {}),
                **({"uv_root": self.uv_root, "db_settings": self.db_vars,
                    "env_file": f"{self.env_example} copied to .env (as the repository's CI does)" if self.env_example else None}
                   if self.uv_root else {})}


class MavenWrapper(Profile):
    """Maven project built with its own wrapper; all dependencies and plugins resolved at image build."""
    name = "maven-wrapper"
    language = "java"
    lockfile_paths = ["pom.xml", ".mvn/wrapper/maven-wrapper.properties"]
    DOCKER_TESTS = re.compile(r"@Testcontainers|DockerClientFactory|DockerComposeContainer|"
                              r"@ServiceConnection|EnabledIfDockerAvailable")

    def image_spec(self, base_tree: Path, ctx: Path) -> tuple[str, str]:
        shutil.copytree(base_tree, ctx / "src", ignore=shutil.ignore_patterns(".git", "target"), dirs_exist_ok=True)
        seed = self.seed_test(base_tree)
        # running one plain unit test resolves the surefire provider jars, which `-Dtest=<none>` never fetches;
        # the second, offline step proves the image can build and test without the network
        df = f"""FROM {MAVEN_BASE}
WORKDIR /seed
COPY src/ .
RUN chmod +x mvnw && ./mvnw -B -ntp -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest={seed} verify
RUN ./mvnw -B -ntp -o -q -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest={seed} test && rm -rf /seed
"""
        blobs = [p.read_bytes() for p in sorted((base_tree / rel) for rel in self.lockfile_paths if (base_tree / rel).exists())]
        tag = f"forgebench-env-{self.slug}:{_sha(df.encode(), *blobs, self.ix.commit.encode())[:12]}"
        return tag, df

    @staticmethod
    def seed_test(tree: Path) -> str:
        for f in sorted((tree / "src" / "test").rglob("*Tests.java")):
            if not re.search(r"@SpringBootTest|@WebMvcTest|@DataJpaTest|Testcontainers", f.read_text("utf-8", "replace")):
                return f.stem
        return "ForgebenchNoSuchTest -Dsurefire.failIfNoSpecifiedTests=false"

    def excluded_tests(self, tree: Path) -> list[dict]:
        out = []
        for f in sorted((tree / "src" / "test").rglob("*.java")):
            text = f.read_text("utf-8", "replace")
            m = self.DOCKER_TESTS.search(text)
            if m and re.search(r"@Test\b|@SpringBootTest", text):
                out.append({"class": f.stem, "file": f.relative_to(tree).as_posix(),
                            "reason": f"needs a Docker daemon inside the sandbox ({m.group(0)})"})
        return out

    def test_script(self, selection: list[str] | None, exclude: list[str] = ()) -> str:
        if selection:
            t = ",".join(selection)
        else:
            t = ",".join(f"!{c}" for c in exclude) if exclude else ""
        tflag = f"-Dtest={shlex.quote(t)} -Dsurefire.failIfNoSpecifiedTests=false " if t else ""
        return ("mkdir -p /out/junit && cd /work && chmod +x mvnw && "
                f"./mvnw -B -ntp -o -Djacoco.skip=true -Dmaven.gitcommitid.skip=true {tflag}test; ec=$?; "
                "cp target/surefire-reports/TEST-*.xml /out/junit/ 2>/dev/null; exit $ec")

    def base_images(self) -> list[str]:
        return [MAVEN_BASE]

    def context_description(self) -> str:
        return "the starting commit's tree without .git and target/ (dependencies resolved by running the build once)"

    def lint_script(self, files: list[str]) -> None:
        return None  # spring-javaformat:validate and checkstyle run inside every Maven build

    def versions_script(self) -> str:
        return "java -version 2>&1 | head -1; mvn --version 2>/dev/null | head -1; ls -d /root/.m2/wrapper/dists/*/*/* 2>/dev/null | head -3"

    def to_json(self) -> dict:
        return {**super().to_json(), "base_image": MAVEN_BASE, "build": "./mvnw (offline, -o)", "services": []}


def detect(ix, tree: Path, slug: str) -> Profile | None:
    """Pick a profile from Phase 2 facts plus the files of the starting tree."""
    pms = {p.get("name") for p in ix.a["tech"]["package_managers"]}
    if (tree / "mvnw").exists() and (tree / "pom.xml").exists():
        return MavenWrapper(ix, slug)
    if (tree / "uv.lock").exists():
        root = (tree / "pyproject.toml").read_text("utf-8") if (tree / "pyproject.toml").exists() else ""
        m = re.search(r"members\s*=\s*\[([^\]]*)\]", root)
        members = re.findall(r'"([^"]+)"', m.group(1)) if m else []
        project = next((mm for mm in members if (tree / mm / "tests").is_dir()), "" if (tree / "tests").is_dir() else None)
        if project is None:
            return None
        pyproj = (tree / project / "pyproject.toml").read_text("utf-8")
        pdir = tree / project
        # the repository's own CI entry points: a prestart script (migrations + seed) and env set on the pytest line
        prestart = "scripts/prestart.sh" if (pdir / "scripts" / "prestart.sh").exists() else None
        test_env = {}
        for sh in sorted((pdir / "scripts").glob("test*.sh")) if (pdir / "scripts").is_dir() else []:
            for line in sh.read_text("utf-8").splitlines():
                if "pytest" in line:
                    for tok in line.split():
                        if re.fullmatch(r"[A-Z_][A-Z0-9_]*=[^\s$`]+", tok):
                            k, v = tok.split("=", 1)
                            test_env[k] = v
                        else:
                            break
        package = re.search(r'(?m)^name\s*=\s*"([\w-]+)"', pyproj)
        source_dir = None
        editable_project = False
        if not project and package:
            package_dir = package.group(1).replace("-", "_")
            if (pdir / "src" / package_dir / "__init__.py").is_file():
                source_dir = "src"
                build = tomllib.loads(pyproj).get("build-system", {})
                editable_project = (build.get("build-backend") == "flit_core.buildapi"
                                    and build.get("requires") == ["flit_core>=3.11,<4"])
        return PythonUv(ix, slug, project or ".", needs_postgres=bool(re.search(r"psycopg|asyncpg", pyproj)),
                        migrate=(pdir / "alembic.ini").exists(), members=members, prestart=prestart, test_env=test_env,
                        source_dir=source_dir, editable_project=editable_project)
    sub = _uv_subproject(tree)
    if sub:
        return sub(ix, slug)
    del pms
    return None


def _uv_subproject(tree: Path):
    """A single uv project in one top-level directory (e.g. backend/ next to a frontend/), not a workspace.

    Everything comes from the repository's own files: the Python version from its Dockerfile in that directory, the
    prestart script, the example settings file its CI copies into place, and how its settings name the database."""
    subs = [d for d in sorted(tree.iterdir()) if d.is_dir() and not d.name.startswith(".")
            and (d / "uv.lock").exists() and (d / "pyproject.toml").exists() and (d / "tests").is_dir()]
    if len(subs) != 1:
        return None
    pdir = subs[0]
    name = pdir.name
    pyproj = (pdir / "pyproject.toml").read_text("utf-8")
    py_base = PY_BASE
    df = pdir / "Dockerfile"
    if df.exists():
        m = re.search(r"(?m)^FROM\s+python:(\d+\.\d+)", df.read_text("utf-8", "replace"))
        if m:
            if m.group(1) not in PY_BASES:
                return None                    # no digest-pinned base for that version (Phase 4.5 D8)
            py_base = PY_BASES[m.group(1)]
    prestart = "prestart.sh" if (pdir / "prestart.sh").exists() else (
        "scripts/prestart.sh" if (pdir / "scripts" / "prestart.sh").exists() else None)
    env_example = None
    wf = tree / ".github" / "workflows"
    ci = "\n".join(p.read_text("utf-8", "replace") for p in sorted(wf.glob("*.y*ml"))) if wf.is_dir() else ""
    if (pdir / ".env.example").exists() and re.search(r"\b(?:mv|cp)\s+\.env\.example\s+\.env\b", ci):
        env_example = ".env.example"
    src = "\n".join(p.read_text("utf-8", "replace") for p in pdir.rglob("config.py") if "tests" not in p.parts)
    needs_pg = bool(re.search(r"psycopg|asyncpg", pyproj))

    def make(ix, slug):
        p = PythonUv(ix, slug, name, needs_postgres=needs_pg, migrate=(pdir / "alembic.ini").exists(), members=[],
                     prestart=prestart, uv_root=name, py_base=py_base, env_example=env_example)
        p.db_vars = "parts" if "POSTGRES_SERVER" in src and "DATABASE_URL" not in src else "url"
        return p
    return make

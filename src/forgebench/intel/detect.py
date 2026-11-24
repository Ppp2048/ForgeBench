"""Technology detection from manifests, lockfiles and config files.

Everything here *parses* files; nothing is executed (``setup.py`` is read with ``ast``).
Every fact carries evidence (file + line where a line can be found).
"""

from __future__ import annotations

import ast
import configparser
import json
import re
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from .adapters import ADAPTERS, DATA_EXT, DETECTED_ONLY, adapter_for
from .evidence import HIGH, INFERRED, LOW, MEDIUM, OBSERVED, ev

# --------------------------------------------------------------------------- tables

# dependency name -> (framework, category). Keys are normalised (lowercase, "_" -> "-").
FRAMEWORKS: dict[str, dict[str, tuple[str, str]]] = {
    "pypi": {
        "django": ("Django", "web"), "flask": ("Flask", "web"), "fastapi": ("FastAPI", "web"),
        "starlette": ("Starlette", "web"), "tornado": ("Tornado", "web"), "aiohttp": ("aiohttp", "web"),
        "pyramid": ("Pyramid", "web"), "sanic": ("Sanic", "web"), "litestar": ("Litestar", "web"),
        "djangorestframework": ("Django REST framework", "web"), "sqlalchemy": ("SQLAlchemy", "orm"),
        "sqlmodel": ("SQLModel", "orm"), "peewee": ("peewee", "orm"), "tortoise-orm": ("Tortoise ORM", "orm"),
        "pymongo": ("PyMongo", "database-driver"), "psycopg": ("psycopg", "database-driver"),
        "psycopg2": ("psycopg2", "database-driver"), "psycopg2-binary": ("psycopg2", "database-driver"),
        "alembic": ("Alembic", "migrations"), "pydantic": ("Pydantic", "validation"),
        "celery": ("Celery", "task-queue"), "dramatiq": ("Dramatiq", "task-queue"), "rq": ("RQ", "task-queue"),
        "click": ("Click", "cli"), "typer": ("Typer", "cli"), "grpcio": ("gRPC", "rpc"),
        "graphene": ("Graphene", "graphql"), "strawberry-graphql": ("Strawberry", "graphql"),
        "numpy": ("NumPy", "scientific"), "pandas": ("pandas", "data"), "torch": ("PyTorch", "ml"),
        "jinja2": ("Jinja2", "templating"),
    },
    "npm": {
        "react": ("React", "ui"), "next": ("Next.js", "web"), "vue": ("Vue", "ui"), "nuxt": ("Nuxt", "web"),
        "@angular/core": ("Angular", "ui"), "svelte": ("Svelte", "ui"), "express": ("Express", "web"),
        "koa": ("Koa", "web"), "fastify": ("Fastify", "web"), "@nestjs/core": ("NestJS", "web"),
        "@hapi/hapi": ("hapi", "web"), "typeorm": ("TypeORM", "orm"), "@prisma/client": ("Prisma", "orm"),
        "prisma": ("Prisma", "orm"), "sequelize": ("Sequelize", "orm"), "mongoose": ("Mongoose", "orm"),
        "knex": ("Knex", "query-builder"), "drizzle-orm": ("Drizzle", "orm"),
        "@apollo/server": ("Apollo Server", "graphql"), "apollo-server": ("Apollo Server", "graphql"),
        "graphql": ("GraphQL.js", "graphql"), "socket.io": ("Socket.IO", "realtime"),
        "electron": ("Electron", "desktop"), "react-native": ("React Native", "mobile"),
        "@tanstack/react-query": ("TanStack Query", "data-fetching"), "zod": ("Zod", "validation"),
        "class-validator": ("class-validator", "validation"), "passport": ("Passport", "auth"),
    },
    "maven": {
        "org.springframework.boot:spring-boot-starter-web": ("Spring Web MVC", "web"),
        "org.springframework.boot:spring-boot-starter-webflux": ("Spring WebFlux", "web"),
        "org.springframework.boot:spring-boot-starter-data-jpa": ("Spring Data JPA", "orm"),
        "org.springframework.boot:spring-boot-starter-security": ("Spring Security", "auth"),
        "org.springframework.boot:spring-boot-starter-thymeleaf": ("Thymeleaf", "templating"),
        "org.springframework.boot:spring-boot-starter-validation": ("Bean Validation", "validation"),
        "org.springframework:spring-webmvc": ("Spring Web MVC", "web"),
        "org.hibernate:hibernate-core": ("Hibernate", "orm"), "org.hibernate.orm:hibernate-core": ("Hibernate", "orm"),
        "jakarta.persistence:jakarta.persistence-api": ("Jakarta Persistence", "orm"),
        "org.mybatis:mybatis": ("MyBatis", "orm"), "io.quarkus:quarkus-core": ("Quarkus", "web"),
        "io.micronaut:micronaut-core": ("Micronaut", "web"), "org.flywaydb:flyway-core": ("Flyway", "migrations"),
        "org.liquibase:liquibase-core": ("Liquibase", "migrations"), "org.projectlombok:lombok": ("Lombok", "codegen"),
    },
}
TEST_FRAMEWORKS = {
    "pypi": {"pytest": "pytest", "hypothesis": "Hypothesis", "nose": "nose", "nose2": "nose2",
             "pytest-django": "pytest-django", "pytest-asyncio": "pytest-asyncio", "tox": "tox",
             "factory-boy": "factory_boy", "coverage": "coverage.py", "pytest-cov": "pytest-cov"},
    "npm": {"jest": "Jest", "vitest": "Vitest", "mocha": "Mocha", "jasmine": "Jasmine", "karma": "Karma",
            "cypress": "Cypress", "@playwright/test": "Playwright", "ava": "AVA", "supertest": "SuperTest",
            "@testing-library/react": "Testing Library", "ts-jest": "ts-jest", "nyc": "nyc", "c8": "c8"},
    "maven": {"org.junit.jupiter:junit-jupiter": "JUnit 5", "org.junit.jupiter:junit-jupiter-api": "JUnit 5",
              "junit:junit": "JUnit 4", "org.testng:testng": "TestNG", "org.mockito:mockito-core": "Mockito",
              "org.assertj:assertj-core": "AssertJ", "org.springframework.boot:spring-boot-starter-test": "Spring Boot Test",
              "org.testcontainers:junit-jupiter": "Testcontainers", "org.jacoco:jacoco-maven-plugin": "JaCoCo"},
}
CONFIG_PATTERNS: list[tuple[str, str]] = [
    (r"(^|/)\.github/workflows/[^/]+\.ya?ml$", "ci"), (r"(^|/)\.gitlab-ci\.yml$", "ci"),
    (r"(^|/)\.circleci/config\.yml$", "ci"), (r"(^|/)Jenkinsfile$", "ci"), (r"(^|/)\.travis\.yml$", "ci"),
    (r"(^|/)azure-pipelines\.ya?ml$", "ci"),
    (r"(^|/)(Dockerfile|Containerfile)([.-][^/]*)?$", "container"), (r"(^|/)\.dockerignore$", "container"),
    (r"(^|/)(docker-)?compose[^/]*\.ya?ml$", "container"),
    (r"\.tf$", "infrastructure"), (r"(^|/)Chart\.yaml$", "infrastructure"),
    (r"(^|/)(k8s|kubernetes|helm|manifests|deploy)/[^/]+\.ya?ml$", "infrastructure"),
    (r"(^|/)(Procfile|serverless\.ya?ml|fly\.toml|vercel\.json|netlify\.toml|app\.ya?ml)$", "deployment"),
    (r"(^|/)(\.flake8|\.pylintrc|pylintrc|ruff\.toml|\.ruff\.toml|\.eslintrc[^/]*|eslint\.config\.[^/]+|"
     r"\.prettierrc[^/]*|prettier\.config\.[^/]+|\.stylelintrc[^/]*|biome\.jsonc?|checkstyle[^/]*\.xml|"
     r"\.isort\.cfg)$", "lint"),
    (r"(^|/)(mypy\.ini|\.mypy\.ini|pyrightconfig\.json|tsconfig[^/]*\.json|jsconfig\.json)$", "typecheck"),
    (r"(^|/)(pytest\.ini|conftest\.py|tox\.ini|noxfile\.py|\.coveragerc|jest\.config\.[^/]+|"
     r"vitest\.config\.[^/]+|\.mocharc[^/]*|karma\.conf\.[^/]+|cypress\.config\.[^/]+|"
     r"playwright\.config\.[^/]+|codecov\.ya?ml|\.nycrc[^/]*)$", "test"),
    (r"(^|/)(\.pre-commit-config\.yaml|\.editorconfig|\.gitattributes|\.nvmrc|\.python-version|"
     r"\.tool-versions|renovate\.json|\.renovaterc[^/]*|dependabot\.yml)$", "tooling"),
    (r"(^|/)\.env\.(example|sample|template|dist)$", "environment"),
    (r"(^|/)application[^/]*\.(properties|ya?ml)$", "application"), (r"(^|/)alembic\.ini$", "application"),
    (r"(^|/)(webpack|vite|rollup|esbuild|babel|svelte|next|nuxt|angular|turbo|nx|lerna)[^/]*\.(js|cjs|mjs|ts|json)$", "build"),
    (r"(^|/)(\.babelrc|turbo\.json|nx\.json|lerna\.json|Makefile|CMakeLists\.txt|BUILD(\.bazel)?|WORKSPACE)$", "build"),
    (r"(^|/)(mkdocs\.ya?ml|docs/conf\.py|\.readthedocs\.ya?ml)$", "docs"),
]
_CONFIG_RES = [(re.compile(p), c) for p, c in CONFIG_PATTERNS]

# Maven coordinates change between major versions (e.g. Spring Boot 4 renamed its starters), so
# Java framework/test detection also uses ordered patterns over "groupId:artifactId".
MAVEN_FRAMEWORK_PATTERNS: list[tuple[str, str, str]] = [
    (r"^org\.springframework\.boot:spring-boot-starter-(web|webmvc)$", "Spring Web MVC", "web"),
    (r"^org\.springframework\.boot:spring-boot-starter-webflux$", "Spring WebFlux", "web"),
    (r"^org\.springframework\.boot:spring-boot-starter-data-jpa$", "Spring Data JPA", "orm"),
    (r"^org\.springframework\.boot:spring-boot-starter-security$", "Spring Security", "auth"),
    (r"^org\.springframework\.boot:spring-boot-starter-thymeleaf$", "Thymeleaf", "templating"),
    (r"^org\.springframework\.boot:spring-boot-starter-validation$", "Bean Validation", "validation"),
    (r"^org\.springframework\.boot:", "Spring Boot", "web"),
]
MAVEN_TEST_PATTERNS: list[tuple[str, str]] = [
    (r"^org\.junit\.jupiter:|:junit-jupiter", "JUnit 5"), (r"^junit:junit$", "JUnit 4"),
    (r"^org\.testng:", "TestNG"), (r"^org\.mockito:", "Mockito"), (r"^org\.assertj:", "AssertJ"),
    (r"^org\.springframework\.boot:spring-boot-(starter-[\w-]*test|test[\w-]*)$", "Spring Boot Test"),
    (r"^org\.testcontainers:", "Testcontainers"), (r"^org\.jacoco:", "JaCoCo"),
    (r"^io\.rest-assured:", "REST Assured"), (r"^org\.spockframework:", "Spock"),
]

MANIFEST_NAMES = {
    "pyproject.toml": "pypi", "setup.py": "pypi", "setup.cfg": "pypi", "Pipfile": "pypi",
    "package.json": "npm", "pom.xml": "maven", "build.gradle": "gradle", "build.gradle.kts": "gradle",
    "settings.gradle": "gradle", "settings.gradle.kts": "gradle", "go.mod": "go", "Cargo.toml": "cargo",
    "Gemfile": "rubygems", "composer.json": "composer",
}
LOCKFILES = {
    "poetry.lock": ("Poetry", "pypi"), "uv.lock": ("uv", "pypi"), "Pipfile.lock": ("Pipenv", "pypi"),
    "pdm.lock": ("PDM", "pypi"), "package-lock.json": ("npm", "npm"), "npm-shrinkwrap.json": ("npm", "npm"),
    "yarn.lock": ("Yarn", "npm"), "pnpm-lock.yaml": ("pnpm", "npm"), "bun.lockb": ("Bun", "npm"),
    "bun.lock": ("Bun", "npm"), "go.sum": ("Go modules", "go"), "Cargo.lock": ("Cargo", "cargo"),
    "Gemfile.lock": ("Bundler", "rubygems"), "composer.lock": ("Composer", "composer"),
    "gradle.lockfile": ("Gradle", "gradle"),
}
_REQ_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(.*)$")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


# --------------------------------------------------------------------------- main

def detect(root: Path, files: list[dict], extra_lockfiles: list[str] | None = None) -> dict:
    """extra_lockfiles: lockfiles skipped by the source-size cap; they are still read here (as data)."""
    paths = [f["path"] for f in files]
    by_name = defaultdict(list)
    for p in paths:
        by_name[PurePosixPath(p).name].append(p)

    out = {
        "languages": _languages(files),
        "manifests": [], "lockfiles": [], "package_managers": [], "dependencies": [],
        "workspace_packages": [], "frameworks": [], "build_tools": [], "test_frameworks": [],
        "config_files": [], "scripts": [], "entry_declarations": [], "warnings": [],
    }
    reader = _Reader(root)

    for p in paths:
        name = PurePosixPath(p).name
        eco = MANIFEST_NAMES.get(name)
        if eco is None and re.match(r"requirements[^/]*\.(txt|in)$", name):
            eco = "pypi"
        if eco is None and re.search(r"(^|/)requirements/[^/]+\.(txt|in)$", p):
            eco = "pypi"
        if eco:
            out["manifests"].append({"path": p, "ecosystem": eco})
            try:
                _parse_manifest(p, name, eco, reader, out)
            except Exception as exc:  # malformed manifest: record, continue
                out["warnings"].append({"file": p, "message": f"could not parse manifest: {type(exc).__name__}: {exc}"[:300]})
        for rx, cat in _CONFIG_RES:
            if rx.search(p):
                out["config_files"].append({"path": p, "category": cat})
                break

    # lockfiles after every manifest, so locked versions can be attached to declared dependencies
    # (path order alone would put package-lock.json before package.json)
    locks: list[tuple[str, str, dict]] = []
    for p in sorted(set(paths) | set(extra_lockfiles or [])):
        name = PurePosixPath(p).name
        if name not in LOCKFILES:
            continue
        tool, eco = LOCKFILES[name]
        out["lockfiles"].append({"path": p, "tool": tool, "ecosystem": eco})
        if p not in by_name[name]:
            by_name[name].append(p)
        try:
            locked = _parse_lock(p, name, reader)
        except Exception as exc:
            out["warnings"].append({"file": p, "message": f"could not parse lockfile: {type(exc).__name__}: {exc}"[:300]})
            continue
        if locked is not None:
            locks.append((str(PurePosixPath(p).parent), p, locked))
    _attach_locked(out, locks)

    _package_managers(out, by_name)
    _frameworks(out)
    _build_tools(out, by_name, reader)
    _test_frameworks(out, by_name, reader)
    for k in ("manifests", "lockfiles", "config_files"):
        out[k].sort(key=lambda r: r["path"])
    out["dependencies"].sort(key=lambda d: (d["ecosystem"], d["name"], d["manifest"], d["scope"]))
    out["workspace_packages"].sort(key=lambda d: (d["path"], d["name"] or ""))
    return out


class _Reader:
    def __init__(self, root: Path):
        self.root = root
        self.cache: dict[str, str] = {}

    def text(self, rel: str) -> str:
        if rel not in self.cache:
            self.cache[rel] = (self.root / rel).read_text("utf-8", "replace")
        return self.cache[rel]

    def line_of(self, rel: str, needle: str) -> int | None:
        for i, ln in enumerate(self.text(rel).splitlines(), 1):
            if needle in ln:
                return i
        return None


def _languages(files: list[dict]) -> list[dict]:
    stats: dict[str, dict] = {}
    for f in files:
        p = f["path"]
        a = adapter_for(p)
        ext = PurePosixPath(p).suffix.lower()
        if a is not None:
            lang = {"python": "Python", "java": "Java"}.get(a.name) or (
                "TypeScript" if a.language_for(p) in ("typescript", "tsx") else "JavaScript")
            support, adapter = "full", a.name
        elif ext in DETECTED_ONLY:
            lang, support, adapter = DETECTED_ONLY[ext], "detected", None
        elif ext in DATA_EXT:
            continue
        else:
            continue
        s = stats.setdefault(lang, {"name": lang, "files": 0, "bytes": 0, "support": support,
                                    "adapter": adapter})
        s["files"] += 1
        s["bytes"] += f["bytes"]
    total = sum(s["bytes"] for s in stats.values()) or 1
    for s in stats.values():
        s["share"] = round(s["bytes"] / total, 4)
    return sorted(stats.values(), key=lambda s: (-s["bytes"], s["name"]))


def _dep(out, eco, name, spec, scope, manifest, reader, kind="declared", group=None, needle=None):
    ln = reader.line_of(manifest, needle or name) if manifest else None
    out["dependencies"].append({
        "ecosystem": eco, "name": name, "key": norm(name) if eco == "pypi" else name,
        "spec": (spec or "").strip() or None, "scope": scope, "group": group, "manifest": manifest,
        "locked_version": None, "kind": kind,
        "evidence": ev(manifest, (ln, ln) if ln else None, f"parse:{PurePosixPath(manifest).name}",
                       HIGH, OBSERVED),
    })


def _req_line(s: str):
    s = s.split("#", 1)[0].strip()
    if not s or s.startswith(("-", "git+", "http:", "https:", "file:", ".")):
        return None
    s = s.split(";", 1)[0]  # drop environment markers
    m = _REQ_RE.match(s)
    return (m.group(1), m.group(3).strip()) if m else None


def _parse_manifest(p: str, name: str, eco: str, reader: _Reader, out: dict) -> None:
    pdir = str(PurePosixPath(p).parent)
    pdir = "" if pdir == "." else pdir
    if name == "pyproject.toml":
        data = tomllib.loads(reader.text(p))
        proj = data.get("project", {})
        tool = data.get("tool", {})
        poetry = tool.get("poetry", {})
        pkg_name = proj.get("name") or poetry.get("name")
        if pkg_name:
            out["workspace_packages"].append({"name": pkg_name, "path": pdir, "ecosystem": "pypi",
                                              "manifest": p, "version": proj.get("version") or poetry.get("version")})
        for r in proj.get("dependencies", []) or []:
            if (x := _req_line(r)):
                _dep(out, "pypi", x[0], x[1], "runtime", p, reader)
        for g, lst in (proj.get("optional-dependencies") or {}).items():
            for r in lst:
                if (x := _req_line(r)):
                    _dep(out, "pypi", x[0], x[1], "optional", p, reader, group=g)
        for g, lst in (data.get("dependency-groups") or {}).items():
            for r in lst:
                if isinstance(r, str) and (x := _req_line(r)):
                    _dep(out, "pypi", x[0], x[1], "dev" if g in ("dev", "test", "tests", "lint") else "group", p, reader, group=g)
        for n, spec in (poetry.get("dependencies") or {}).items():
            if n.lower() != "python":
                _dep(out, "pypi", n, spec if isinstance(spec, str) else json.dumps(spec, sort_keys=True), "runtime", p, reader)
        for n, spec in (poetry.get("dev-dependencies") or {}).items():
            _dep(out, "pypi", n, spec if isinstance(spec, str) else json.dumps(spec, sort_keys=True), "dev", p, reader)
        for g, gd in (poetry.get("group") or {}).items():
            for n, spec in (gd.get("dependencies") or {}).items():
                _dep(out, "pypi", n, spec if isinstance(spec, str) else json.dumps(spec, sort_keys=True), "dev", p, reader, group=g)
        bs = data.get("build-system", {})
        for r in bs.get("requires", []) or []:
            if (x := _req_line(r)):
                _dep(out, "pypi", x[0], x[1], "build", p, reader)
        if bs.get("build-backend"):
            out["build_tools"].append({"name": bs["build-backend"], "kind": "python-build-backend",
                                       "evidence": [ev(p, _ln(reader, p, "build-backend"), "parse:pyproject.toml")]})
        for k, v in (proj.get("scripts") or {}).items():
            out["entry_declarations"].append({"kind": "console_script", "name": k, "target": v,
                                              "evidence": ev(p, _ln(reader, p, k), "parse:pyproject.toml")})
        for k, v in (poetry.get("scripts") or {}).items():
            out["entry_declarations"].append({"kind": "console_script", "name": k, "target": str(v),
                                              "evidence": ev(p, _ln(reader, p, k), "parse:pyproject.toml")})
        for t in sorted(tool):
            out.setdefault("_pyproject_tools", []).append((t, p))
    elif name == "setup.cfg":
        cp = configparser.ConfigParser(interpolation=None)
        cp.read_string(reader.text(p))
        if cp.has_option("metadata", "name"):
            out["workspace_packages"].append({"name": cp.get("metadata", "name"), "path": pdir,
                                              "ecosystem": "pypi", "manifest": p, "version": None})
        for r in cp.get("options", "install_requires", fallback="").splitlines():
            if (x := _req_line(r)):
                _dep(out, "pypi", x[0], x[1], "runtime", p, reader)
        if cp.has_section("options.extras_require"):
            for g, val in cp.items("options.extras_require"):
                for r in val.splitlines():
                    if (x := _req_line(r)):
                        _dep(out, "pypi", x[0], x[1], "optional", p, reader, group=g)
        if cp.has_section("options.entry_points"):
            for r in cp.get("options.entry_points", "console_scripts", fallback="").splitlines():
                if "=" in r:
                    k, v = (s.strip() for s in r.split("=", 1))
                    out["entry_declarations"].append({"kind": "console_script", "name": k, "target": v,
                                                      "evidence": ev(p, _ln(reader, p, k), "parse:setup.cfg")})
    elif name == "setup.py":
        tree = ast.parse(reader.text(p))  # parsed, never executed
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "setup":
                for kw in node.keywords:
                    if kw.arg == "name" and isinstance(kw.value, ast.Constant):
                        out["workspace_packages"].append({"name": kw.value.value, "path": pdir, "ecosystem": "pypi",
                                                          "manifest": p, "version": None})
                    if kw.arg in ("install_requires", "tests_require") and isinstance(kw.value, (ast.List, ast.Tuple)):
                        for e in kw.value.elts:
                            if isinstance(e, ast.Constant) and isinstance(e.value, str) and (x := _req_line(e.value)):
                                _dep(out, "pypi", x[0], x[1], "runtime" if kw.arg == "install_requires" else "test", p, reader)
                    if kw.arg == "extras_require" and isinstance(kw.value, ast.Dict):
                        for k, v in zip(kw.value.keys, kw.value.values):
                            if isinstance(v, (ast.List, ast.Tuple)):
                                for e in v.elts:
                                    if isinstance(e, ast.Constant) and isinstance(e.value, str) and (x := _req_line(e.value)):
                                        _dep(out, "pypi", x[0], x[1], "optional", p, reader,
                                             group=getattr(k, "value", None))
    elif name == "Pipfile":
        data = tomllib.loads(reader.text(p))
        for sec, scope in (("packages", "runtime"), ("dev-packages", "dev")):
            for n, spec in (data.get(sec) or {}).items():
                _dep(out, "pypi", n, spec if isinstance(spec, str) else json.dumps(spec, sort_keys=True), scope, p, reader)
    elif eco == "pypi":  # requirements files
        scope = "dev" if re.search(r"dev|test|lint|doc|ci", name + p, re.I) else "runtime"
        for r in reader.text(p).splitlines():
            if (x := _req_line(r)):
                _dep(out, "pypi", x[0], x[1], scope, p, reader)
    elif name == "package.json":
        data = json.loads(reader.text(p))
        if not isinstance(data, dict):
            return
        out["workspace_packages"].append({"name": data.get("name"), "path": pdir, "ecosystem": "npm",
                                          "manifest": p, "version": data.get("version"),
                                          "workspaces": data.get("workspaces")})
        for sec, scope in (("dependencies", "runtime"), ("devDependencies", "dev"),
                           ("peerDependencies", "peer"), ("optionalDependencies", "optional")):
            for n, spec in sorted((data.get(sec) or {}).items()):
                _dep(out, "npm", n, str(spec), scope, p, reader, needle=f'"{n}"')
        for k, v in sorted((data.get("scripts") or {}).items()):
            out["scripts"].append({"manager": "npm", "name": k, "command": str(v)[:300], "manifest": p,
                                   "evidence": ev(p, _ln(reader, p, f'"{k}"'), "parse:package.json")})
        bins = data.get("bin")
        if isinstance(bins, str):
            bins = {data.get("name") or "bin": bins}
        for k, v in sorted((bins or {}).items()):
            out["entry_declarations"].append({"kind": "npm-bin", "name": k, "target": v,
                                              "evidence": ev(p, _ln(reader, p, '"bin"'), "parse:package.json")})
        for key in ("main", "module", "exports"):
            if isinstance(data.get(key), str):
                out["entry_declarations"].append({"kind": f"npm-{key}", "name": key, "target": data[key],
                                                  "evidence": ev(p, _ln(reader, p, f'"{key}"'), "parse:package.json")})
        if isinstance(data.get("packageManager"), str):
            out.setdefault("_pm_field", []).append((data["packageManager"], p))
        if "jest" in data:
            out.setdefault("_inline_test_cfg", []).append(("Jest", p))
    elif name == "pom.xml":
        _parse_pom(p, reader, out, pdir)
    elif name in ("build.gradle", "build.gradle.kts"):
        txt = reader.text(p)
        rx = re.compile(r"""\b(implementation|api|compileOnly|runtimeOnly|testImplementation|testRuntimeOnly|"""
                        r"""annotationProcessor|developmentOnly|testCompileOnly|kapt|compile|testCompile)\s*\(?\s*["']([^:"'\s]+):([^:"'\s]+)(?::([^"'\s]+))?["']""")
        for i, ln in enumerate(txt.splitlines(), 1):
            for m in rx.finditer(ln):
                conf, g, a, v = m.groups()
                scope = "test" if conf.startswith("test") else ("build" if conf in ("annotationProcessor", "kapt") else "runtime")
                out["dependencies"].append({"ecosystem": "maven", "name": f"{g}:{a}", "key": f"{g}:{a}", "spec": v,
                                            "scope": scope, "group": conf, "manifest": p, "locked_version": None,
                                            "kind": "declared", "evidence": ev(p, (i, i), "regex:gradle", MEDIUM)})
            for m in re.finditer(r"""id\s*\(?\s*["']([\w.\-]+)["']\s*\)?\s*(?:version\s*\(?\s*["']([^"']+)["'])?""", ln):
                out["build_tools"].append({"name": f"gradle-plugin:{m.group(1)}", "version": m.group(2), "kind": "gradle-plugin",
                                           "evidence": [ev(p, (i, i), "regex:gradle", MEDIUM)]})
        out["workspace_packages"].append({"name": PurePosixPath(p).parent.name or "root", "path": pdir,
                                          "ecosystem": "maven", "manifest": p, "version": None})


def _ln(reader, p, needle):
    n = reader.line_of(p, needle)
    return (n, n) if n else None


def _parse_pom(p, reader, out, pdir):
    root = ET.fromstring(reader.text(p).encode("utf-8"))
    ns = {"m": root.tag[1:].split("}")[0]} if root.tag.startswith("{") else {}
    q = (lambda tag: "m:" + tag.replace("/", "/m:")) if ns else (lambda tag: tag)

    def t(el, tag):
        x = el.find(q(tag), ns)
        return x.text.strip() if x is not None and x.text else None

    props = {}
    pe = root.find(q("properties"), ns)
    if pe is not None:
        for c in pe:
            props[c.tag.split("}")[-1]] = (c.text or "").strip()
    ver = t(root, "version") or t(root, "parent/version")
    props.setdefault("project.version", ver or "")

    def sub(v):
        return re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m.group(1), m.group(0)), v) if v else v

    gid, aid = t(root, "groupId") or t(root, "parent/groupId"), t(root, "artifactId")
    out["workspace_packages"].append({"name": f"{gid}:{aid}", "path": pdir, "ecosystem": "maven",
                                      "manifest": p, "version": sub(ver),
                                      "modules": [m.text for m in root.findall(q("modules/module"), ns)] or None})
    parent = root.find(q("parent"), ns)
    if parent is not None:
        pg, pa, pv = t(parent, "groupId"), t(parent, "artifactId"), t(parent, "version")
        out["dependencies"].append({"ecosystem": "maven", "name": f"{pg}:{pa}", "key": f"{pg}:{pa}", "spec": pv,
                                    "scope": "parent", "group": None, "manifest": p, "locked_version": None,
                                    "kind": "parent-pom", "evidence": ev(p, _ln(reader, p, f"<artifactId>{pa}<"), "parse:pom.xml")})
    for path_, kind in (("dependencies/dependency", "declared"),
                        ("dependencyManagement/dependencies/dependency", "managed")):
        for d in root.findall(q(path_), ns):
            g, a = t(d, "groupId"), t(d, "artifactId")
            out["dependencies"].append({
                "ecosystem": "maven", "name": f"{g}:{a}", "key": f"{g}:{a}", "spec": sub(t(d, "version")),
                "scope": t(d, "scope") or "compile", "group": None, "manifest": p, "locked_version": None,
                "kind": kind, "evidence": ev(p, _ln(reader, p, f"<artifactId>{a}<"), "parse:pom.xml")})
    for pl in root.findall(q("build/plugins/plugin"), ns):
        g, a = t(pl, "groupId") or "org.apache.maven.plugins", t(pl, "artifactId")
        out["build_tools"].append({"name": f"maven-plugin:{g}:{a}", "version": sub(t(pl, "version")), "kind": "maven-plugin",
                                   "evidence": [ev(p, _ln(reader, p, f"<artifactId>{a}<"), "parse:pom.xml")]})


def _parse_lock(p, name, reader) -> dict | None:
    """Locked versions keyed by (ecosystem, normalised name); None for formats that are not parsed."""
    locked: dict[tuple[str, str], str] = {}
    if name in ("poetry.lock", "uv.lock", "pdm.lock"):
        for pk in tomllib.loads(reader.text(p)).get("package", []):
            locked[("pypi", norm(pk["name"]))] = pk.get("version")
    elif name == "Pipfile.lock":
        data = json.loads(reader.text(p))
        for sec in ("default", "develop"):
            for n, v in (data.get(sec) or {}).items():
                locked[("pypi", norm(n))] = str(v.get("version", "")).lstrip("=") or None
    elif name in ("package-lock.json", "npm-shrinkwrap.json"):
        data = json.loads(reader.text(p))
        for k, v in (data.get("packages") or {}).items():
            if k.startswith("node_modules/") and "/node_modules/" not in k[13:]:
                locked[("npm", k[13:])] = v.get("version")
        for k, v in (data.get("dependencies") or {}).items():
            locked.setdefault(("npm", k), v.get("version"))
    elif name == "yarn.lock":
        cur = []
        for ln in reader.text(p).splitlines():
            if ln and not ln.startswith((" ", "#")):
                cur = [re.sub(r"^\"?(@?[^@\"]+)@.*$", r"\1", s.strip()) for s in ln.rstrip(":").split(",")]
            elif ln.strip().startswith("version"):
                v = ln.split(None, 1)[1].strip().strip('"')
                for n in cur:
                    locked.setdefault(("npm", n), v)
    elif name == "bun.lock":
        # text lockfile (JSONC): "packages": {"<key>": ["<name>@<version>", ...]}; nested keys contain '/'
        from .index import _strip_jsonc
        data = json.loads(_strip_jsonc(reader.text(p)))
        for k, v in (data.get("packages") or {}).items():
            if isinstance(v, list) and v and isinstance(v[0], str) and "@" in v[0][1:]:
                n, ver = v[0].rsplit("@", 1)
                if n == k:
                    locked[("npm", k)] = ver
    else:
        return None
    return locked


def _attach_locked(out, locks):
    """A dependency takes its locked version from the nearest lockfile of its ecosystem in the
    manifest's directory or an ancestor (uv/npm/yarn/bun workspaces lock members at the root)."""
    for d in out["dependencies"]:
        if d.get("locked_version") is not None:
            continue
        mdir = PurePosixPath(d["manifest"]).parent
        best = None
        for ldir, p, locked in locks:
            lp = PurePosixPath(ldir)
            if (lp == mdir or lp in mdir.parents) and (d["ecosystem"], d["key"]) in locked:
                if best is None or len(lp.parts) > len(PurePosixPath(best[0]).parts):
                    best = (ldir, p, locked)
        if best:
            v = best[2][(d["ecosystem"], d["key"])]
            if v:
                d["locked_version"] = v
                d["locked_in"] = best[1]


def _package_managers(out, by_name):
    pm: dict[str, list] = defaultdict(list)
    for lf in out["lockfiles"]:
        pm[lf["tool"]].append(ev(lf["path"], None, "lockfile-present"))
    for m in out["manifests"]:
        n = PurePosixPath(m["path"]).name
        if n == "pom.xml":
            pm["Maven"].append(ev(m["path"], None, "manifest-present"))
        elif n.startswith("build.gradle") or n.startswith("settings.gradle"):
            pm["Gradle"].append(ev(m["path"], None, "manifest-present"))
        elif n == "package.json" and not any(lf["ecosystem"] == "npm" for lf in out["lockfiles"]):
            pm["npm"].append(ev(m["path"], None, "manifest-present", MEDIUM, INFERRED, "no lockfile; npm assumed"))
        elif m["ecosystem"] == "pypi" and not any(lf["ecosystem"] == "pypi" for lf in out["lockfiles"]):
            pm["pip"].append(ev(m["path"], None, "manifest-present", MEDIUM, INFERRED, "no lockfile; pip assumed"))
    for val, p in out.pop("_pm_field", []):
        pm[val.split("@")[0]].append(ev(p, None, "package.json:packageManager"))
    for w in ("mvnw", "gradlew"):
        for p in by_name.get(w, []):
            pm["Maven" if w == "mvnw" else "Gradle"].append(ev(p, None, "wrapper-present"))
    out["package_managers"] = [{"name": k, "evidence": sorted(v, key=lambda e: e["file"])}
                               for k, v in sorted(pm.items())]


def _frameworks(out):
    found: dict[str, dict] = {}
    for d in out["dependencies"]:
        table = FRAMEWORKS.get(d["ecosystem"], {})
        hit = table.get(d["key"] if d["ecosystem"] != "maven" else d["name"])
        if hit is None and d["ecosystem"] == "maven" and d["scope"] not in ("test",):
            for rx, fname, cat in MAVEN_FRAMEWORK_PATTERNS:
                if re.search(rx, d["name"]):
                    hit = (fname, cat)
                    break
        if hit is None:
            continue
        f = found.setdefault(hit[0], {"name": hit[0], "category": hit[1], "versions": set(), "evidence": []})
        if d.get("spec") or d.get("locked_version"):
            f["versions"].add(d.get("locked_version") or d["spec"])
        f["evidence"].append(d["evidence"])
    for b in out.get("build_tools", []):
        if b["name"].endswith("org.springframework.boot") and b.get("version") and "Spring Boot" in found:
            found["Spring Boot"]["versions"].add(b["version"])
    for d in out["dependencies"]:
        if d["kind"] == "parent-pom" and d["name"].endswith("spring-boot-starter-parent") and d.get("spec"):
            f = found.setdefault("Spring Boot", {"name": "Spring Boot", "category": "web", "versions": set(), "evidence": []})
            f["versions"].add(d["spec"])
            f["evidence"].append(d["evidence"])
    out["frameworks"] = [{**f, "versions": sorted(f["versions"])} for f in
                         sorted(found.values(), key=lambda f: f["name"])]


def _build_tools(out, by_name, reader):
    bt = out["build_tools"]
    for c in out["config_files"]:
        if c["category"] == "build":
            nm = PurePosixPath(c["path"]).name.split(".")[0]
            bt.append({"name": {"Makefile": "make"}.get(nm, nm), "kind": "config-file",
                       "evidence": [ev(c["path"], None, "config-file-present")]})
    for m in out["manifests"]:
        n = PurePosixPath(m["path"]).name
        if n == "pom.xml":
            bt.append({"name": "maven", "kind": "build-system", "evidence": [ev(m["path"], None, "manifest-present")]})
        elif n.startswith("build.gradle"):
            bt.append({"name": "gradle", "kind": "build-system", "evidence": [ev(m["path"], None, "manifest-present")]})
    for d in out["dependencies"]:
        if d["ecosystem"] == "npm" and d["name"] in ("typescript", "webpack", "vite", "rollup", "esbuild",
                                                      "@babel/core", "turbo", "nx", "lerna", "tsup", "@swc/core"):
            bt.append({"name": d["name"], "version": d.get("locked_version") or d["spec"], "kind": "npm-devtool",
                       "evidence": [d["evidence"]]})
    for p in by_name.get("tox.ini", []) + by_name.get("noxfile.py", []):
        bt.append({"name": PurePosixPath(p).stem.replace("file", ""), "kind": "task-runner",
                   "evidence": [ev(p, None, "config-file-present")]})
    merged: dict[tuple, dict] = {}
    for b in bt:
        k = (b["name"], b.get("kind"))
        if k in merged:
            merged[k]["evidence"].extend(b["evidence"])
        else:
            merged[k] = {**b, "evidence": list(b["evidence"])}
    out["build_tools"] = sorted(merged.values(), key=lambda b: (b["kind"], b["name"]))


def _test_frameworks(out, by_name, reader):
    tf: dict[str, list] = defaultdict(list)
    for d in out["dependencies"]:
        nm = TEST_FRAMEWORKS.get(d["ecosystem"], {}).get(d["key"] if d["ecosystem"] != "maven" else d["name"])
        if nm:
            tf[nm].append(d["evidence"])
        elif d["ecosystem"] == "maven":
            for rx, tname in MAVEN_TEST_PATTERNS:
                if re.search(rx, d["name"]):
                    tf[tname].append(d["evidence"])
    cfg_map = [(r"(^|/)(pytest\.ini|conftest\.py)$", "pytest"), (r"(^|/)jest\.config\.", "Jest"),
               (r"(^|/)vitest\.config\.", "Vitest"), (r"(^|/)\.mocharc", "Mocha"), (r"(^|/)karma\.conf\.", "Karma"),
               (r"(^|/)cypress\.config\.", "Cypress"), (r"(^|/)playwright\.config\.", "Playwright"),
               (r"(^|/)tox\.ini$", "tox"), (r"(^|/)\.coveragerc$", "coverage.py")]
    for c in out["config_files"]:
        for rx, nm in cfg_map:
            if re.search(rx, c["path"]):
                tf[nm].append(ev(c["path"], None, "config-file-present"))
    for t, p in out.pop("_pyproject_tools", []):
        if t == "pytest":
            tf["pytest"].append(ev(p, _ln(reader, p, "[tool.pytest"), "parse:pyproject.toml"))
        elif t == "coverage":
            tf["coverage.py"].append(ev(p, _ln(reader, p, "[tool.coverage"), "parse:pyproject.toml"))
    for nm, p in out.pop("_inline_test_cfg", []):
        tf[nm].append(ev(p, _ln(reader, p, '"jest"'), "parse:package.json"))
    for p in by_name.get("setup.cfg", []):
        if "[tool:pytest]" in reader.text(p):
            tf["pytest"].append(ev(p, _ln(reader, p, "[tool:pytest]"), "parse:setup.cfg"))
    out["test_frameworks"] = [{"name": k, "evidence": sorted(v, key=lambda e: (e["file"] or "", e["method"]))}
                              for k, v in sorted(tf.items())]

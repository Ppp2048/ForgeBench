"""End-to-end: analyse the polyglot fixture repo and check facts, schema, determinism and caching."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from forgebench.intel.pipeline import analyze
from forgebench.intel.validate import validate_dir

QUIET = lambda *a, **k: None  # noqa: E731


def load(out: Path, name: str) -> dict:
    return json.loads((out / "artifacts" / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def run(polyglot_repo, tmp_path_factory):
    base = tmp_path_factory.mktemp("run")
    out, cache = base / "out", base / "cache"
    manifest = analyze(str(polyglot_repo), out, cache_dir=cache, workdir=base / "work", log=QUIET)
    return {"repo": polyglot_repo, "out": out, "cache": cache, "base": base, "manifest": manifest,
            "a": {n["name"]: load(out, n["name"])["data"] for n in manifest["artifacts"]}}


# ------------------------------------------------------------------ manifest & contract

def test_manifest_validates(run):
    assert validate_dir(run["out"]) == []


def test_manifest_pins_commit_and_never_executes(run, git):
    m = run["manifest"]
    head = git(run["repo"], "rev-parse", "HEAD")
    assert m["repository"]["commit"] == head
    assert m["analysis_options"]["executes_repository_code"] is False
    for art in m["artifacts"]:
        env = json.loads((run["out"] / art["path"]).read_text(encoding="utf-8"))
        assert env["commit"] == head and env["snapshot_id"] == m["repository"]["snapshot_id"]


def test_language_support_levels(run):
    langs = {l["name"]: l for l in run["manifest"]["languages"]}
    assert {"Python", "Java", "TypeScript"} <= set(langs)
    assert all(l["support"] == "full" for l in langs.values())


def test_tampered_artifact_fails_validation(run, tmp_path):
    copy = tmp_path / "out"
    shutil.copytree(run["out"], copy)
    p = copy / "artifacts" / "symbols.json"
    p.write_text(p.read_text(encoding="utf-8").replace('"kind"', '"kinD"', 1), encoding="utf-8")
    errs = validate_dir(copy)
    assert any("sha256" in e for e in errs)


def test_deterministic_and_cached(run, tmp_path):
    out2 = tmp_path / "out2"
    m2 = analyze(str(run["repo"]), out2, cache_dir=run["cache"], workdir=tmp_path / "w", log=QUIET)
    for a, b in zip(run["manifest"]["artifacts"], m2["artifacts"]):
        assert a["sha256"] == b["sha256"], a["name"]
    assert (run["out"] / "manifest.json").read_bytes() == (out2 / "manifest.json").read_bytes()
    stats = json.loads((out2 / "run.json").read_text(encoding="utf-8"))
    parse = stats.get("parse") or stats
    assert parse["cache_hits"] == parse["parsed"] > 0  # every parsed file came from the cache


# ------------------------------------------------------------------ ingestion

def test_binary_skipped_and_malformed_reported(run):
    d = run["a"]["diagnostics"]
    assert {s["path"]: s["reason"] for s in d["skipped_files"]} == {"data.bin": "binary"}
    assert [p["file"] for p in d["parse_errors"]] == ["app/broken.py"]


def test_exclude_patterns(polyglot_repo, tmp_path):
    m = analyze(str(polyglot_repo), tmp_path / "o", excludes=["ignored/", "java/"], workdir=tmp_path / "w",
                log=QUIET)
    files = {f["path"] for f in load(tmp_path / "o", "files")["data"]["files"]}
    assert "ignored/secret.py" not in files and not any(f.startswith("java/") for f in files)
    assert "app/api.py" in files
    assert "Java" not in {l["name"] for l in m["languages"]}


def test_ref_checkout_of_older_commit(polyglot_repo, git, tmp_path):
    first = git(polyglot_repo, "rev-parse", "HEAD")
    m = analyze(str(polyglot_repo), tmp_path / "o", ref=first, workdir=tmp_path / "w", log=QUIET)
    assert m["repository"]["commit"] == first
    assert m["repository"].get("dirty_files") in (None, [])


# ------------------------------------------------------------------ tech detection

def test_tech_detection(run):
    t = run["a"]["tech"]
    fw = {f["name"] for f in t["frameworks"]}
    assert {"FastAPI", "SQLAlchemy", "Express", "TypeORM", "Spring Web MVC", "Spring Data JPA"} <= fw
    assert {f["name"] for f in t["test_frameworks"]} >= {"pytest", "Jest", "JUnit 5"}
    assert {p["name"] for p in t["package_managers"]} >= {"npm", "Maven"}
    boot = next(d for d in t["dependencies"] if d["name"].endswith("spring-boot-starter-web"))
    assert boot["spec"] == "3.3.0"  # ${boot.version} substituted from <properties>
    fastapi = next(d for d in t["dependencies"] if d.get("key") == "fastapi")
    assert fastapi["evidence"]["file"] == "pyproject.toml" and fastapi["evidence"]["lines"][0] == 4


# ------------------------------------------------------------------ call graph

def edges(run):
    return {(e["caller"], e["callee"]): e for e in run["a"]["callgraph"]["edges"]}


def test_call_edges_resolved_with_confidence(run):
    e = edges(run)
    cases = {
        ("app/api.py#read_item", "app/service.py#load"): ("high", "module-attribute"),
        ("app/service.py#load", "app/service.py#_normalise"): ("high", "same-file"),
        ("app/service.py#load", "app/models.py#Item"): ("high", "import-binding"),
        ("app/service.py#Store.put", "app/service.py#Base.describe"): ("medium", "self-method"),
        ("web/src/server.ts#<module>", "web/src/lib/format.ts#format"): ("high", "import-binding"),
        ("web/src/users.ts#<module>", "web/src/lib/format.ts#format"): ("high", "import-binding"),
        ("java/src/main/java/com/ex/OwnerService.java#OwnerService.name",
         "java/src/main/java/com/ex/OwnerRepository.java#OwnerRepository.findById"): ("medium", "declared-type"),
    }
    for key, (conf, res) in cases.items():
        assert key in e, key
        assert (e[key]["confidence"], e[key]["resolution"]) == (conf, res), key


def test_no_edge_claims_compiler_confirmation(run):
    for e in run["a"]["callgraph"]["edges"]:
        assert e["basis"] == "inferred" and e["evidence_type"] == "static-syntactic"


def test_external_and_unresolved_calls_are_separate(run):
    cg = run["a"]["callgraph"]
    ext = {(x["caller"], x["package"]) for x in cg["external"]}
    assert ("app/service.py#save", "requests") in ext
    assert all(u["reason"] for u in cg["unresolved"])
    internal = {e["callee"] for e in cg["edges"]}
    assert not any(c.startswith("requests") for c in internal)


def test_inheritance(run):
    inh = run["a"]["callgraph"]["inheritance"]
    rel = {(i["class"], i["base"]): i for i in inh}
    assert rel[("app/service.py#Store", "Base")]["target"] == "app/service.py#Base"
    # `Base = declarative_base()` is a runtime value, not a class: reported, not guessed
    assert rel[("app/models.py#Item", "Base")]["target"] is None


# ------------------------------------------------------------------ dependencies

def test_dependency_cycles(run):
    cycles = run["a"]["dependencies"]["cycles"]["file"]
    members = [set(c["members"]) for c in cycles]
    assert {"app/cycle_a.py", "app/cycle_b.py"} in members


def test_tsconfig_paths_resolve(run):
    fg = run["a"]["dependencies"]["file_graph"]
    pairs = {(e["from"], e["to"]) for e in fg["edges"]}
    assert ("web/src/users.ts", "web/src/lib/format.ts") in pairs     # via "@lib/*" alias in JSONC tsconfig
    assert ("web/src/server.ts", "web/src/lib/index.ts") in pairs


# ------------------------------------------------------------------ API & DB

def test_endpoints(run):
    eps = {(tuple(e["methods"]), e["path"]): e for e in run["a"]["api"]["endpoints"]}
    assert set(eps) == {
        (("GET",), "/api/v1/items/{item_id}"), (("POST",), "/api/v1/items/"), (("GET",), "/api/v1/items/health"),
        (("GET",), "/health"), (("GET",), "/users/:id"),
        (("GET",), "/owners/{id}"), (("POST",), "/owners"),
    }
    read = eps[(("GET",), "/api/v1/items/{item_id}")]
    assert read["handler"] == "app/api.py#read_item" and read["auth"]["required"] is True
    assert read["evidence"]["file"] == "app/api.py" and read["evidence"]["lines"][0] == 10
    assert eps[(("POST",), "/api/v1/items/")]["request_models"][0]["symbol"] == "app/models.py#Item"
    assert eps[(("POST",), "/owners")]["auth"]["required"] is True          # @PreAuthorize
    assert eps[(("GET",), "/owners/{id}")]["auth"]["required"] is None
    assert eps[(("GET",), "/users/:id")]["auth"]["required"] is True        # requireAuth middleware


def test_orm_models_and_migrations(run):
    db = run["a"]["database"]
    models = {(m["orm"], m["name"]): m.get("table") for m in db["models"]}
    assert models == {("SQLAlchemy", "Item"): "items", ("SQLAlchemy", "Owner"): "owners",
                      ("JPA", "Owner"): "owners", ("JPA", "Pet"): "Pet",
                      ("TypeORM", "User"): "app_users", ("TypeORM", "Team"): "team"}
    alembic = next(m for m in db["migrations"] if m["tool"] == "alembic")
    assert [i["revision"] for i in alembic["items"]] == ["aaa111", "bbb222"]


# ------------------------------------------------------------------ tests & architecture

def test_test_discovery(run):
    t = run["a"]["tests"]
    ids = {c.get("id") or c.get("name") for c in t["test_cases"]}
    assert {"tests/test_api.py#test_health", "tests/test_api.py#test_load", "tests/test_api.py#TestStore.test_put",
            "java/src/test/java/com/ex/OwnerControllerTest.java#OwnerControllerTest.showsOwner"} <= ids
    assert len(t["test_cases"]) == 6
    levels = {c.get("id"): c["level"] for c in t["test_cases"]}
    assert levels["tests/test_api.py#test_load"] == "integration"   # uses the `client` fixture
    assert {c["command"] for c in t["commands"]} >= {"pytest", "mvn test", "npm run test"}
    assert {f["name"] for f in t["fixtures"]} >= {"client", "setUp", "beforeEach"}


def test_architecture(run):
    a = run["a"]["architecture"]
    kinds = {(e["kind"], e.get("file")) for e in a["entry_points"]}
    assert ("web-app-object", "app/main.py") in kinds
    assert ("server-listen", "web/src/server.ts") in kinds
    assert ("java-main", "java/src/main/java/com/ex/OwnerController.java") in kinds
    layer = {f: l["layer"] if isinstance(l, dict) else l for f, l in a["file_layers"].items()} \
        if isinstance(a["file_layers"], dict) else {x["file"]: x["layer"] for x in a["file_layers"]}
    assert layer["tests/test_api.py"] == "test"
    assert layer["app/alembic/versions/001_init.py"] == "migration"
    assert layer["app/api.py"] == layer["java/src/main/java/com/ex/OwnerController.java"]


def test_every_evidence_record_names_a_real_file(run):
    repo = run["repo"]

    def walk(o):
        if isinstance(o, dict):
            if {"file", "lines", "method", "confidence", "basis"} <= set(o) and o["file"]:
                yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)

    n = 0
    for data in run["a"].values():
        for ev in walk(data):
            p = repo / ev["file"]
            assert p.is_file(), ev
            if ev["lines"]:
                total = len(p.read_bytes().splitlines()) or 1
                assert 1 <= ev["lines"][0] <= ev["lines"][-1] <= total, ev
            n += 1
    assert n > 50


def test_plain_directory_respects_gitignore(tmp_path):
    from conftest import POLYGLOT, write_tree
    src = tmp_path / "plain"
    write_tree(src, {k: v for k, v in POLYGLOT.items() if k.startswith(("app/", ".gitignore", "ignored/"))})
    (src / "app" / "run.log").write_text("noise", encoding="utf-8")
    m = analyze(str(src), tmp_path / "o", workdir=tmp_path / "w", log=QUIET)
    assert m["repository"]["commit"] is None and m["repository"]["snapshot_id"]
    files = {f["path"] for f in load(tmp_path / "o", "files")["data"]["files"]}
    assert "app/api.py" in files
    assert "ignored/secret.py" not in files and "app/run.log" not in files
    assert validate_dir(tmp_path / "o") == []


def test_unittest_methods_inherited_from_mixins_are_expanded(tmp_path):
    """Mirrors more-itertools' PeekableMixinTests: pytest collects mixin tests once per TestCase subclass."""
    from conftest import write_tree
    write_tree(tmp_path / "r", {
        "tests/test_mix.py": (
            "from unittest import TestCase\n\n\n"
            "class Mixin:\n    def test_shared(self):\n        pass\n\n    def test_overridden(self):\n        pass\n\n\n"
            "class ATests(Mixin, TestCase):\n    def test_own(self):\n        pass\n\n\n"
            "class BTests(Mixin, TestCase):\n    def test_overridden(self):\n        pass\n\n\n"
            "class CTests(ATests):\n    pass\n"),
    })
    analyze(str(tmp_path / "r"), tmp_path / "o", workdir=tmp_path / "w", log=QUIET)
    cases = {c["id"]: c for c in load(tmp_path / "o", "tests")["data"]["test_cases"]}
    p = "tests/test_mix.py#"
    assert set(cases) == {p + "ATests.test_own", p + "ATests.test_shared", p + "ATests.test_overridden",
                          p + "BTests.test_overridden", p + "BTests.test_shared",
                          p + "CTests.test_own", p + "CTests.test_shared", p + "CTests.test_overridden"}
    inh = cases[p + "ATests.test_shared"]
    assert inh["inherited_from"] == p + "Mixin.test_shared"
    assert inh["evidence"]["basis"] == "inferred" and inh["evidence"]["lines"] == [5, 6]
    assert "inherited_from" not in cases[p + "BTests.test_overridden"]   # override is the subclass's own

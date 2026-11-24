"""Phase 4 unit tests (host-only logic) and sandbox integration tests (skipped without Docker)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from forgebench.tasks import edits, gate, junit, mutation, sandbox, spec
from forgebench.tasks.edits import AdapterDecline, Edit
from forgebench.tasks.engine import is_test_path, split_patch
from forgebench.tasks.package import schema, validate_task


# ----------------------------------------------------------------------------- edits
def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())
    return tmp_path


def test_edit_insert_before_uses_anchor_indent_and_counts(tmp_path):
    t = _tree(tmp_path, {"a.py": "def f():\n    if x:\n        count = q.one()\n    count = q.one()\n"})
    edits.apply(t, [Edit("a.py", "insert_before", r"^[ \t]*count = q\.one\(\)", "{indent}pre()\n", count=2, regex=True)])
    assert (t / "a.py").read_text() == "def f():\n    if x:\n        pre()\n        count = q.one()\n    pre()\n    count = q.one()\n"


def test_edit_declines_on_wrong_anchor_count(tmp_path):
    t = _tree(tmp_path, {"a.py": "x = 1\nx = 1\n"})
    with pytest.raises(AdapterDecline, match="found 2x, expected 1x"):
        edits.apply(t, [Edit("a.py", "replace", "x = 1", "x = 2")])


def test_edit_region_limits_search(tmp_path):
    t = _tree(tmp_path, {"a.py": "def a(limit=1):\n    pass\n@router\ndef b(limit=1):\n    pass\n"})
    edits.apply(t, [Edit("a.py", "replace", "limit=1", "limit=1, q=None", within=("\ndef b(", "\n@router"))])
    assert "def a(limit=1)" in (t / "a.py").read_text() and "def b(limit=1, q=None)" in (t / "a.py").read_text()


def test_edit_refuses_crlf_and_existing_create(tmp_path):
    t = _tree(tmp_path, {"a.py": "x = 1\r\n", "b.py": ""})
    with pytest.raises(AdapterDecline, match="CRLF"):
        edits.apply(t, [Edit("a.py", "replace", "x = 1", "x = 2")])
    with pytest.raises(AdapterDecline, match="already exists"):
        edits.apply(t, [Edit("b.py", "create", text="y")])


def test_append_before_last_brace(tmp_path):
    t = _tree(tmp_path, {"A.java": "class A {\n\tint x;\n}\n"})
    edits.apply(t, [Edit("A.java", "append_before_last_brace", text="\n\tvoid m() {\n\t}\n")])
    assert (t / "A.java").read_text() == "class A {\n\tint x;\n\n\tvoid m() {\n\t}\n}\n"


# ----------------------------------------------------------------------------- patches
PATCH = """diff --git a/app/x.py b/app/x.py
index 1..2 100644
--- a/app/x.py
+++ b/app/x.py
@@ -1,3 +1,5 @@
 a = 1
+if a == 1:
+    b = a + 1
 c = 3
 d = 4
diff --git a/tests/test_x.py b/tests/test_x.py
new file mode 100644
--- /dev/null
+++ b/tests/test_x.py
@@ -0,0 +1,1 @@
+def test_x(): assert True
"""


def test_split_patch_and_test_paths():
    parts = split_patch(PATCH)
    assert sorted(parts) == ["app/x.py", "tests/test_x.py"]
    assert is_test_path("tests/test_x.py") and is_test_path("src/test/java/a/FooTests.java")
    assert not is_test_path("app/x.py") and not is_test_path("src/main/java/a/Foo.java")


def test_added_lines_skip_tests_and_track_numbers():
    assert mutation.added_lines(PATCH, is_test_path) == {"app/x.py": [2, 3]}


# ----------------------------------------------------------------------------- mutation
def test_python_mutants_are_generated_only_on_added_lines_and_classified_statically():
    src = "a = 1\nif a == 1:\n    b = a + 1\nc = 3\n"
    muts, na = mutation.generate({"app/x.py": src}, {"app/x.py": [2, 3]}, "python")
    lines = {m.line for m in muts}
    assert lines <= {2, 3}
    ops = {m.operator for m in muts}
    assert {"ROR", "AOR", "NEG"} <= ops
    assert "LCR" in na  # no and/or on the added lines
    ror = next(m for m in muts if m.operator == "ROR")
    assert ror.mutated == "if a != 1:"
    assert mutation.static_check(src, mutation.mutate_text(src, ror), "python") == (None, "")


def test_python_invalid_and_equivalent_mutants_never_count():
    src = "x = (\n    1\n)\n"
    bad = mutation.Mutant("m1", "STMT", "a.py", 2, "    1", "    pass", "")
    assert mutation.static_check(src, mutation.mutate_text(src, bad), "python")[0] == "invalid"
    same = "x = 1\n"
    assert mutation.static_check(same, "x = (1)\n", "python")[0] == "equivalent"
    ms = [mutation.Mutant(f"m{i}", "X", "a", 1, "", "", "", status=s)
          for i, s in enumerate(["killed", "killed", "survived", "invalid", "invalid", "equivalent"])]
    sc = mutation.score(ms)
    assert sc["score"] == round(2 / 3, 4) and sc["invalid"] == 2 and sc["equivalent"] == 1


def test_java_static_check_and_semantic_defect_matching_ignores_formatting():
    ref = 'class A {\n\tString f(String v) {\n\t\tif (v.contains(",")\n\t\t\t\t|| v.contains("q")) {\n\t\t\treturn v;\n\t\t}\n\t\treturn "";\n\t}\n}\n'
    assert mutation.static_check(ref, ref.replace("\t", "  "), "java")[0] == "equivalent"
    assert mutation.static_check(ref, ref.replace("return v;\n\t\t}", "return v;\n"), "java")[0] == "invalid"
    [m] = mutation.semantic({"A.java": ref}, [{"name": "n", "description": "d", "path": "A.java",
                                               "find": 'if (v.contains(",") || v.contains("q"))', "replace": "if (false)"}])
    assert m.status == "pending" and m.line == 3
    assert "if (false) {" in mutation.mutate_text(ref, m)
    [miss] = mutation.semantic({"A.java": ref}, [{"name": "z", "description": "d", "path": "A.java", "find": "nope", "replace": ""}])
    assert miss.status == "invalid"


def test_semantic_defect_sites_unique_all_or_indexed():
    ref = "if a:\n    q = q.where(x.icontains(t, autoescape=True))\nif b:\n    r = r.where(\n        x.icontains(t, autoescape=True)\n    )\n"
    d = {"name": "n", "description": "d", "path": "a.py", "find": "autoescape=True", "replace": "autoescape=False"}
    [amb] = mutation.semantic({"a.py": ref}, [d])
    assert amb.status == "invalid" and "2x" in amb.reason
    [every] = mutation.semantic({"a.py": ref}, [{**d, "occurrence": "all"}])
    assert mutation.mutate_text(ref, every).count("autoescape=False") == 2 and "(2 sites)" in every.description
    [last] = mutation.semantic({"a.py": ref}, [{**d, "find": "x.icontains(t, autoescape=True)", "replace": "x.contains(t)",
                                                "occurrence": -1}])
    out = mutation.mutate_text(ref, last)
    assert out.count("x.contains(t)") == 1 and last.line == 5
    assert mutation.static_check(ref, out, "python") == (None, "")


def test_python_deletion_mutants_skip_continuation_lines():
    src = "q = (\n    select(x)\n    .where(y)\n)\nrun(q)\n"
    muts, _ = mutation.generate({"a.py": src}, {"a.py": [1, 2, 3, 4, 5]}, "python")
    assert [m.line for m in muts if m.operator == "STMT"] == [5]


def test_selection_keeps_semantic_defects_and_round_robins_operators():
    ms = [mutation.Mutant(f"s{i}", "semantic:x", "a", 1, "", "", "", kind="semantic") for i in range(3)]
    ms += [mutation.Mutant(f"r{i}", "ROR", "a", i, "", "", "") for i in range(10)]
    ms += [mutation.Mutant(f"t{i}", "STR", "a", i, "", "", "") for i in range(10)]
    chosen = mutation.select(ms, cap=7)
    assert [m.id for m in chosen] == ["s0", "s1", "s2", "r0", "t0", "r1", "t1"]
    assert sum(m.status == "not_selected" for m in ms) == 16


# ----------------------------------------------------------------------------- spec
def _spec(**over):
    s = {"title": "Filter Items", "problem_statement": "Users cannot narrow the list of items by title.",
         "interface": {"method": "GET", "path": "/items/"}, "requirements": ["GET /items/ accepts `title`."],
         "acceptance_criteria": [{"id": "AC1", "given": "items", "when": "GET /items/?title=a", "then": "only matches", "source": "x"}],
         "non_functional": ["no deps"], "edge_cases": ["empty"], "out_of_scope": ["fuzzy"], "preserve": ["old behaviour"],
         "decisions": [{"topic": "matching", "choice": "substring", "basis": "x"}]}
    s.update(over)
    return spec.build(s, {"id": "F-0123456789", "name": "n", "pattern": "list-filter", "family": "f", "entity": "Item",
                          "clarity": {"open_choices": []}, "acceptance_criteria": [{"id": "AC1"}]})


def test_spec_check_clean_and_findings():
    assert spec.check(_spec(), {"AC1": ["test_a"]}, {"test_a"}, set()) == []
    rules = {i["rule"] for i in spec.check(_spec(requirements=["Handle errors appropriately, etc."]), {}, set(), {"helper_fn"})}
    assert {"vague-wording", "acceptance-untested"} <= rules
    leak = spec.check(_spec(requirements=["Call ensure_title_available first."]), {"AC1": ["t"]}, {"t"}, {"ensure_title_available"})
    assert [i["rule"] for i in leak] == ["implementation-leak"]
    ph = spec.check(_spec(acceptance_criteria=[{"id": "AC1", "given": "x", "when": "GET ?title=<text>", "then": "y", "source": "s"}]),
                    {"AC1": ["t"]}, {"t"}, set())
    assert [i["rule"] for i in ph] == ["unresolved-placeholder"]


def test_new_symbols_and_markdown():
    patch = "+++ b/a.py\n+def ensure_x(a):\n+COLUMNS = [1]\n+++ b/B.java\n"
    assert spec.new_symbols(patch, "python") == {"ensure_x", "COLUMNS"}
    assert spec.new_symbols("+\tprivate boolean isTaken(String t) {\n", "java") == {"isTaken"}
    md = spec.render_md(_spec(), "t1")
    assert md.startswith("# Filter Items") and "| AC1 |" in md and "## Existing behaviour that must be preserved" in md


# ----------------------------------------------------------------------------- gate
def _evidence(**over):
    ev = {"spec_issues": [],
          "reproducibility": {"commit": "a" * 40, "tree": "b" * 40, "head_matches": True, "clean": True, "tree_stable": True,
                              "patches_apply": True},
          "base": {"summary": {}, "failing": []},
          "reference": {"build_error": None, "feature_failing": [], "feature_missing": [], "regressions": []},
          "fail_to_pass": {"fail_to_pass": ["t1", "t2", "t3"], "unjustified_base_passes": []},
          "flakiness": {"reruns": 2, "flaky": []}, "lint": {"ok": True, "detail": "clean"},
          "scope": {"ok": True, "detail": ""},
          "mutation": {"killed": 8, "survived": 1, "invalid": 3, "equivalent": 1, "score": 0.8889, "semantic_killed": 3,
                       "semantic_valid": 3}}
    for k, v in over.items():
        ev[k] = {**ev[k], **v} if isinstance(v, dict) else v
    return ev


def test_gate_accepts_clean_evidence():
    v = gate.evaluate(_evidence())
    assert v["verdict"] == "accepted" and v["failed_checks"] == []


@pytest.mark.parametrize("over,check", [
    ({"spec_issues": [{"rule": "vague-wording", "detail": "etc"}]}, "spec-unambiguous"),
    ({"reference": {"feature_failing": ["t1"]}}, "reference-passes"),
    ({"reference": {"build_error": "compilation error"}}, "reference-passes"),
    ({"reference": {"timed_out": True}}, "reference-passes"),
    ({"fail_to_pass": {"unjustified_base_passes": ["t9"]}}, "fail-to-pass"),
    ({"reference": {"regressions": ["x::y"]}}, "no-regressions"),
    ({"mutation": {"killed": 3, "survived": 3, "score": 0.5}}, "detects-defects"),
    ({"mutation": {"semantic_killed": 2}}, "detects-defects"),
    ({"reproducibility": {"tree_stable": False}}, "start-reproducible"),
    ({"flakiness": {"flaky": ["t1"]}}, "deterministic"),
    ({"flakiness": {"timed_out": ["rerun-2"]}}, "deterministic"),
])
def test_gate_rejections(over, check):
    v = gate.evaluate(_evidence(**over))
    assert v["verdict"] == "rejected" and check in v["failed_checks"]


def test_invalid_mutants_cannot_lift_a_low_score():
    """Counting 20 invalid mutants as killed would give 23/26; the gate must see 3/6."""
    ms = [mutation.Mutant(f"k{i}", "X", "a", 1, "", "", "", status="killed") for i in range(3)]
    ms += [mutation.Mutant(f"s{i}", "X", "a", 1, "", "", "", status="survived") for i in range(3)]
    ms += [mutation.Mutant(f"i{i}", "X", "a", 1, "", "", "", status="invalid") for i in range(20)]
    sc = mutation.score(ms)
    assert sc["score"] == 0.5
    assert "detects-defects" in gate.evaluate(_evidence(mutation={**sc, "semantic_killed": 0, "semantic_valid": 0}))["failed_checks"]


def test_timeouts_cannot_lift_a_score_or_kill_a_semantic_defect():
    """8 real kills + 3 timeouts + 1 survivor: reported 11/12, but the gate sees 8/12 (< 0.75)."""
    ms = [mutation.Mutant(f"k{i}", "X", "a", 1, "", "", "", status="killed") for i in range(8)]
    ms += [mutation.Mutant(f"t{i}", "X", "a", 1, "", "", "", status="killed", timed_out=True) for i in range(3)]
    ms += [mutation.Mutant("s", "X", "a", 1, "", "", "", status="survived")]
    sc = mutation.score(ms)
    assert sc["score"] == 0.9167 and sc["score_without_timeouts"] == 0.6667 and sc["timeouts_counted_as_killed"] == 3
    v = gate.evaluate(_evidence(mutation={**sc, "semantic_killed": 0, "semantic_valid": 0}))
    assert "detects-defects" in v["failed_checks"]
    sem = mutation.Mutant("d", "semantic:x", "a", 1, "", "", "", kind="semantic", status="killed", timed_out=True)
    sc2 = mutation.score([*[mutation.Mutant(f"k{i}", "X", "a", 1, "", "", "", status="killed") for i in range(8)], sem])
    assert "detects-defects" in gate.evaluate(_evidence(mutation=sc2))["failed_checks"]


# ----------------------------------------------------------------------------- junit / schema
def test_junit_parsing_keeps_failures(tmp_path):
    (tmp_path / "a.xml").write_text(
        '<testsuite><testcase classname="m" name="ok" time="0.1"/><testcase classname="m" name="bad">'
        '<failure message="boom"/></testcase><testcase classname="m" name="skip"><skipped/></testcase></testsuite>')
    (tmp_path / "b.xml").write_text('<testsuite><testcase classname="m" name="bad" time="1"/></testsuite>')
    res = junit.parse_dir(tmp_path)
    assert res["m::bad"]["outcome"] == "failed" and res["m::bad"]["message"] == "boom"
    assert junit.summary(res) == {"total": 3, "passed": 1, "failed": 1, "error": 0, "skipped": 1}


def test_task_schema_rejects_incomplete_documents():
    assert schema()["properties"]["schema"]["const"] == "forgebench.task"
    errs = validate_task({"schema": "forgebench.task", "schema_version": "1.0.0"})
    assert any("required property" in e for e in errs)


# ----------------------------------------------------------------------------- adapters (host-only)
def test_adapters_decline_unknown_layouts(tmp_path):
    from forgebench.tasks.adapters import plan_for
    cand = {"pattern": "list-filter", "entity": "Item", "components": [], "behavior": {}}
    plan, declines = plan_for(tmp_path, None, cand)
    assert plan is None and {d["adapter"] for d in declines} == {"fastapi-sqlmodel", "spring-mvc-jpa", "fastapi-layered"}


def test_base_image_digests_come_from_the_build_log(tmp_path):
    dockerfile = ("FROM ghcr.io/astral-sh/uv:0.9.7 AS uv\nFROM python:3.14-slim AS app\n"
                  "COPY --from=uv /uv /bin/uv\nCOPY --from=busybox:1.36 /bin/sh /x\nFROM app\n")
    assert sandbox.from_refs(dockerfile) == ["ghcr.io/astral-sh/uv:0.9.7", "python:3.14-slim", "busybox:1.36"]
    d1, d2 = "a" * 64, "b" * 64
    log = (f"#2 [internal] load metadata for docker.io/library/python:3.14-slim\n"
           f"#5 FROM docker.io/library/python:3.14-slim@sha256:{d1}\n"
           f"#6 FROM ghcr.io/astral-sh/uv:0.9.7@sha256:{d2}\n")
    got = sandbox.base_digests_from_log(log, sandbox.from_refs(dockerfile) + [f"maven:3@sha256:{d1}"])
    assert got == {"ghcr.io/astral-sh/uv:0.9.7": f"sha256:{d2}", "python:3.14-slim": f"sha256:{d1}",
                   "busybox:1.36": None, f"maven:3@sha256:{d1}": f"sha256:{d1}"}
    # an old log is trusted only when it exported this very image
    lp = tmp_path / "image-build.log"
    lp.write_text(log + f"#13 exporting manifest list sha256:{'c' * 64} done\n", encoding="utf-8")
    assert sandbox._read_digests(lp, "sha256:" + "d" * 64, ["python:3.14-slim"]) is None
    assert sandbox._read_digests(lp, "sha256:" + "c" * 64, ["python:3.14-slim"]) == {"python:3.14-slim": f"sha256:{d1}"}


# ----------------------------------------------------------------------------- sandbox (Docker)
docker = pytest.mark.skipif(not sandbox.available(), reason="Docker with a Linux engine is not available")
IMAGE = "python:3.12-slim"


def _have(image: str) -> bool:
    return sandbox.image_info(image) is not None


@docker
def test_sandbox_has_no_network_and_only_sees_its_mounts(tmp_path):
    if not _have(IMAGE):
        pytest.skip(f"{IMAGE} not present locally (no pulls in tests)")
    ws, out = tmp_path / "ws", tmp_path / "out"
    ws.mkdir()
    (ws / "probe.py").write_text(
        "import json, os, socket\n"
        "try:\n    socket.create_connection(('1.1.1.1', 53), timeout=3); net = True\nexcept OSError:\n    net = False\n"
        "json.dump({'net': net, 'work': sorted(os.listdir('/work')), 'uid0_nnp': open('/proc/self/status').read().count('NoNewPrivs:\\t1')},"
        " open('/out/probe.json', 'w'))\n")
    r = sandbox.run(IMAGE, "python /work/probe.py", ws, out, timeout=120)
    assert r.exit_code == 0, r.stderr
    probe = json.loads((out / "probe.json").read_text())
    assert probe == {"net": False, "work": ["probe.py"], "uid0_nnp": 1}
    assert r.network == "none"


@docker
def test_sandbox_timeout_kills_the_container(tmp_path):
    if not _have(IMAGE):
        pytest.skip(f"{IMAGE} not present locally (no pulls in tests)")
    (tmp_path / "ws").mkdir()
    r = sandbox.run(IMAGE, "sleep 60", tmp_path / "ws", tmp_path / "out", timeout=5)
    assert r.timed_out and r.exit_code is None
    rid = r.command[r.command.index("--name") + 1]     # only this run's container (others may be running)
    names = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    assert rid not in names


@docker
def test_mutant_runs_are_classified_from_junit(tmp_path):
    """End to end on a dependency-free fixture: a killed, a surviving and an invalid mutant."""
    if not _have(IMAGE):
        pytest.skip(f"{IMAGE} not present locally (no pulls in tests)")
    from forgebench.tasks import validate

    class Prof:
        language = "python"

        def test_script(self, selection):
            return ("mkdir -p /out/junit && cd /work && python -m unittest -q 2>/out/log.txt; ec=$?; "
                    "python /work/tojunit.py $ec; exit $ec")

        def env(self):
            return {}

        def services(self):
            return []

    full = tmp_path / "full"
    full.mkdir()
    (full / "calc.py").write_bytes(b"def double(x):\n    return x * 2\n\n\ndef label(x):\n    return 'big' if x > 10 else 'small'\n")
    (full / "test_calc.py").write_bytes(b"import unittest\nfrom calc import double\n\n\nclass T(unittest.TestCase):\n"
                                        b"    def test_double(self):\n        self.assertEqual(double(3), 6)\n")
    (full / "tojunit.py").write_text("import sys\nok = sys.argv[1] == '0'\nopen('/out/junit/r.xml','w').write("
                                     "'<testsuite><testcase classname=\"test_calc.T\" name=\"test_double\">' + ('' if ok else '<failure/>') + "
                                     "'</testcase></testsuite>')\n")
    runner = validate.Runner(Prof(), IMAGE, timeout=120)
    src = (full / "calc.py").read_bytes().decode()
    muts = [mutation.Mutant("k", "AOR", "calc.py", 2, "    return x * 2", "    return x * 3", "x*2 -> x*3"),
            mutation.Mutant("s", "ROR", "calc.py", 6, "    return 'big' if x > 10 else 'small'",
                            "    return 'big' if x >= 10 else 'small'", "untested branch")]
    for m in muts:
        assert mutation.static_check(src, mutation.mutate_text(src, m), "python") == (None, "")
    validate.run_mutants(runner, full, muts, ["test_calc.py"], "python", tmp_path / "mut", workers=2)
    assert [(m.id, m.status) for m in muts] == [("k", "killed"), ("s", "survived")]
    assert mutation.score(muts)["score"] == 0.5


def test_patches_apply_with_lf_whatever_the_host_git_config(tmp_path):
    """Windows git with core.autocrlf=true writes CRLF on `git apply`; trees must stay byte-identical to Linux."""
    from forgebench.tasks.engine import _apply_plain
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "x.py").write_bytes(b"a = 1\nc = 3\nd = 4\n")
    _apply_plain(tmp_path, PATCH)
    data = (tmp_path / "app" / "x.py").read_bytes()
    assert b"\r" not in data and data.startswith(b"a = 1\nif a == 1:\n")
    assert b"\r" not in (tmp_path / "tests" / "test_x.py").read_bytes()

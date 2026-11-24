"""Test architecture discovery. Test commands are *inferred* and never executed here."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import PurePosixPath

from .evidence import HIGH, INFERRED, LOW, MEDIUM, OBSERVED, ev
from .index import RepoIndex

PY_TESTCASE_BASES = re.compile(r"(^|\.)(TestCase|TransactionTestCase|SimpleTestCase|LiveServerTestCase|"
                               r"APITestCase|IsolatedAsyncioTestCase|AsyncTestCase|AioHTTPTestCase)$")
JS_TEST_CALLS = {"it", "test", "specify"}
JS_SUITE_CALLS = {"describe", "suite", "context"}
JS_HOOKS = {"beforeEach", "afterEach", "beforeAll", "afterAll", "before", "after"}
JAVA_TEST_ANN = {"Test", "ParameterizedTest", "RepeatedTest", "TestFactory", "TestTemplate"}
JAVA_FIXTURE_ANN = {"BeforeEach", "AfterEach", "BeforeAll", "AfterAll", "Before", "After", "BeforeClass",
                    "AfterClass", "BeforeMethod", "AfterMethod"}
JAVA_INTEGRATION_ANN = {"SpringBootTest", "Testcontainers", "DataJpaTest", "WebMvcTest", "WebFluxTest",
                        "AutoConfigureMockMvc", "JdbcTest", "DataMongoTest", "IntegrationTest"}
INTEGRATION_PATH = re.compile(r"(^|/)(integration|integration[-_]tests?|it|e2e|end[-_]to[-_]end|functional|"
                              r"acceptance|system|api[-_]tests?)(/|$)", re.I)
COVERAGE_DATA = re.compile(r"(^|/)(\.coverage(\.[^/]*)?|coverage\.xml|lcov\.info|coverage-final\.json|"
                           r"jacoco[^/]*\.(xml|exec)|clover\.xml|cobertura[^/]*\.xml|coverage\.json)$")


def _dir(p: str) -> str:
    d = str(PurePosixPath(p).parent)
    return "." if d in (".", "") else d


class TestDiscovery:
    def __init__(self, ix: RepoIndex, callgraph: dict, all_paths: list[str]):
        self.ix, self.cg, self.all_paths = ix, callgraph, all_paths
        self.cases: list[dict] = []
        self.suites: list[dict] = []
        self.fixtures: list[dict] = []
        self.factories: list[dict] = []
        self.test_files: dict[str, dict] = {}

    def run(self) -> dict:
        for path, ff in sorted(self.ix.facts.items()):
            lang = ff["language"]
            if lang == "python":
                self._python(path, ff)
            elif lang == "java":
                self._java(path, ff)
            else:
                self._js(path, ff)
        reach = self._reach()
        cmds = self._commands()
        cov = self._coverage()
        fw_used = defaultdict(set)
        for c in self.cases:
            fw_used[c["framework"]].add(c["file"])
        levels = defaultdict(int)
        for c in self.cases:
            levels[c["level"]] += 1
        return {
            "test_files": [self.test_files[k] for k in sorted(self.test_files)],
            "suites": sorted(self.suites, key=lambda s: (s["file"], s["lines"][0])),
            "test_cases": sorted(self.cases, key=lambda c: (c["file"], c["lines"][0], c["name"])),
            "fixtures": sorted(self.fixtures, key=lambda f: (f["file"], f["lines"][0])),
            "factories": sorted(self.factories, key=lambda f: (f["file"], f["lines"][0])),
            "frameworks_in_use": [{"name": k, "files": len(v)} for k, v in sorted(fw_used.items())],
            "commands": cmds, "coverage": cov, "static_test_reach": reach,
            "stats": {"test_files": len(self.test_files), "test_cases": len(self.cases),
                      "suites": len(self.suites), "fixtures": len(self.fixtures), "factories": len(self.factories),
                      "by_level": dict(sorted(levels.items())),
                      "test_cases_with_static_targets": sum(1 for r in reach["by_test"] if r["targets"]),
                      "non_test_symbols_reached": reach["non_test_symbols_reached"]},
        }

    def _file(self, path, framework, lang):
        tf = self.test_files.setdefault(path, {"path": path, "language": lang, "frameworks": set(), "cases": 0,
                                               "level": self._level_path(path)})
        tf["frameworks"].add(framework)
        return tf

    def _level_path(self, path):
        if INTEGRATION_PATH.search(path):
            return "e2e" if re.search(r"e2e|end[-_]to[-_]end", path, re.I) else "integration"
        if re.search(r"IT\.java$", path):
            return "integration"
        return "unit"

    def _case(self, path, s, framework, lang, level_hint=None, evidence_method=""):
        tf = self._file(path, framework, lang)
        tf["cases"] += 1
        level = level_hint or tf["level"]
        self.cases.append({"id": s["id"] if isinstance(s, dict) and "id" in s else s["name"],
                           "name": s["name"], "qualname": s.get("qualname", s["name"]), "file": path,
                           "lines": s["lines"], "framework": framework, "level": level,
                           "parametrized": s.get("parametrized") or None, "markers": s.get("markers") or None,
                           "evidence": ev(path, s["lines"], evidence_method, HIGH, OBSERVED),
                           "level_basis": "path, annotation, marker, framework or fixture-name rule (inferred)"})

    # ------------------------------------------------------------------ Python
    def _python(self, path, ff):
        is_testish = self.ix.is_test_file(path)
        uses_pytest = any(b.get("module", "").startswith(("pytest", "_pytest")) for b in ff["extras"].get("bindings", {}).values()) \
            or any(i["module"].startswith("pytest") for i in ff["imports"])
        for s in ff["symbols"]:
            decs = [d["name"] for d in s.get("decorators", [])]
            if s["kind"] in ("function", "method") and any(d.endswith("fixture") for d in decs):
                d = next(d for d in s.get("decorators", []) if d["name"].endswith("fixture"))
                self.fixtures.append({"name": s["name"], "symbol": s["id"], "file": path, "lines": s["lines"],
                                      "framework": "pytest", "scope": (d.get("kwargs", {}).get("scope") or {}).get("str", "function"),
                                      "autouse": (d.get("kwargs", {}).get("autouse") or {}).get("expr") == "True" or None,
                                      "shared": PurePosixPath(path).name == "conftest.py" or None,
                                      "evidence": ev(path, s["lines"], "decorator:fixture", HIGH, OBSERVED)})
                continue
            if s["kind"] == "class" and any(re.search(r"Factory$", b or "") for b in s.get("bases") or []):
                self.factories.append({"name": s["name"], "symbol": s["id"], "file": path, "lines": s["lines"],
                                       "kind": "factory_boy-style class", "bases": s.get("bases"),
                                       "evidence": ev(path, s["lines"], "base-class-name", MEDIUM, INFERRED)})
                continue
            if is_testish and s["kind"] == "function" and s["parent"] is None and \
                    re.match(r"(make|create|build)_\w+|\w+_factory$", s["name"]) and not s["name"].startswith("test"):
                self.factories.append({"name": s["name"], "symbol": s["id"], "file": path, "lines": s["lines"],
                                       "kind": "helper function", "evidence": ev(path, s["lines"], "name-pattern", LOW, INFERRED)})
            if s["kind"] in ("function", "method") and s["name"].startswith("test"):
                parent = self.ix.symbols.get(s["parent"]) if s["parent"] else None
                ok = False
                fw = "pytest"
                if parent is None:
                    ok = is_testish or uses_pytest
                elif parent["kind"] == "class":
                    bases = parent.get("bases") or []
                    if any(PY_TESTCASE_BASES.search(b or "") for b in bases):
                        ok, fw = True, "unittest" if not uses_pytest else "pytest+unittest"
                    elif parent["name"].startswith("Test") and (is_testish or uses_pytest):
                        ok = True
                    elif is_testish and self._inherits_testcase(parent["id"]):
                        ok, fw = True, "unittest"
                if not ok:
                    continue
                marks = sorted({d.split("pytest.mark.", 1)[1].split(".")[0] for d in decs if "pytest.mark." in d})
                if parent:
                    marks = sorted(set(marks) | {d.split("pytest.mark.", 1)[1] for d in [x["name"] for x in parent.get("decorators", [])] if "pytest.mark." in d})
                level = "integration" if {"integration", "e2e", "slow_integration"} & set(marks) else None
                pnames = {p.get("name") for p in s.get("params") or []}
                if level is None and pnames & {"client", "test_client", "api_client", "async_client", "app_client"}:
                    level = "integration"  # exercises the app through an HTTP test client fixture
                elif level is None and pnames & {"db", "session", "db_session", "database"}:
                    level = "integration"  # uses a database fixture
                self._case(path, {**s, "parametrized": "parametrize" in marks or None, "markers": marks},
                           fw, "python", level, "name-convention:test*")
        self._python_inherited(path, ff, is_testish, uses_pytest)

    def _python_inherited(self, path, ff, is_testish, uses_pytest):
        """Test methods a collected test class inherits from in-repo bases (mixins or other test classes).

        pytest/unittest run these once per subclass, so each becomes its own case on the subclass.
        """
        for cls in ff["symbols"]:
            if cls["kind"] != "class":
                continue
            bases = cls.get("bases") or []
            direct_tc = any(PY_TESTCASE_BASES.search(b or "") for b in bases)
            if direct_tc:
                fw = "unittest" if not uses_pytest else "pytest+unittest"
            elif cls["name"].startswith("Test") and (is_testish or uses_pytest):
                fw = "pytest"
            elif is_testish and self._inherits_testcase(cls["id"]):
                fw = "unittest"
            else:
                continue
            seen = set(self.ix.members.get(cls["id"], {}))
            queue, visited = [b for b in self._cgb()._bases(cls["id"]) if b], set()
            while queue:
                base = queue.pop(0)
                if base in visited or base not in self.ix.symbols:
                    continue
                visited.add(base)
                for name, sids in sorted(self.ix.members.get(base, {}).items()):
                    m = self.ix.symbols[sids[-1]]
                    if name in seen or m["kind"] != "method" or not name.startswith("test"):
                        continue
                    seen.add(name)
                    bfile = self.ix.symbol_file[sids[-1]]
                    tf = self._file(path, fw, "python")
                    tf["cases"] += 1
                    self.cases.append({
                        "id": f"{path}#{cls['qualname']}.{name}", "name": name,
                        "qualname": f"{cls['qualname']}.{name}", "file": path, "lines": cls["lines"],
                        "framework": fw, "level": tf["level"], "parametrized": None, "markers": None,
                        "inherited_from": m["id"],
                        "evidence": ev(bfile, m["lines"], "inherited-test-method", MEDIUM, INFERRED,
                                       note=f"defined on {self.ix.symbols[base]['qualname']}; collected via {cls['qualname']}"),
                        "level_basis": "path, annotation, marker, framework or fixture-name rule (inferred)"})
                queue.extend(b for b in self._cgb()._bases(base) if b)

    def _cgb(self):
        if getattr(self, "_cg_builder", None) is None:
            from .callgraph import CallGraphBuilder  # local import avoids a cycle at import time
            self._cg_builder = CallGraphBuilder(self.ix)
        return self._cg_builder

    def _inherits_testcase(self, sid, depth=0):
        if depth > 6 or sid is None:
            return False
        s = self.ix.symbols[sid]
        if any(PY_TESTCASE_BASES.search(b or "") for b in s.get("bases") or []):
            return True
        f = self.ix.symbol_file[sid]
        from .callgraph import CallGraphBuilder  # local import avoids a cycle at import time
        return any(self._inherits_testcase(b, depth + 1) for b in self._cgb()._bases(sid) if b)

    # ------------------------------------------------------------------ JS/TS
    def _js(self, path, ff):
        if not self.ix.is_test_file(path):
            return
        bind = ff["extras"].get("bindings", {})
        fw = "Jest/Vitest/Mocha (global)"
        mods = {b.get("module", "") for b in bind.values()}
        for m, n in (("vitest", "Vitest"), ("@playwright/test", "Playwright"), ("@jest/globals", "Jest"),
                     ("mocha", "Mocha"), ("node:test", "node:test"), ("cypress", "Cypress")):
            if m in mods:
                fw = n
        if "cypress" in path.lower():
            fw = "Cypress"
        for c in ff["calls"]:
            nm, obj = c["name"], c.get("object")
            base = obj if obj in ("test", "it", "describe") else None  # test.describe, it.each, test.skip
            title = (c.get("args") or [{}])[0].get("str") if c.get("args") else None
            if (nm in JS_SUITE_CALLS and not obj) or (base and nm in ("describe",)):
                if title is not None:
                    self.suites.append({"name": title, "file": path, "lines": [c["line"], c["line"]], "framework": fw,
                                        "evidence": ev(path, (c["line"], c["line"]), f"call:{nm}", HIGH, OBSERVED)})
            elif (nm in JS_TEST_CALLS and not obj) or (base in ("test", "it") and nm in ("only", "skip", "each", "concurrent", "todo")):
                if title is None and nm != "each":
                    continue
                level = "e2e" if fw in ("Playwright", "Cypress") else None
                self._case(path, {"name": title or "<each>", "lines": [c["line"], c["line"]],
                                  "parametrized": nm == "each" or None,
                                  "markers": [nm] if base else None},
                           fw, ff["language"], level, f"call:{(base + '.') if base else ''}{nm}")
            elif nm in JS_HOOKS and not obj:
                self.fixtures.append({"name": nm, "symbol": None, "file": path, "lines": [c["line"], c["line"]],
                                      "framework": fw, "scope": "suite" if "All" in nm or nm in ("before", "after") else "test",
                                      "evidence": ev(path, (c["line"], c["line"]), f"call:{nm}", HIGH, OBSERVED)})
        if re.search(r"(factor(y|ies)|fixtures?|mocks?|builders?)", path, re.I):
            for s in ff["symbols"]:
                if s["parent"] is None and s["kind"] in ("function", "class", "variable") and s.get("exported"):
                    self.factories.append({"name": s["name"], "symbol": s["id"], "file": path, "lines": s["lines"],
                                           "kind": "exported test helper", "evidence": ev(path, s["lines"], "path-name-pattern", LOW, INFERRED)})

    # ------------------------------------------------------------------ Java
    def _java(self, path, ff):
        for s in ff["symbols"]:
            anns = {d["name"] for d in s.get("decorators", [])}
            if s["kind"] == "method" and anns & JAVA_TEST_ANN:
                cls = self.ix.symbols.get(s["parent"]) or {}
                cls_anns = {d["name"] for d in cls.get("decorators", [])}
                imports = {i["module"] for i in ff["imports"]}
                fw = "JUnit 5" if any(m.startswith("org.junit.jupiter") for m in imports) else (
                    "JUnit 4" if any(m.startswith("org.junit") for m in imports) else (
                        "TestNG" if any(m.startswith("org.testng") for m in imports) else "JUnit"))
                level = "integration" if cls_anns & JAVA_INTEGRATION_ANN else None
                self._case(path, {**s, "parametrized": "ParameterizedTest" in anns or None,
                                  "markers": sorted(cls_anns & JAVA_INTEGRATION_ANN) or None},
                           fw, "java", level, "annotation:@" + sorted(anns & JAVA_TEST_ANN)[0])
            elif s["kind"] == "method" and anns & JAVA_FIXTURE_ANN:
                self.fixtures.append({"name": s["name"], "symbol": s["id"], "file": path, "lines": s["lines"],
                                      "framework": "JUnit/TestNG", "scope": "class" if anns & {"BeforeAll", "AfterAll", "BeforeClass", "AfterClass"} else "test",
                                      "evidence": ev(path, s["lines"], "annotation:@" + sorted(anns & JAVA_FIXTURE_ANN)[0], HIGH, OBSERVED)})
            elif s["kind"] == "class" and self.ix.is_test_file(path) and re.search(r"(Factory|Builder|Fixtures?|Mother)$", s["name"]):
                self.factories.append({"name": s["name"], "symbol": s["id"], "file": path, "lines": s["lines"],
                                       "kind": "test data class", "evidence": ev(path, s["lines"], "name-pattern", LOW, INFERRED)})

    # ------------------------------------------------------------------ reach
    def _reach(self):
        case_ids = {c["id"] for c in self.cases}
        by_test = defaultdict(set)
        for e in self.cg["edges"]:
            caller = e["caller"]
            callee_file = self.ix.symbol_file.get(e["callee"], "")
            if self.ix.is_test_file(callee_file):
                continue
            if caller in case_ids or self.ix.is_test_file(e["file"]):
                by_test[caller].add((e["callee"], e["confidence"], e["resolution"]))
        reached = {t for v in by_test.values() for t, _, _ in v}
        return {"by_test": [{"test": k, "targets": [{"symbol": t, "confidence": c, "resolution": r}
                                                   for t, c, r in sorted(v)]}
                            for k, v in sorted(by_test.items())],
                "non_test_symbols_reached": len(reached),
                "note": "direct static calls from test code to non-test code; transitive reach and dynamic "
                        "dispatch are not included; use coverage contexts for executed reach"}

    # ------------------------------------------------------------------ commands
    def _commands(self):
        tech = self.ix.tech
        out = []
        fws = {t["name"] for t in tech.get("test_frameworks", [])}
        has_py_tests = any(c["framework"].startswith(("pytest", "unittest")) for c in self.cases)
        lock_tools = {l["tool"] for l in tech.get("lockfiles", [])}
        if has_py_tests or "pytest" in fws:
            cfgs = [e for t in tech.get("test_frameworks", []) if t["name"] == "pytest" for e in t["evidence"]]
            roots = [e for e in cfgs if e.get("file") and PurePosixPath(e["file"]).name != "conftest.py"]
            dirs = sorted({_dir(e["file"]) for e in roots}) or sorted({_dir(e["file"]) for e in cfgs if e.get("file")})[:1] or ["."]
            runner = "uv run pytest" if "uv" in lock_tools else ("poetry run pytest" if "Poetry" in lock_tools else "pytest")
            for d in dirs:
                out.append({"command": runner, "cwd": d, "framework": "pytest",
                            "evidence": cfgs[:3] or [ev(None, None, "test-cases-found", MEDIUM, INFERRED)],
                            "confidence": HIGH if cfgs else MEDIUM, "basis": INFERRED})
        elif any(c["framework"] == "unittest" for c in self.cases):
            out.append({"command": "python -m unittest discover", "cwd": ".", "framework": "unittest",
                        "evidence": [ev(None, None, "unittest-TestCase-found", MEDIUM, INFERRED)],
                        "confidence": MEDIUM, "basis": INFERRED})
        for t in ("tox", "nox"):
            for p in self.all_paths:
                if PurePosixPath(p).name in (f"{t}.ini", f"{t}file.py"):
                    out.append({"command": t, "cwd": _dir(p), "framework": t,
                                "evidence": [ev(p, None, "config-file-present")], "confidence": MEDIUM, "basis": INFERRED})
        pm = "pnpm" if "pnpm" in lock_tools else ("yarn" if "Yarn" in lock_tools else ("bun" if "Bun" in lock_tools else "npm"))
        for s in tech.get("scripts", []):
            if re.search(r"(^|:)(test|tests|e2e|spec|coverage|cypress|playwright)(:|$)", s["name"]) or \
                    re.search(r"\b(jest|vitest|mocha|playwright test|cypress run|ava|karma)\b", s["command"]):
                d = str(PurePosixPath(s["manifest"]).parent)
                out.append({"command": f"{pm} run {s['name']}", "cwd": "." if d == "." else d, "framework": "npm-script",
                            "script": s["command"], "evidence": [s["evidence"]], "confidence": HIGH, "basis": INFERRED})
        for m in tech.get("manifests", []):
            n = PurePosixPath(m["path"]).name
            d = str(PurePosixPath(m["path"]).parent)
            d = "." if d == "." else d
            if n == "pom.xml":
                wrapper = any(p == (f"{d}/mvnw" if d != "." else "mvnw") for p in self.all_paths)
                out.append({"command": ("./mvnw" if wrapper else "mvn") + " test", "cwd": d, "framework": "maven-surefire",
                            "evidence": [ev(m["path"], None, "manifest-present")], "confidence": MEDIUM, "basis": INFERRED})
            elif n in ("build.gradle", "build.gradle.kts"):
                wrapper = any(p == (f"{d}/gradlew" if d != "." else "gradlew") for p in self.all_paths)
                out.append({"command": ("./gradlew" if wrapper else "gradle") + " test", "cwd": d, "framework": "gradle",
                            "evidence": [ev(m["path"], None, "manifest-present")], "confidence": MEDIUM, "basis": INFERRED})
        for p in self.all_paths:
            if PurePosixPath(p).name == "Makefile":
                try:
                    txt = (self.ix.root / p).read_text("utf-8", "replace")
                except OSError:
                    continue
                for i, ln in enumerate(txt.splitlines(), 1):
                    m = re.match(r"^(test[\w-]*)\s*:", ln)
                    if m:
                        out.append({"command": f"make {m.group(1)}", "cwd": _dir(p),
                                    "framework": "make", "evidence": [ev(p, (i, i), "makefile-target")],
                                    "confidence": MEDIUM, "basis": INFERRED})
            elif re.search(r"(^|/)scripts?/[^/]*test[^/]*\.(sh|ps1|bat)$", p):
                out.append({"command": p, "cwd": ".", "framework": "script", "evidence": [ev(p, None, "file-name")],
                            "confidence": LOW, "basis": INFERRED})
        uniq = {}
        for c in out:
            uniq.setdefault((c["command"], c["cwd"]), c)
        return [uniq[k] for k in sorted(uniq)]

    def _coverage(self):
        data = [{"path": p, "evidence": ev(p, None, "file-present")} for p in self.all_paths if COVERAGE_DATA.search(p)]
        config = []
        tech = self.ix.tech
        for t in tech.get("test_frameworks", []):
            if t["name"] in ("coverage.py", "pytest-cov", "nyc", "c8", "JaCoCo"):
                config.append({"tool": t["name"], "evidence": t["evidence"]})
        for b in tech.get("build_tools", []):
            if "jacoco" in b["name"].lower():
                config.append({"tool": "JaCoCo", "evidence": b["evidence"]})
        for c in tech.get("config_files", []):
            if re.search(r"codecov|\.nycrc|\.coveragerc", c["path"]):
                config.append({"tool": PurePosixPath(c["path"]).name, "evidence": [ev(c["path"], None, "config-file-present")]})
        for s in tech.get("scripts", []):
            if "coverage" in s["command"] or "--cov" in s["command"]:
                config.append({"tool": f"npm script {s['name']}", "evidence": [s["evidence"]]})
        return {"data_files": sorted(data, key=lambda d: d["path"]),
                "configured": sorted(config, key=lambda c: c["tool"]),
                "note": "data files are listed only; coverage is not executed during discovery"}


def discover_tests(ix: RepoIndex, callgraph: dict, all_paths: list[str]) -> dict:
    out = TestDiscovery(ix, callgraph, all_paths).run()
    for tf in out["test_files"]:
        tf["frameworks"] = sorted(tf["frameworks"])
    return out

"""Unit tests for graph utilities, test-file classification, package mapping and ingestion helpers."""

from __future__ import annotations

from forgebench.intel.index import _is_testish, _strip_jsonc, external_package
from forgebench.intel.ingest import _redact
from forgebench.intel.util import dumps, find_cycle_path, tarjan_scc


def test_tarjan_and_cycle_path():
    edges = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"a"}, "e": {"e"}}
    comps = [sorted(c) for c in tarjan_scc(["a", "b", "c", "d", "e"], edges)]
    assert sorted(comps) == [["a", "b", "c"], ["e"]]  # only cyclic components (incl. self-loops)
    path = find_cycle_path(["a", "b", "c"], edges)
    assert path[0] == path[-1] and set(path) == {"a", "b", "c"}


def test_dumps_is_stable():
    assert dumps({"b": 1, "a": [2, {"d": 1, "c": 0}]}) == dumps({"a": [2, {"c": 0, "d": 1}], "b": 1})


def test_is_testish():
    yes = ["tests/x.py", "pkg/test_x.py", "pkg/x_test.py", "conftest.py", "src/a.spec.ts", "src/a.test.jsx",
           "src/test/java/a/FooTest.java", "a/FooIT.java", "__tests__/a.js", "e2e/login.ts"]
    no = ["app/visit.py", "src/main/java/a/Visit.java", "src/attestation.py", "src/latest.ts", "contest.py"]
    assert [p for p in yes if not _is_testish(p)] == []
    assert [p for p in no if _is_testish(p)] == []


def test_external_package_mapping():
    assert external_package("os.path", "python") == ("os", True)
    assert external_package("requests.adapters", "python") == ("requests", False)
    assert external_package("@nestjs/common/x", "typescript") == ("@nestjs/common", False)
    assert external_package("node:fs", "javascript")[1] is True
    assert external_package("java.util.List", "java")[1] is True


def test_strip_jsonc():
    import json
    assert json.loads(_strip_jsonc('{ // c\n "a": "http://x", /* b */ "b": [1,],}')) == {"a": "http://x", "b": [1]}


def test_redact_credentials():
    assert _redact("https://user:tok@github.com/o/r.git") == "https://github.com/o/r.git"
    assert _redact("https://github.com/o/r") == "https://github.com/o/r"

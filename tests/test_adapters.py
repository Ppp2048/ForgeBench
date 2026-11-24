"""Per-file adapter tests: symbols, line ranges, imports, calls, malformed input."""

from __future__ import annotations

from forgebench.intel.adapters import adapter_for
from forgebench.intel.index import build_context


def extract(path: str, src: str, paths: list[str] | None = None) -> dict:
    ctx = build_context(paths or [path])
    a = adapter_for(path)
    assert a is not None, path
    return a.extract(path, src.encode(), ctx)


def by_id(facts: dict) -> dict:
    return {s["id"]: s for s in facts["symbols"]}


# ------------------------------------------------------------------ Python

PY = '''import os
from .sibling import helper as h
from typing import Protocol

__all__ = ["Service"]


class Port(Protocol):
    def send(self, x: int) -> None: ...


class Service(Base, metaclass=Meta):
    """Docs."""
    retries: int = 3

    @property
    def name(self) -> str:
        return h(os.sep)

    def _private(self):
        self.name


@app.get("/x", status_code=201)
async def handler(q: str = "a", *args, **kw):
    return Service()


if __name__ == "__main__":
    handler()
'''


def test_python_symbols_and_lines():
    f = extract("pkg/mod.py", PY, ["pkg/__init__.py", "pkg/mod.py", "pkg/sibling.py"])
    assert f["language"] == "python"
    assert f["module"] == "pkg.mod"
    s = by_id(f)
    assert s["pkg/mod.py#Port"]["kind"] == "interface"          # Protocol base
    svc = s["pkg/mod.py#Service"]
    assert svc["kind"] == "class" and svc["lines"] == [12, 21] and svc["bases"] == ["Base"]
    assert s["pkg/mod.py#Service.name"]["kind"] == "method"
    assert s["pkg/mod.py#Service.name"]["parent"] == "pkg/mod.py#Service"
    assert s["pkg/mod.py#Service._private"]["visibility"] == "private"
    h = s["pkg/mod.py#handler"]
    assert h["lines"] == [24, 26]                               # decorator line included
    assert h["decorators"][0]["name"] == "app.get"
    # each class body is visited exactly once (regression: `c is body` never matched)
    assert len([x for x in f["symbols"] if x["qualname"] == "Service.name"]) == 1


def test_python_imports_exports_calls():
    f = extract("pkg/mod.py", PY, ["pkg/__init__.py", "pkg/mod.py", "pkg/sibling.py"])
    mods = {i["module"] for i in f["imports"]}
    assert {"os", "typing"} <= mods
    assert any(i["module"].endswith("sibling") or i.get("level") == 1 for i in f["imports"])
    assert [e["name"] for e in f["exports"]] == ["Service"]      # __all__ wins over public names
    callees = {(c["caller"], c["callee"]) for c in f["calls"]}
    assert ("pkg/mod.py#Service.name", "h") in callees
    assert ("pkg/mod.py#handler", "Service") in callees
    assert f["extras"]["main_guard_line"] == 29


def test_python_malformed_file_is_reported_not_fatal():
    f = extract("bad.py", "def ok():\n    return 1\n\ndef broken(:\n    pass\n")
    assert f["parse_errors"], "syntax error must be recorded"
    assert "bad.py#ok" in by_id(f)                               # good code still extracted


# ------------------------------------------------------------------ TypeScript / JavaScript

TS = '''import { Injectable } from "@nestjs/common";
import * as path from "path";
import type { Repo } from "./repo";

export interface Shape { area(): number }
export type Id = string | number;
export enum Color { Red, Green }

@Injectable()
export class Svc extends BaseSvc implements Shape {
  constructor(private readonly repo: Repo) { super(); }
  area(): number { return this.repo.find(path.sep).length; }
  #hidden() {}
}

export const arrow = (x: number) => x * 2;
export default function main() { return new Svc(null as any); }
'''


def test_typescript_symbols_and_heritage():
    f = extract("src/svc.ts", TS)
    assert f["language"] == "typescript"
    s = by_id(f)
    assert s["src/svc.ts#Shape"]["kind"] == "interface"
    assert s["src/svc.ts#Id"]["kind"] in ("type", "type_alias")
    assert s["src/svc.ts#Color"]["kind"] == "enum"
    svc = s["src/svc.ts#Svc"]
    assert svc["bases"] == ["BaseSvc"]
    assert "Shape" in (svc.get("implements") or [])
    assert svc["decorators"][0]["name"] == "Injectable"
    # constructor parameter property becomes a field with a declared type
    assert s["src/svc.ts#Svc.repo"]["kind"] == "field"
    assert s["src/svc.ts#arrow"]["kind"] == "function"
    exported = {e["name"] for e in f["exports"]}
    assert {"Shape", "Id", "Color", "Svc", "arrow", "main"} <= exported
    assert next(e for e in f["exports"] if e["name"] == "main")["kind"] == "default"


def test_typescript_imports_and_calls():
    f = extract("src/svc.ts", TS)
    imp = {i["module"]: i for i in f["imports"]}
    assert set(imp) == {"@nestjs/common", "path", "./repo"}
    calls = {(c["caller"], c["callee"]) for c in f["calls"]}
    assert ("src/svc.ts#Svc.area", "this.repo.find") in calls
    assert any(c["callee"] == "Svc" and c["kind"] == "new" for c in f["calls"])


def test_javascript_commonjs():
    f = extract("lib/a.js", "const fs = require('fs');\nfunction go() { return fs.readFileSync('x'); }\nmodule.exports = { go };\n")
    assert f["language"] == "javascript"
    assert any(i["module"] == "fs" for i in f["imports"])
    assert "lib/a.js#go" in by_id(f)
    assert "go" in {e["name"] for e in f["exports"]}


def test_tsx_parses():
    f = extract("ui/App.tsx", "export function App() { return <div onClick={() => go()}>hi</div>; }\n")
    assert not f["parse_errors"]
    assert "ui/App.tsx#App" in by_id(f)


# ------------------------------------------------------------------ Java

JAVA = '''package com.ex.web;

import java.util.List;
import static java.util.Objects.requireNonNull;
import com.ex.svc.*;

@RestController
public class Ctl extends Base implements Api {
  private final Svc svc;
  Ctl(Svc svc) { this.svc = requireNonNull(svc); }

  @GetMapping("/a")
  public List<String> list(int n) { Helper h = new Helper(); return svc.all(h.limit(n)); }

  public record Pair(int a, int b) {}
  enum Mode { A, B }
  interface Inner { void x(); }
}
'''


def test_java_symbols_package_and_visibility():
    p = "src/main/java/com/ex/web/Ctl.java"
    f = extract(p, JAVA)
    assert f["language"] == "java"
    assert f["package"] == "com.ex.web"
    assert f["module"] == "com.ex.web.Ctl"
    s = by_id(f)
    ctl = s[f"{p}#Ctl"]
    assert ctl["bases"] == ["Base"] and "Api" in ctl.get("implements", [])
    assert ctl["visibility"] == "public"
    assert s[f"{p}#Ctl.svc"]["visibility"] == "private"
    assert s[f"{p}#Ctl.Ctl"]["kind"] == "constructor"
    assert s[f"{p}#Ctl.Ctl"]["visibility"] == "package"
    lst = s[f"{p}#Ctl.list"]
    assert lst["lines"] == [12, 13] and lst["return_type"] == "List<String>"
    assert lst["decorators"][0]["name"] == "GetMapping"
    assert s[f"{p}#Ctl.Pair"]["kind"] == "record"
    assert s[f"{p}#Ctl.Mode"]["kind"] == "enum"
    assert s[f"{p}#Ctl.Inner"]["kind"] == "interface"


def test_java_imports_and_calls():
    p = "src/main/java/com/ex/web/Ctl.java"
    f = extract(p, JAVA)
    kinds = {(i["module"], i["kind"]) for i in f["imports"]}
    assert kinds == {("java.util.List", "import"), ("java.util.Objects.requireNonNull", "static-import"),
                     ("com.ex.svc", "wildcard")}
    calls = [c for c in f["calls"] if c["caller"] == f"{p}#Ctl.list"]
    assert {c["callee"] for c in calls} >= {"svc.all", "h.limit", "Helper"}
    lt = next(s for s in f["symbols"] if s["id"] == f"{p}#Ctl.list").get("local_types", {})
    assert lt.get("h") == "Helper" and lt.get("n") == "int"


def test_java_malformed():
    f = extract("X.java", "class X { void a( { }\n")
    assert f["parse_errors"]


def test_unsupported_extension_has_no_adapter():
    assert adapter_for("main.go") is None
    assert adapter_for("lib.rs") is None

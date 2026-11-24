"""Load and index a Phase 2 output directory."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath

from ..intel.util import sha256_file
from ..intel.validate import validate_dir

CONF_RANK = {"high": 3, "medium": 2, "low": 1}
RANK_CONF = {3: "high", 2: "medium", 1: "low"}


def min_conf(*cs: str | None) -> str:
    vals = [CONF_RANK[c] for c in cs if c in CONF_RANK]
    return RANK_CONF[min(vals)] if vals else "low"


def lower_conf(c: str) -> str:
    return RANK_CONF[max(1, CONF_RANK.get(c, 1) - 1)]


class IntelError(RuntimeError):
    pass


class Intel:
    """Read-only, indexed view over one Phase 2 output directory."""

    def __init__(self, out_dir: Path, validate: bool = True):
        self.out = Path(out_dir)
        if validate:
            errs = validate_dir(self.out)
            if errs:
                raise IntelError("Phase 2 output does not validate: " + "; ".join(errs[:5]))
        self.manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.manifest_sha256 = sha256_file(self.out / "manifest.json")
        self.a: dict[str, dict] = {}
        for art in self.manifest["artifacts"]:
            self.a[art["name"]] = json.loads((self.out / art["path"]).read_text(encoding="utf-8"))["data"]
        repo = self.manifest["repository"]
        self.commit: str | None = repo.get("commit")
        self.snapshot_id: str = repo["snapshot_id"]
        self._index()

    # ------------------------------------------------------------------ indexes
    def _index(self) -> None:
        a = self.a
        self.files = {f["path"]: f for f in a["files"]["files"]}
        self.symbols = {s["id"]: s for s in a["symbols"]["symbols"]}
        self.children = defaultdict(list)
        for s in self.symbols.values():
            if s.get("parent"):
                self.children[s["parent"]].append(s["id"])
        fl = a["architecture"]["file_layers"]
        rows = fl.values() if isinstance(fl, dict) else fl
        self.layer = {r["file"]: r["layer"] for r in rows}
        self.roles = {c["symbol"]: c for c in a["architecture"]["component_roles"] if c.get("symbol")}

        cg = a["callgraph"]
        self.callees = defaultdict(list)
        self.callers = defaultdict(list)
        for e in cg["edges"]:
            self.callees[e["caller"]].append(e)
            self.callers[e["callee"]].append(e)
        self.external_calls = defaultdict(list)
        for x in cg["external"]:
            self.external_calls[x["caller"]].append(x)
        self.inheritance = cg["inheritance"]
        self.subclasses = defaultdict(list)
        for i in self.inheritance:
            if i.get("target"):
                self.subclasses[i["target"]].append(i)

        refs = a["references"]["references"]
        self.referenced_by = defaultdict(list)
        for r in refs:
            if r.get("target"):
                self.referenced_by[r["target"]].append(r)
        fg = a["dependencies"]["file_graph"]
        edges = fg["edges"] if isinstance(fg, dict) else fg
        self.importers = defaultdict(list)
        for e in edges:
            self.importers[e["to"]].append(e)

        self.endpoints = a["api"]["endpoints"]
        self.ep_by_handler = defaultdict(list)
        for ep in self.endpoints:
            if ep.get("handler"):
                self.ep_by_handler[ep["handler"]].append(ep)

        db = a["database"]
        self.models = db["models"]
        self.model_by_id = {m["id"]: m for m in self.models}
        self.relationships = db["relationships"]

        t = a["tests"]
        self.test_cases = t["test_cases"]
        self.test_files = {f["path"] for f in t["test_files"]}
        self.tested_by = defaultdict(list)  # non-test symbol -> [(test id, confidence, resolution)]
        for row in t["static_test_reach"]["by_test"]:
            for tg in row["targets"]:
                self.tested_by[tg["symbol"]].append((row["test"], tg["confidence"], tg["resolution"]))
        self.fixtures = t["fixtures"]
        self.test_frameworks = sorted({c["framework"] for c in self.test_cases} |
                                      {f["name"] for f in a["tech"]["test_frameworks"]})

        self.integrations = a["architecture"]["external_integrations"]
        self.http_client_calls = a["api"]["http_client_calls"]
        self.ext_by_file = defaultdict(dict)  # file -> {external package: first import line}
        for imp in a["references"]["imports"]:
            if imp.get("external") and not imp.get("stdlib"):
                self.ext_by_file[imp["file"]].setdefault(imp["external"], imp.get("line"))

    # ------------------------------------------------------------------ helpers
    def file_of(self, sid: str) -> str:
        return sid.split("#", 1)[0]

    def is_test(self, path_or_sid: str) -> bool:
        f = self.file_of(path_or_sid)
        return f in self.test_files or self.layer.get(f) == "test"

    def language_of(self, path: str) -> str | None:
        return (self.files.get(path) or {}).get("language")

    def class_of(self, sid: str) -> str | None:
        s = self.symbols.get(sid)
        while s and s.get("parent"):
            p = self.symbols.get(s["parent"])
            if p and p["kind"] in ("class", "interface", "record", "enum"):
                return p["id"]
            s = p
        return None

    def members(self, cls_sid: str) -> list[dict]:
        return [self.symbols[c] for c in self.children.get(cls_sid, [])]

    def find_symbols(self, name: str, kinds: tuple[str, ...] | None = None, include_tests=False) -> list[dict]:
        out = [s for s in self.symbols.values() if s["name"] == name and (kinds is None or s["kind"] in kinds)
               and (include_tests or not self.is_test(s["id"]))]
        return sorted(out, key=lambda s: s["id"])

    def callee_closure(self, sid: str, depth: int = 3, include_tests=False) -> list[tuple[str, int, dict]]:
        """(symbol, depth, edge) reachable from sid via call edges, breadth-first, deterministic."""
        seen = {sid}
        out = []
        frontier = [sid]
        for d in range(1, depth + 1):
            nxt = []
            for s in frontier:
                for e in sorted(self.callees.get(s, []), key=lambda e: e["callee"]):
                    c = e["callee"]
                    if c in seen or (not include_tests and self.is_test(c)):
                        continue
                    seen.add(c)
                    out.append((c, d, e))
                    nxt.append(c)
            frontier = nxt
        return out

    def caller_closure(self, sid: str, depth: int = 2) -> list[tuple[str, int, dict]]:
        seen = {sid}
        out = []
        frontier = [sid]
        for d in range(1, depth + 1):
            nxt = []
            for s in frontier:
                for e in sorted(self.callers.get(s, []), key=lambda e: e["caller"]):
                    c = e["caller"]
                    if c in seen:
                        continue
                    seen.add(c)
                    out.append((c, d, e))
                    nxt.append(c)
            frontier = nxt
        return out

    def symbol_ev(self, sid: str, method: str, confidence="high", basis="observed", note=None) -> dict:
        s = self.symbols.get(sid)
        e = {"file": self.file_of(sid), "lines": s["lines"] if s else None, "method": method,
             "confidence": confidence, "basis": basis}
        if note:
            e["note"] = note
        return e

    def module_dir(self, path: str) -> str:
        return str(PurePosixPath(path).parent)


def camel_tokens(name: str) -> list[str]:
    name = re.sub(r"[^A-Za-z0-9]+", " ", name)
    toks = re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|\b)|[A-Z]?[a-z]+|[A-Z]+|\d+", name)
    return [t.lower() for t in toks]


def singular(word: str) -> str:
    w = word.lower()
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("sses", "shes", "ches", "xes")):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def plural(word: str) -> str:
    w = word
    if w.endswith("y") and len(w) > 2 and w[-2] not in "aeiou":
        return w[:-1] + "ies"
    if w.endswith(("s", "sh", "ch", "x")):
        return w + "es"
    return w + "s"

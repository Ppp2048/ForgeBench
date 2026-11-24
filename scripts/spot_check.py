"""Independent spot-check of a ForgeBench manifest against the raw source at the pinned commit.

Re-reads source files directly (not through the engine) and checks a deterministic sample of facts:
  * symbols       - the symbol's name appears on a line inside its recorded line range
  * call edges    - a recorded call line lies inside the caller's range and mentions the callee's name
  * endpoints     - the evidence range contains a route marker (decorator/annotation/call) and the handler
  * test cases    - each recorded test's name appears inside its recorded range
  * ORM models    - the evidence range contains the class and the ORM marker
  * evidence      - every evidence record's file exists and its range is within the file

Usage: python scripts/spot_check.py <out_dir> <checkout_dir> [--sample N] [--json report.json]
Executes no repository code. Exit 1 when any sampled check fails.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path


def load(out: Path, name: str):
    return json.loads((out / "artifacts" / f"{name}.json").read_text(encoding="utf-8"))["data"]


class Src:
    def __init__(self, root: Path):
        self.root, self.cache = root, {}

    def lines(self, f: str) -> list[str]:
        if f not in self.cache:
            p = self.root / f
            self.cache[f] = p.read_text(encoding="utf-8", errors="replace").splitlines() if p.is_file() else None
        return self.cache[f]

    def seg(self, f: str, a: int, b: int) -> str:
        ls = self.lines(f) or []
        return "\n".join(ls[a - 1:b])


def sample(xs, n, rng):
    xs = list(xs)
    return xs if len(xs) <= n else rng.sample(xs, n)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("checkout", type=Path)
    ap.add_argument("--sample", type=int, default=40)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    rng = random.Random(1234)
    src = Src(a.checkout)
    m = json.loads((a.out / "manifest.json").read_text(encoding="utf-8"))
    res: dict[str, dict] = {}

    def record(kind, ok, item):
        r = res.setdefault(kind, {"checked": 0, "passed": 0, "failures": []})
        r["checked"] += 1
        if ok:
            r["passed"] += 1
        elif len(r["failures"]) < 15:
            r["failures"].append(item)

    syms = load(a.out, "symbols")["symbols"]
    by_id = {s["id"]: s for s in syms}
    named = [s for s in syms if s.get("lines") and s["kind"] not in ("module",)]
    for s in sample(sorted(named, key=lambda s: s["id"]), a.sample, rng):
        seg = src.seg(s["file"], *s["lines"])
        name = s["name"].split("~")[0]
        ok = re.search(r"(?<![\w$])" + re.escape(name) + r"(?![\w$])", seg) is not None or \
            (s["kind"] == "constructor" and "constructor" in seg)
        record("symbols", ok, {"id": s["id"], "lines": s["lines"]})

    cg = load(a.out, "callgraph")
    for e in sample(sorted(cg["edges"], key=lambda e: (e["caller"], e["callee"])), a.sample, rng):
        callee = by_id.get(e["callee"])
        caller = by_id.get(e["caller"])
        f = e["caller"].split("#")[0]
        cname = (callee or {}).get("name", e["callee"].rsplit(".", 1)[-1].split("#")[-1]).split("~")[0]
        if (callee or {}).get("kind") == "constructor" or cname in ("__init__", "constructor"):
            cname = callee["qualname"].split(".")[-2] if "." in callee["qualname"] else cname
        ok_lines = []
        for ln in e["lines"]:
            in_range = caller is None or caller["lines"][0] <= ln <= caller["lines"][1] or e["caller"].endswith("#<module>")
            text = src.seg(f, ln, ln)
            ok_lines.append(in_range and (cname in text or "super" in text or "this(" in text))
        record("call_edges", all(ok_lines), {"caller": e["caller"], "callee": e["callee"], "lines": e["lines"],
                                             "resolution": e["resolution"]})

    api = load(a.out, "api")
    for ep in api["endpoints"]:
        ev = ep["evidence"]
        seg = src.seg(ev["file"], *ev["lines"])
        marker = re.search(r"@\w*(Mapping|Get|Post|Put|Patch|Delete|route|Path)\b|\.(get|post|put|patch|delete|api_route|route|all|use)\(|\b(path|re_path|url)\(|route\.|export\s+(async\s+)?function\s+(GET|POST|PUT|PATCH|DELETE)",
                           seg)
        h = by_id.get(ep.get("handler") or "")
        ok = marker is not None and (h is None or h["name"].split("~")[0] in seg)
        record("endpoints", ok, {"id": ep["id"], "path": ep["path"], "evidence": ev})

    t = load(a.out, "tests")
    for c in sample(sorted(t["test_cases"], key=lambda c: (c["file"], c["lines"])), a.sample, rng):
        loc = c["evidence"] if c.get("inherited_from") else c   # inherited: verify at the definition
        seg = src.seg(loc["file"], *loc["lines"])
        nm = c.get("name") or ""
        ok = (nm in seg) if nm and not nm.startswith("<") else bool(seg.strip())
        record("test_cases", ok, {"file": c["file"], "name": nm, "lines": c["lines"]})

    db = load(a.out, "database")
    for mdl in db["models"]:
        ev = mdl["evidence"]
        seg = src.seg(ev["file"], *ev["lines"])
        marker = {"SQLModel": "table=True", "SQLAlchemy": "", "JPA": "@", "TypeORM": "@Entity",
                  "Django": "models.", "Mongoose": "Schema", "Prisma": "model"}.get(mdl["orm"], "")
        # class-level decorators/annotations may sit above the recorded class range
        head = src.seg(ev["file"], max(1, ev["lines"][0] - 6), ev["lines"][1])
        ok = mdl["name"] in seg and marker in head
        record("orm_models", ok, {"id": mdl["id"], "orm": mdl["orm"]})

    # every evidence record anywhere: file exists, range within file
    def walk(o):
        if isinstance(o, dict):
            if {"file", "lines", "method", "confidence", "basis"} <= set(o) and o.get("file"):
                yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)

    for art in m["artifacts"]:
        data = json.loads((a.out / art["path"]).read_text(encoding="utf-8"))["data"]
        for ev in walk(data):
            ls = src.lines(ev["file"])
            ok = ls is not None and (not ev["lines"] or 1 <= ev["lines"][0] <= ev["lines"][-1] <= max(len(ls), 1))
            record("evidence_ranges", ok, {"artifact": art["name"], **ev})

    report = {"commit": m["repository"]["commit"], "checks": res,
              "all_passed": all(r["checked"] == r["passed"] for r in res.values())}
    if a.json:
        a.json.write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")
    for k, r in res.items():
        print(f"{k:16} {r['passed']:5}/{r['checked']:<5}" + ("" if r["passed"] == r["checked"] else "  FAIL"))
        for f in r["failures"][:5]:
            print("    ", json.dumps(f)[:220])
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

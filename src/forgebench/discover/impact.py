"""Change Impact Graph for one feature candidate.

Nodes are existing repository elements (symbols, files, endpoints, entities, external packages, tests) or
planned new ones. Every edge carries the evidence it was derived from and a confidence:

* direct edges (feature -> component) inherit the component's evidence confidence;
* call edges take the Phase 2 call-edge confidence, lowered one level per hop beyond the first;
* test reach takes the Phase 2 static-test-reach confidence, lowered one level for indirectly affected symbols;
* name/path-derived links (related test file, request path in a test) are at most medium.
"""

from __future__ import annotations

from collections import Counter

from .intel import lower_conf, min_conf

MAX_CALLERS = 40
MAX_REFS = 25


class Graph:
    def __init__(self):
        self.nodes: dict[str, dict] = {}
        self.edges: dict[tuple, dict] = {}

    def node(self, nid: str, type_: str, role: str, **kw) -> str:
        rank = {"direct": 0, "reused": 1, "indirect": 2, "context": 3}
        n = self.nodes.get(nid)
        if n is None:
            self.nodes[nid] = {"id": nid, "type": type_, "role": role, **kw}
        elif rank[role] < rank[n["role"]]:
            n["role"] = role
        return nid

    def edge(self, src: str, dst: str, relation: str, confidence: str, evidence: list[dict], depth: int = 1,
             basis: str = "inferred"):
        k = (src, dst, relation)
        old = self.edges.get(k)
        if old and min_conf(old["confidence"], confidence) == confidence:
            return  # keep the stronger edge
        self.edges[k] = {"source": src, "target": dst, "relation": relation, "confidence": confidence,
                         "basis": basis, "depth": depth, "evidence": [e for e in evidence if e][:3]}


def _enclosing_test(cx, file: str, line: int) -> str | None:
    """Innermost test function/method in `file` whose line range contains `line`."""
    idx = cx.__dict__.setdefault("_test_syms", {})
    if file not in idx:
        idx[file] = sorted((s for s in cx.ix.symbols.values() if cx.ix.file_of(s["id"]) == file and s["kind"] in ("function", "method")
                            and s.get("lines")), key=lambda s: s["lines"][1] - s["lines"][0])
    for s in idx[file]:
        if s["lines"][0] <= line <= s["lines"][1]:
            return s["id"]
    return None


def _sym_type(ix, sid: str) -> str:
    return "test" if ix.is_test(sid) else "symbol"


def build_impact(cx, c: dict) -> dict:
    ix, d = cx.ix, cx.d
    g = Graph()
    root = g.node(f"feature:{c['id']}", "feature", "direct", label=c["name"])

    direct_syms: list[str] = []
    modified_files: set[str] = set()
    for comp in c["components"]:
        kind, tgt = comp["kind"], comp["target"]
        role = "reused" if comp["action"] == "reuse" else "direct"
        ntype = {"symbol": _sym_type(ix, tgt), "file": "test-file" if comp.get("layer") == "test" else "file",
                 "new-symbol": "new-symbol", "new-file": "new-file"}[kind]
        g.node(tgt, ntype, role, file=comp["file"], layer=comp.get("layer"))
        ev = comp.get("evidence")
        g.edge(root, tgt, {"modify": "modifies", "create": "creates", "reuse": "reuses"}[comp["action"]],
               (ev or {}).get("confidence", "medium"), [ev], basis=(ev or {}).get("basis", "inferred"))
        if comp["action"] != "reuse":
            modified_files.add(comp["file"])
            if kind == "symbol":
                direct_syms.append(tgt)
        if kind == "new-symbol" and comp.get("container") in ix.symbols:
            g.node(comp["container"], "symbol", "context")
            g.edge(tgt, comp["container"], "added-to", "high", [ix.symbol_ev(comp["container"], "container")], basis="observed")

    # planned endpoints
    iface = c["behavior"].get("interface") or {}
    eps_new = iface.get("endpoints") or ([f"{iface['method']} {iface['path']}"] if iface.get("method") and iface.get("path") else [])
    existing_paths = {(e["methods"][0] if e["methods"] else "GET", e["path"]): e for e in ix.endpoints}
    for spec in eps_new:
        m, p = spec.split(" ", 1)
        if (m, p) in existing_paths:  # behaviour change on an existing endpoint
            e = existing_paths[(m, p)]
            g.node(f"endpoint:{e['id']}", "endpoint", "direct", label=spec)
            g.edge(root, f"endpoint:{e['id']}", "changes-contract", "high", [e["evidence"]], basis="observed")
        else:
            g.node(f"new-endpoint:{spec}", "new-endpoint", "direct", label=spec)
            g.edge(root, f"new-endpoint:{spec}", "creates", "high", [], basis="inferred")

    # indirect: callers of modified symbols (call graph), references to modified classes/models
    sym_conf: dict[str, str] = {s: "high" for s in direct_syms}
    for s in direct_syms:
        kind = ix.symbols.get(s, {}).get("kind")
        if kind in ("class", "interface", "record", "type_alias"):
            refs = sorted({(r["from"], r["file"], r["line"]) for r in ix.referenced_by.get(s, [])
                           if r.get("from") and r["from"] != s and ix.class_of(r["from"]) != s})
            seen = set()
            for frm, f, ln in refs:
                if frm in seen or len(seen) >= MAX_REFS or frm.endswith("#<module>"):
                    continue
                seen.add(frm)
                g.node(frm, _sym_type(ix, frm), "indirect")
                g.edge(frm, s, "references", "medium", [{"file": f, "lines": [ln, ln], "method": "reference", "confidence": "medium",
                                                         "basis": "observed"}])
                sym_conf.setdefault(frm, "medium")
        n = 0
        for caller, depth, e in ix.caller_closure(s, depth=2):
            if ix.is_test(caller) or n >= MAX_CALLERS:
                continue
            n += 1
            conf = e["confidence"] if depth == 1 else lower_conf(e["confidence"])
            g.node(caller, "symbol", "indirect")
            g.edge(caller, e["callee"], "calls", conf, [{"file": e["file"], "lines": [e["lines"][0], e["lines"][-1]],
                                                          "method": f"callgraph:{e['resolution']}", "confidence": e["confidence"],
                                                          "basis": "inferred"}], depth=depth)
            sym_conf[caller] = max(sym_conf.get(caller, "low"), conf, key=lambda x: {"low": 1, "medium": 2, "high": 3}[x])

    # APIs exposed by affected handlers
    for s, conf in sorted(sym_conf.items()):
        for ep in ix.ep_by_handler.get(s, []):
            nid = f"endpoint:{ep['id']}"
            g.node(nid, "endpoint", "direct" if s in direct_syms else "indirect",
                   label=f"{ep['methods'][0] if ep['methods'] else 'GET'} {ep['path']}")
            g.edge(nid, s, "handled-by", conf, [ep["evidence"]], basis="observed")

    # DB entities
    ent = d.entities.get(c["entity"]) if c.get("entity") else None
    if ent:
        nid = f"entity:{ent['name']}"
        g.node(nid, "entity", "direct" if any(m in direct_syms for m in ent["models"]) or c["schema_change"] else "indirect",
               table=ent.get("table"))
        g.edge(root, nid, "persists" if c["schema_change"] else "reads-or-writes", "high" if c["schema_change"] else "medium",
               [ent["evidence"]], basis="observed")
        if c["schema_change"]:
            for rel in ent["parents"] + ent["children"]:
                rid = f"entity:{rel['entity']}"
                g.node(rid, "entity", "indirect", table=d.entities[rel["entity"]].get("table"))
                g.edge(nid, rid, "related-entity", "medium", [rel.get("evidence")], basis="observed")
    for s in direct_syms:
        e2 = d.model_to_entity.get(s)
        if e2 and (not ent or e2 != ent["name"]):
            g.node(f"entity:{e2}", "entity", "direct")
            g.edge(s, f"entity:{e2}", "maps-to", "high", [ix.symbol_ev(s, "orm-model")], basis="observed")

    # external services/packages
    integ_pkgs = {p for i in d.integrations for p in i["packages"]}
    for f in sorted(modified_files | {ix.file_of(s) for s in sym_conf}):
        for pkg, line in sorted(ix.ext_by_file.get(f, {}).items()):
            if pkg in integ_pkgs or pkg in c["dependencies"]["external_packages"]:
                g.node(f"external:{pkg}", "external", "indirect")
                g.edge(f, f"external:{pkg}", "uses-external", "high",
                       [{"file": f, "lines": [line, line] if line else None, "method": "import", "confidence": "high", "basis": "observed"}],
                       basis="observed")
                g.node(f, "file", "context")
    if c.get("external_service"):
        es = c["external_service"]
        g.node(f"external:{es['name']}", "external", "direct", accessible_in_tests=es["accessible_in_tests"])
        g.edge(root, f"external:{es['name']}", "uses-external", "medium" if es["evidence"] else "low", es["evidence"])

    # tests likely affected: static reach to affected symbols; tests issuing requests to affected endpoints
    tests = Counter()
    for s, conf in sorted(sym_conf.items()):
        for t, tconf, res in ix.tested_by.get(s, []):
            c2 = min_conf(tconf, conf) if s in direct_syms else lower_conf(min_conf(tconf, conf))
            g.node(t, "test", "indirect")
            g.edge(t, s, "reaches", c2, [ix.symbol_ev(t, f"static-test-reach:{res}", tconf, "inferred")])
            tests[t] += 1
    for n in list(g.nodes.values()):
        if n["type"] == "endpoint":
            eid = n["id"].split(":", 1)[1]
            for ev in cx.ep_tests.get(eid, [])[:12]:
                t = _enclosing_test(cx, ev["file"], ev["lines"][0]) or ev["file"]
                g.node(t, "test" if "#" in t else "test-file", "indirect")
                g.edge(t, n["id"], "requests", "medium", [ev], basis="observed")

    nodes = sorted(g.nodes.values(), key=lambda n: n["id"])
    edges = sorted(g.edges.values(), key=lambda e: (e["source"], e["target"], e["relation"]))
    by = lambda pred: sorted(n["id"] for n in nodes if pred(n))
    conf_of = {}
    for e in edges:
        for side in (e["source"], e["target"]):
            conf_of[side] = max(conf_of.get(side, "low"), e["confidence"], key=lambda x: {"low": 1, "medium": 2, "high": 3}[x])
    summary = {
        "directly_modified": by(lambda n: n["role"] == "direct" and n["type"] in ("symbol", "file", "test-file")),
        "new_elements": by(lambda n: n["type"] in ("new-symbol", "new-file", "new-endpoint")),
        "reused": by(lambda n: n["role"] == "reused"),
        "indirectly_affected": by(lambda n: n["role"] == "indirect" and n["type"] == "symbol"),
        "apis": by(lambda n: n["type"] in ("endpoint", "new-endpoint")),
        "db_entities": by(lambda n: n["type"] == "entity"),
        "external_services": by(lambda n: n["type"] == "external"),
        "tests_likely_affected": sorted([{"id": n["id"], "confidence": conf_of.get(n["id"], "low")}
                                         for n in nodes if (n["type"] == "test" or n["type"] == "test-file" and n["role"] != "direct")
                                         and n["id"] in conf_of and any(e["source"] == n["id"] for e in edges)],
                                        key=lambda t: ({"high": 0, "medium": 1, "low": 2}[t["confidence"]], t["id"])),
    }
    summary["counts"] = {k: len(v) for k, v in summary.items()}
    return {"nodes": nodes, "edges": edges, "summary": summary}

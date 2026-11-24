"""Extension points: places where new functionality can be introduced, with evidence of existing use."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import PurePosixPath

from .domain import Domain

SPRING_DATA = re.compile(r"^(Jpa|Crud|PagingAndSorting|ListCrud|ListPagingAndSorting|Reactive\w*|Mongo|Elasticsearch)?Repository(<.*>)?$")
SYNC_RX = re.compile(r"""["']?synchronize["']?\s*:\s*true""")


def schema_mechanism(d: Domain) -> dict:
    """How schema changes are made in this repository (needed by data-model features)."""
    ix, src = d.ix, d.src
    db = ix.a["database"]
    mig = db["migrations"]
    if mig:
        m = mig[0]
        last = m["items"][-1] if m["items"] else None
        return {"mechanism": m["tool"], "location": m["directory"], "files": [i["file"] for i in m["items"]],
                "latest": last.get("revision") if last else None,
                "evidence": [{"file": i["file"], "lines": None, "method": f"migration:{m['tool']}", "confidence": "high",
                              "basis": "observed"} for i in m["items"][-2:]]}
    if db["ddl_tables"]:
        files = sorted({t["file"] for t in db["ddl_tables"]})
        evs = []
        for f in files:
            for ln, text in src.grep(f, re.compile(r"CREATE\s+TABLE", re.I))[:1]:
                evs.append({"file": f, "lines": [ln, ln], "method": "ddl-script", "confidence": "high", "basis": "observed"})
        return {"mechanism": "ddl-scripts", "location": sorted({str(PurePosixPath(f).parent) for f in files}),
                "files": files, "evidence": evs,
                "note": f"schema is defined in {len(files)} SQL script(s); a column change must be applied to each"}
    for f in sorted(ix.files):
        if re.search(r"(ormconfig|data-source|database|app\.module|typeorm)", f, re.I):
            for ln, text in src.grep(f, SYNC_RX)[:1]:
                return {"mechanism": "orm-synchronize", "location": f, "files": [f],
                        "evidence": [{"file": f, "lines": [ln, ln], "method": "config:synchronize", "confidence": "high",
                                      "basis": "observed"}],
                        "note": "schema is synchronised from entity classes at start-up; no migration files"}
    return {"mechanism": None, "location": None, "files": [], "evidence": [],
            "note": "no migration tool, DDL script or ORM schema synchronisation found"}


def find_extension_points(d: Domain) -> dict:
    ix = d.ix
    pts = []

    # API routers / controllers, grouped by handler container
    groups = defaultdict(list)
    for o in d.operations:
        if o["handler"]:
            cont = ix.class_of(o["handler"]) or ix.file_of(o["handler"])
            groups[cont].append(o)
    for cont, ops in sorted(groups.items()):
        file = ix.file_of(cont)
        ents = sorted({o["entity"] for o in ops if o["entity"]})
        router_sym = None
        if "#" not in cont:  # module-level router (FastAPI/Flask/Express)
            for s in sorted(ix.symbols.values(), key=lambda s: s["id"]):
                if ix.file_of(s["id"]) == file and s["kind"] == "variable" and re.search(r"router|blueprint|app|bp", s["name"], re.I):
                    router_sym = s["id"]
                    break
        anchor = router_sym or cont
        pts.append({"id": f"xp:api:{anchor}", "kind": "api-router", "target": anchor, "file": file,
                    "entities": ents, "endpoints": sorted(o["endpoint"] for o in ops),
                    "styles": sorted({o["style"] for o in ops}),
                    "adds": "new endpoint (handler) registered on this router/controller",
                    "evidence": [ix.symbol_ev(anchor, "router-or-controller")] if anchor in ix.symbols else
                    [{"file": file, "lines": None, "method": "handler-file", "confidence": "high", "basis": "observed"}]})

    # services and data access
    for s in d.services:
        pts.append({"id": f"xp:service:{s['symbol']}", "kind": "service" if s["role"] != "repository" else "repository",
                    "target": s["symbol"], "file": ix.file_of(s["symbol"]), "entities": [s["entity"]] if s["entity"] else [],
                    "methods": s["methods"], "non_test_callers": s["non_test_callers"],
                    "spring_data": any(SPRING_DATA.match(b or "") for b in s.get("bases", [])),
                    "adds": "new method (query or operation) next to existing ones",
                    "evidence": [s["evidence"]] if s.get("evidence") else []})

    # entity models and representations
    for e in d.entities.values():
        pts.append({"id": f"xp:model:{e['models'][0]}", "kind": "model", "target": e["models"][0], "file": e["file"],
                    "entities": [e["name"]], "fields": [f["name"] for f in e["fields"]],
                    "adds": "new persisted field or relationship", "evidence": [e["evidence"]]})
        for r in e["representations"]:
            pts.append({"id": f"xp:repr:{r}", "kind": "representation", "target": r, "file": ix.file_of(r),
                        "entities": [e["name"]], "adds": "new request/response field",
                        "evidence": [ix.symbol_ev(r, "entity-representation", "medium", "inferred")]})

    # abstractions with in-repo implementations; abstract base entities
    for sid, subs in sorted(ix.subclasses.items()):
        s = ix.symbols.get(sid)
        if not s or ix.is_test(sid) or d.src_generated(ix.file_of(sid)):
            continue
        impls = sorted({i["class"] for i in subs if not ix.is_test(i["class"])})
        if s["kind"] == "interface" or (s.get("bases") or []) and any(re.search(r"ABC|Protocol", b) for b in s["bases"]) \
                or len(impls) >= 2:
            pts.append({"id": f"xp:abstraction:{sid}", "kind": "abstraction", "target": sid, "file": ix.file_of(sid),
                        "implementations": impls, "adds": "new implementation / subclass",
                        "evidence": [ix.symbol_ev(sid, "inheritance-target")] +
                        [{"file": i["file"], "lines": i["lines"], "method": f"inheritance:{i['relation']}",
                          "confidence": i.get("confidence") or "high", "basis": "observed"} for i in subs[:3]]})
    have = {p["target"] for p in pts}
    for b in d.base_types:
        if b["model"] in have:
            continue
        pts.append({"id": f"xp:base-entity:{b['model']}", "kind": "abstraction", "target": b["model"],
                    "file": ix.file_of(b["model"]), "implementations": sorted(i["class"] for i in ix.subclasses.get(b["model"], [])),
                    "adds": "new entity extending a shared persistent base type", "evidence": [b["evidence"]]})

    # notifications / events
    for n in d.notifications:
        pts.append({"id": f"xp:notification:{n['symbol']}", "kind": "notification", "target": n["symbol"],
                    "file": ix.file_of(n["symbol"]), "callers": n["callers"], "external_packages": n["external_packages"],
                    "adds": "new notification triggered from an existing workflow", "evidence": [n["evidence"]]})
    for ev in d.events:
        pts.append({"id": f"xp:event:{ev['file']}:{ev['evidence']['lines'][0]}", "kind": "event", "target": ev["file"],
                    "file": ev["file"], "marker": ev["marker"], "adds": "new event publisher/listener", "evidence": [ev["evidence"]]})

    # composition roots: where routers/modules are registered
    for m in ix.a["api"]["mounts"]:
        pts.append({"id": f"xp:mount:{m['file']}:{m['line']}", "kind": "composition", "target": m.get("parent"),
                    "file": m["file"], "child": m.get("child"), "adds": "register a new router", "evidence": [m["evidence"]]})
    for sid, role in sorted(ix.roles.items()):
        if role["role"] == "module" and not ix.is_test(sid):
            pts.append({"id": f"xp:module:{sid}", "kind": "composition", "target": sid, "file": ix.file_of(sid),
                        "adds": "register providers/controllers in a framework module", "evidence": [role["evidence"]]})

    pts.sort(key=lambda p: (p["kind"], p["id"]))
    return {"points": pts, "schema_change": schema_mechanism(d),
            "counts": dict(sorted(defaultdict(int, {k: sum(1 for p in pts if p["kind"] == k) for k in {p["kind"] for p in pts}}).items()))}

"""Dependency graphs: file, module and package level, external inventory, cycles."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import PurePosixPath

from .detect import norm
from .evidence import HIGH, INFERRED, LOW, MEDIUM, OBSERVED, ev
from .index import RepoIndex
from .util import find_cycle_path, tarjan_scc

# import name -> distribution name, for common mismatches (PyPI)
PY_IMPORT_TO_DIST = {
    "yaml": "pyyaml", "pil": "pillow", "sklearn": "scikit-learn", "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil", "jwt": "pyjwt", "cv2": "opencv-python", "dotenv": "python-dotenv",
    "attr": "attrs", "openssl": "pyopenssl", "magic": "python-magic", "crypto": "pycryptodome",
    "jose": "python-jose", "multipart": "python-multipart", "_pytest": "pytest",
    "pkg_resources": "setuptools", "typing_extensions": "typing-extensions", "google": "protobuf",
    "psycopg2": "psycopg2-binary", "mysqldb": "mysqlclient", "git": "gitpython", "slugify": "python-slugify",
    "markdown": "markdown", "serial": "pyserial", "usb": "pyusb", "zmq": "pyzmq", "docx": "python-docx",
    "jinja2": "jinja2", "sqlalchemy": "sqlalchemy", "email_validator": "email-validator",
}


def module_key(ff: dict) -> str:
    """Grouping key for the module graph: Python package, Java package, JS directory."""
    lang = ff["language"]
    if lang == "python":
        mod = ff["module"]
        if ff["path"].endswith(("__init__.py", "__init__.pyi")):
            return mod or "<root>"
        return mod.rsplit(".", 1)[0] if "." in mod else "<root>"
    if lang == "java":
        return ff.get("package") or "<default>"
    d = str(PurePosixPath(ff["path"]).parent)
    return "<root>" if d == "." else d


def build_dependencies(ix: RepoIndex, tech: dict) -> dict:
    # ---------------------------------------------------------------- file graph
    fedges: dict[tuple[str, str], dict] = {}
    for imp in ix.imports:
        t = imp.get("target_file")
        if not t or t == imp["file"]:
            continue
        e = fedges.setdefault((imp["file"], t), {"from": imp["file"], "to": t, "kinds": set(), "lines": set(),
                                                  "resolution": set()})
        e["kinds"].add("import:" + imp["kind"])
        e["lines"].add(imp["line"])
        e["resolution"].add(imp["resolution"])
    # Java: same-package types are visible without imports
    for path, ff in ix.facts.items():
        if ff["language"] != "java":
            continue
        pkg = ff.get("package") or ""
        for r in ff["refs"]:
            if r["target"] != "type":
                continue
            f = ix.java_classes.get(f"{pkg}.{r['name']}" if pkg else r["name"])
            if f and f != path:
                e = fedges.setdefault((path, f), {"from": path, "to": f, "kinds": set(), "lines": set(),
                                                  "resolution": set()})
                e["kinds"].add("same-package-type-reference")
                e["lines"].add(r["line"])
                e["resolution"].add("same-package")
    file_edges = []
    for (a, b), e in sorted(fedges.items()):
        file_edges.append({"from": a, "to": b, "kinds": sorted(e["kinds"]), "lines": sorted(e["lines"]),
                           "evidence": ev(a, (min(e["lines"]), max(e["lines"])), "import-resolution",
                                          HIGH if e["resolution"] <= {"module-path", "module-path+symbol", "submodule",
                                                                      "relative-path", "fqn", "same-package",
                                                                      "tsconfig-paths", "workspace-package"} else MEDIUM,
                                          OBSERVED)})
    fadj: dict[str, set[str]] = defaultdict(set)
    for e in file_edges:
        fadj[e["from"]].add(e["to"])

    # ---------------------------------------------------------------- module graph
    mkey = {p: module_key(ff) for p, ff in ix.facts.items()}
    modules: dict[str, dict] = {}
    for p, k in mkey.items():
        m = modules.setdefault(k, {"name": k, "language": ix.facts[p]["language"], "files": []})
        m["files"].append(p)
    medges: dict[tuple[str, str], dict] = {}
    for e in file_edges:
        a, b = mkey[e["from"]], mkey[e["to"]]
        if a == b:
            continue
        me = medges.setdefault((a, b), {"from": a, "to": b, "weight": 0, "examples": []})
        me["weight"] += 1
        if len(me["examples"]) < 3:
            me["examples"].append({"from_file": e["from"], "to_file": e["to"], "line": e["lines"][0]})
    madj: dict[str, set[str]] = defaultdict(set)
    for (a, b) in medges:
        madj[a].add(b)

    # ---------------------------------------------------------------- package graph (workspace)
    wps = sorted([w for w in tech.get("workspace_packages", [])], key=lambda w: -len(w["path"]))

    def owner(path: str) -> str | None:
        for w in wps:
            if not w["path"] or path == w["path"] or path.startswith(w["path"] + "/"):
                return f"{w['ecosystem']}:{w['name']}@{w['path'] or '.'}"
        return None

    pkg_files = defaultdict(list)
    for p in ix.facts:
        o = owner(p)
        if o:
            pkg_files[o].append(p)
    pedges: dict[tuple[str, str], dict] = {}
    for e in file_edges:
        a, b = owner(e["from"]), owner(e["to"])
        if a and b and a != b:
            pe = pedges.setdefault((a, b), {"from": a, "to": b, "weight": 0, "source": "imports"})
            pe["weight"] += 1
    names = {w["name"]: f"{w['ecosystem']}:{w['name']}@{w['path'] or '.'}" for w in wps if w.get("name")}
    for d in tech.get("dependencies", []):
        if d["name"] in names:
            src = owner(d["manifest"])
            dst = names[d["name"]]
            if src and src != dst:
                pe = pedges.setdefault((src, dst), {"from": src, "to": dst, "weight": 0, "source": "declared"})
                if pe["source"] == "imports":
                    pe["source"] = "imports+declared"
    packages = [{"id": f"{w['ecosystem']}:{w['name']}@{w['path'] or '.'}", "name": w["name"],
                 "ecosystem": w["ecosystem"], "path": w["path"] or ".", "manifest": w["manifest"],
                 "version": w.get("version"),
                 "files": len(pkg_files.get(f"{w['ecosystem']}:{w['name']}@{w['path'] or '.'}", []))}
                for w in sorted(wps, key=lambda w: (w["path"], w["name"] or ""))]

    # ---------------------------------------------------------------- external inventory
    used: dict[tuple[str, str], dict] = {}
    for imp in ix.imports:
        if imp.get("target_file") or not imp.get("external"):
            continue
        lang = ix.facts[imp["file"]]["language"]
        eco = {"python": "pypi", "java": "maven"}.get(lang, "npm")
        key = (eco, imp["external"])
        u = used.setdefault(key, {"ecosystem": eco, "import_name": imp["external"], "stdlib": imp["stdlib"],
                                  "files": set(), "first": (imp["file"], imp["line"])})
        u["files"].add(imp["file"])
    declared = defaultdict(list)
    for d in tech.get("dependencies", []):
        declared[(d["ecosystem"], d["key"])].append(d)
    inventory = []
    matched_decl = set()
    for (eco, nm), u in sorted(used.items()):
        rec = {"ecosystem": eco, "import_name": nm, "stdlib": u["stdlib"], "importing_files": len(u["files"]),
               "evidence": ev(u["first"][0], (u["first"][1], u["first"][1]), "import-statement", HIGH, OBSERVED)}
        if not u["stdlib"]:
            dist, how = _match_declared(eco, nm, declared, tech)
            if dist:
                rec["declared_as"] = [{"name": d["name"], "spec": d["spec"], "locked_version": d["locked_version"],
                                       "scope": d["scope"], "manifest": d["manifest"]} for d in dist]
                rec["match"] = how
                matched_decl.update((d["ecosystem"], d["key"]) for d in dist)
            else:
                rec["declared_as"] = []
                rec["match"] = "none"
                rec["note"] = "imported but no matching declared dependency (transitive, optional, or import name differs from distribution name)"
        inventory.append(rec)
    unused = []
    for (eco, key), ds in sorted(declared.items()):
        if (eco, key) in matched_decl or ds[0]["scope"] in ("build", "parent") or ds[0]["kind"] == "managed":
            continue
        if eco == "maven":
            continue  # Java imports cannot be mapped to Maven coordinates without the jars
        unused.append({"ecosystem": eco, "name": ds[0]["name"], "scope": ds[0]["scope"],
                       "manifest": ds[0]["manifest"],
                       "evidence": ev(ds[0]["manifest"], ds[0]["evidence"]["lines"], "declared-but-not-imported",
                                      LOW, INFERRED, "may be a plugin, CLI tool, type package or runtime-only dependency")})

    # ---------------------------------------------------------------- cycles
    def cycles(nodes, adj, edge_lookup):
        out = []
        for comp in tarjan_scc(nodes, adj):
            path = find_cycle_path(comp, adj)
            out.append({"size": len(comp), "members": comp, "example_cycle": path,
                        "example_edges": [edge_lookup(a, b) for a, b in zip(path, path[1:])]})
        return out

    file_cycles = cycles(list(ix.facts), fadj, lambda a, b: {"from": a, "to": b, "lines": fedges[(a, b)]["lines"] and sorted(fedges[(a, b)]["lines"])[:5]})
    mod_cycles = cycles(list(modules), madj, lambda a, b: {"from": a, "to": b, "example": medges[(a, b)]["examples"][0]})

    return {
        "file_graph": {"nodes": sorted(ix.facts), "edges": file_edges},
        "module_graph": {"nodes": [{**m, "files": sorted(m["files"])} for _, m in sorted(modules.items())],
                         "edges": [medges[k] for k in sorted(medges)]},
        "package_graph": {"packages": packages, "edges": [pedges[k] for k in sorted(pedges)]},
        "external_inventory": inventory,
        "declared_not_imported": unused,
        "unresolved_imports": [i for i in ix.imports if not i.get("target_file") and not i.get("external")],
        "cycles": {"file": file_cycles, "module": mod_cycles},
        "stats": {
            "files": len(ix.facts), "file_edges": len(file_edges), "modules": len(modules),
            "module_edges": len(medges), "workspace_packages": len(packages), "package_edges": len(pedges),
            "external_packages": sum(1 for r in inventory if not r["stdlib"]),
            "stdlib_modules": sum(1 for r in inventory if r["stdlib"]),
            "file_cycles": len(file_cycles), "module_cycles": len(mod_cycles),
            "imports_total": len(ix.imports),
            "imports_internal": sum(1 for i in ix.imports if i.get("target_file")),
            "imports_external": sum(1 for i in ix.imports if i.get("external")),
            "imports_unresolved": sum(1 for i in ix.imports if not i.get("target_file") and not i.get("external")),
        },
    }


def _match_declared(eco, name, declared, tech):
    if eco == "pypi":
        cands = [norm(name), norm(PY_IMPORT_TO_DIST.get(name.lower(), name))]
        for c in cands:
            if (eco, c) in declared:
                return declared[(eco, c)], "name" if c == norm(name) else "alias-table"
        for (e, k), ds in declared.items():  # e.g. "google.cloud" style prefixes
            if e == eco and (k.startswith(norm(name) + "-") or k.endswith("-" + norm(name))):
                return ds, "prefix"
        return None, None
    if eco == "npm":
        if (eco, name) in declared:
            return declared[(eco, name)], "name"
        if (eco, f"@types/{name}") in declared:
            return declared[(eco, f"@types/{name}")], "types-package"
        return None, None
    if eco == "maven":
        hits = []
        for (e, k), ds in declared.items():
            if e != "maven":
                continue
            gid = k.split(":")[0]
            if name.startswith(gid) or gid.startswith(name):
                hits.extend(ds)
        return (hits, "groupId-prefix") if hits else (None, None)
    return None, None

"""Deterministic human-readable summary of a manifest (no AI interpretation)."""

from __future__ import annotations


def _t(rows, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|") if x is not None else "" for x in r) + " |")
    return "\n".join(out)


def render_report(m: dict, a: dict) -> str:
    r = m["repository"]
    s = m["summary"]
    L = [f"# Repository intelligence report", "",
         f"- Source: `{r['source']}` ({r['source_kind']})",
         f"- Commit: `{r['commit']}`" + (f" ({r['commit_meta'].get('commit_date')})" if r.get("commit_meta") else ""),
         f"- Shallow clone: {r['is_shallow']}; dirty working tree: {r['working_tree_dirty']}",
         f"- Engine: {m['engine']['name']} {m['engine']['version']}, manifest schema {m['schema_version']}", "",
         "Generated deterministically from `manifest.json` and `artifacts/`. Every number below is a count of "
         "extracted facts; see the artifacts for evidence (file, lines, method, confidence, basis).", "",
         "## Languages", "",
         _t([(l["name"], l["files"], l["bytes"], f"{l['share']:.1%}", l["support"]) for l in m["languages"]],
            ["Language", "Files", "Bytes", "Share", "Support"]), "",
         "## Summary", "",
         _t([(k, v if not isinstance(v, list) else ", ".join(v)) for k, v in s.items()], ["Metric", "Value"]), ""]
    tech = a["tech"]
    if tech["frameworks"]:
        L += ["## Frameworks (from declared dependencies)", "",
              _t([(f["name"], f["category"], ", ".join(f["versions"]), f["evidence"][0]["file"]) for f in tech["frameworks"]],
                 ["Framework", "Category", "Versions", "Evidence"]), ""]
    cg = a["callgraph"]["stats"]
    L += ["## Call graph", "",
          f"{cg['call_sites']} call sites: {cg['internal_call_sites']} resolved inside the repo "
          f"({cg['internal_edges']} unique edges), {cg['external_call_sites']} to external packages, "
          f"{cg['unresolved_call_sites']} unresolved.", "",
          _t(sorted(cg["edges_by_resolution"].items()), ["Resolution rule", "Edges"]), "",
          _t(sorted(cg["unresolved_by_reason"].items()), ["Unresolved reason", "Call sites"]), ""]
    d = a["dependencies"]["stats"]
    L += ["## Dependencies", "",
          f"{d['file_edges']} file edges, {d['module_edges']} module edges, {d['external_packages']} external packages, "
          f"{d['stdlib_modules']} stdlib modules; cycles: {d['file_cycles']} file-level, {d['module_cycles']} module-level.", ""]
    for c in a["dependencies"]["cycles"]["module"][:10]:
        L.append(f"- Module cycle ({c['size']}): {' -> '.join(c['example_cycle'])}")
    api = a["api"]
    if api["endpoints"]:
        L += ["", "## API endpoints", "",
              _t([(",".join(e["methods"]), e["path"], e["framework"], f"{e['file']}:{e['lines'][0]}",
                   "yes" if e["auth"]["required"] else "", (e["response_model"] or {}).get("name"))
                  for e in api["endpoints"][:200]], ["Methods", "Path", "Framework", "Handler", "Auth evidence", "Response"]), ""]
        if len(api["endpoints"]) > 200:
            L.append(f"_{len(api['endpoints']) - 200} more in artifacts/api.json_")
    db = a["database"]
    if db["models"]:
        L += ["", "## Data models", "",
              _t([(x["name"], x["orm"], x["table"], len(x["fields"]), f"{x['file']}:{x['lines'][0]}") for x in db["models"]],
                 ["Model", "ORM", "Table", "Fields", "Defined at"]), ""]
    if db["migrations"]:
        L += ["", "## Migrations", ""] + [f"- {g['tool']} in `{g['directory']}`: {len(g['items'])} files" for g in db["migrations"]]
    t = a["tests"]
    L += ["", "## Tests", "",
          f"{t['stats']['test_files']} test files, {t['stats']['test_cases']} test cases, {t['stats']['fixtures']} fixtures, "
          f"{t['stats']['factories']} factories/helpers; levels {t['stats']['by_level']}.", ""]
    if t["commands"]:
        L += [_t([(c["command"], c["cwd"], c["framework"], c["confidence"]) for c in t["commands"]],
                 ["Inferred command (not executed)", "cwd", "Framework", "Confidence"]), ""]
    ar = a["architecture"]
    L += ["## Architecture (rule-based, inferred)", "",
          _t([(x["layer"], x["files"]) for x in ar["layers"]], ["Layer", "Files"]), "",
          _t([(x["id"], x["files"], x["loc"], x["endpoints"], x["orm_models"], ", ".join(f"{k}:{v}" for k, v in list(x["layers"].items())[:3]))
              for x in ar["subsystems"]], ["Subsystem", "Files", "LOC", "Endpoints", "Models", "Main layers"]), ""]
    if ar["entry_points"]:
        L += ["Entry points:", ""] + [f"- {e['kind']}: {e.get('file') or e.get('name')} {('-> ' + e['target']) if e.get('target') else ''}".rstrip()
                                      for e in ar["entry_points"][:40]]
    if ar["external_integrations"]:
        L += ["", "External integrations:", ""] + [f"- {i['category']}: {', '.join(sorted({p['package'] for p in i['packages']}))}"
                                                  for i in ar["external_integrations"]]
    diag = a["diagnostics"]
    L += ["", "## Diagnostics", "",
          f"- Files with parse errors: {len(diag['parse_errors'])}",
          f"- Adapter failures: {len(diag['adapter_failures'])}",
          f"- Skipped files by reason: {diag['skipped_by_reason']}",
          f"- Languages detected but not structurally analysed: {', '.join(l['name'] for l in diag['unsupported_languages']) or 'none'}",
          "", "## Limitations", ""] + [f"- {x}" for x in m["limitations"]]
    return "\n".join(L) + "\n"

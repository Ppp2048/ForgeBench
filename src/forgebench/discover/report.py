"""Markdown feature report (human review of grounding, impact and diversity)."""

from __future__ import annotations


def _ev(e: dict | None) -> str:
    if not e:
        return ""
    ln = e.get("lines")
    loc = f"{e['file']}:{ln[0]}" + (f"-{ln[1]}" if ln and ln[1] != ln[0] else "") if ln else (e.get("file") or "?")
    return f"`{loc}` ({e['method']}, {e['confidence']}/{e['basis']})"


def _cand(c: dict, full: bool) -> list[str]:
    s = c["scores"]
    L = [f"### {c.get('rank', '-')}. {c['name']}  `{c['id']}`", "",
         f"*{c['category']} · pattern `{c['pattern']}` · entity `{c['entity']}` · score **{s['total']}** ({s['verdict']}) · status **{c['status']}**", "",
         f"**User problem.** {c['user_problem']}", "",
         f"**Proposed behaviour.** {c['behavior']['summary']}"]
    if c["behavior"].get("rules"):
        L += [""] + [f"- rule: {r}" for r in c["behavior"]["rules"]]
    L += ["", "**Acceptance criteria**", ""]
    L += [f"- {a['id']} ({a['check']}): given {a['given']}, when {a['when']}, then {a['then']}" for a in c["acceptance_criteria"]]
    L += ["", "**Components**", "", "| action | target | layer | reason | evidence |", "|---|---|---|---|---|"]
    L += [f"| {k['action']} | `{k['target']}` | {k.get('layer') or ''} | {k['reason']} | {_ev(k.get('evidence'))} |" for k in c["components"]]
    if c["reused"]:
        L += ["", "**Reuses**", ""] + [f"- {r['name']} — {_ev(r.get('evidence'))}" for r in c["reused"]]
    L += ["", "**New capabilities:** " + ", ".join(c["new_capabilities"])]
    infra = c["dependencies"]["infrastructure"]
    if infra:
        L += ["", "**Infrastructure:** " + "; ".join(f"{i['name']} = {'available' if i['available'] else 'MISSING'} ({i['detail']})" for i in infra)]
    if c["analogs"]:
        L += ["", "**In-repo analogs:** " + "; ".join(f"{a['description']} " + ", ".join(_ev(e) for e in a["evidence"][:2]) for a in c["analogs"])]
    if c["risks"]:
        L += ["", "**Risks**", ""] + [f"- ({r['severity']}) {r['risk']} " + ", ".join(_ev(e) for e in r["evidence"][:2]) for r in c["risks"]]
    sm = c["impact"]["summary"]
    label = {n["id"]: n.get("label") or n["id"].split(":", 1)[-1] for n in c["impact"]["nodes"]}
    lst = lambda ids: ", ".join(f"`{label.get(i, i)}`" for i in ids) or "—"  # noqa: E731
    L += ["", f"**Change impact:** {sm['counts']['directly_modified']} directly modified, {sm['counts']['new_elements']} new, "
          f"{sm['counts']['indirectly_affected']} indirectly affected symbols, {len(sm['tests_likely_affected'])} tests likely affected; "
          f"APIs {lst(sm['apis'])}; entities {lst(sm['db_entities'])}; external {lst(sm['external_services'])}"]
    if full and sm["indirectly_affected"]:
        L += ["", "Indirectly affected (with strongest edge confidence): " + ", ".join(
            f"`{n}`" for n in sm["indirectly_affected"][:10]) + (" …" if len(sm["indirectly_affected"]) > 10 else "")]
    if full and sm["tests_likely_affected"]:
        L += ["", "Tests likely affected: " + ", ".join(f"`{t['id']}` ({t['confidence']})" for t in sm["tests_likely_affected"][:8])
              + (" …" if len(sm["tests_likely_affected"]) > 8 else "")]
    L += ["", "**Scores** (rule-based): " + ", ".join(f"{k.replace('_', ' ')} {v['score']}" for k, v in s["dimensions"].items())]
    if c["rejections"]:
        L += ["", "**Rejected:** " + "; ".join(f"{r['rule']} — {r['detail']}" for r in c["rejections"])]
    if c.get("similar_to"):
        L += ["", f"**Suppressed** as near-duplicate of `{c['similar_to']['id']}` (similarity {c['similar_to']['similarity']})"]
    return L + [""]


def render(features: dict, domain: dict) -> str:
    d = features["data"]
    dm = domain["data"]
    sm = d["summary"]
    L = ["# Feature discovery report", "",
         f"Commit `{features['commit']}` · snapshot `{features['snapshot_id'][:16]}` · manifest sha256 `{features['manifest_sha256'][:16]}` · "
         f"engine {features['engine']['name']} {features['engine']['version']} ({features['engine']['method']})", "",
         "Scores are deterministic formulas over repository facts. They rank candidates; they are not probabilities and "
         "contain no model-generated confidence.", "",
         "## Domain", "",
         f"- Entities: {', '.join(e['name'] for e in dm['entities']) or '—'}",
         f"- Operations: {len(dm['operations'])} ({len(dm['unmapped_operations'])} not mapped to an entity)",
         f"- Services/data access: {len(dm['services'])}; business rules: {len(dm['business_rules'])}; "
         f"notifications: {len(dm['notifications'])}; event markers: {len(dm['event_markers'])}",
         f"- Schema change mechanism: {d['extension_points']['schema_change']['mechanism'] or 'none found'}",
         f"- Extension points: " + ", ".join(f"{k} {v}" for k, v in d["extension_points"]["counts"].items()), "",
         "## Summary", "",
         f"- Candidates generated: {sm['candidates_generated']} — " + ", ".join(f"{k} {v}" for k, v in sm["by_status"].items()),
         f"- Selected by category: " + ", ".join(f"{k} {v}" for k, v in sm["selected_by_category"].items() if v),
         f"- Rejections by rule: " + (", ".join(f"{k} {v}" for k, v in sm["rejections_by_rule"].items()) or "none"), ""]
    if sm["source_files_mismatched"]:
        L += [f"- WARNING: {len(sm['source_files_mismatched'])} source files did not match the snapshot and were not read", ""]
    sel = [c for c in d["candidates"] if c["status"] == "selected"]
    L += ["## Selected features", ""]
    if not sel:
        L += ["None. " + ("No candidate passed the rejection rules." if d["candidates"] else
                          "No feature pattern found its preconditions in this repository."), ""]
    for c in sel:
        L += _cand(c, full=True)
    rest = [c for c in d["candidates"] if c["status"] != "selected"]
    if rest:
        L += ["## Other candidates", "", "| id | status | score | name | reason |", "|---|---|---|---|---|"]
        for c in rest:
            why = "; ".join(r["rule"] for r in c["rejections"]) or (f"near-duplicate of {c['similar_to']['id']}" if c.get("similar_to")
                                                                     else c.get("reserve_reason", ""))
            L.append(f"| `{c['id']}` | {c['status']} | {c['scores']['total']} | {c['name']} | {why} |")
        L.append("")
    if d["skipped_preconditions"]:
        L += ["## Patterns skipped because the capability already exists", ""]
        L += [f"- {s['pattern']} / {s['entity']}: {s['reason']} " + ", ".join(_ev(e) for e in s["evidence"][:1]) for s in d["skipped_preconditions"]]
        L.append("")
    L += ["## Limitations", ""] + [f"- {x}" for x in d["limitations"]]
    return "\n".join(L) + "\n"

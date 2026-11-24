"""Module A: task specification.

The adapter supplies concrete content (exact interface, messages, decisions); this module completes it
with Phase 3 provenance, checks it for ambiguity and implementation leakage, and renders spec.md."""

from __future__ import annotations

import re

SECTIONS = ("title", "problem_statement", "interface", "requirements", "acceptance_criteria", "non_functional",
            "edge_cases", "out_of_scope", "preserve", "decisions")

VAGUE = re.compile(r"\b(etc|appropriate(?:ly)?|as needed|TBD|TODO|and so on|reasonable|properly|somehow|if possible|"
                   r"as required|various|should probably|maybe|perhaps)\b", re.I)
PLACEHOLDER = re.compile(r"<(?:text|absent|value|something|tbd|x)>", re.I)


def build(adapter_spec: dict, cand: dict) -> dict:
    s = {k: adapter_spec.get(k) for k in SECTIONS}
    s["source_feature"] = {"id": cand["id"], "name": cand["name"], "pattern": cand["pattern"], "family": cand["family"],
                           "entity": cand["entity"], "phase3_open_choices": cand.get("clarity", {}).get("open_choices", []),
                           "phase3_acceptance": [a["id"] for a in cand["acceptance_criteria"]]}
    return s


def text_of(spec: dict) -> str:
    parts = [spec["title"], spec["problem_statement"]]
    for k in ("requirements", "non_functional", "edge_cases", "out_of_scope", "preserve"):
        parts += spec[k]
    for a in spec["acceptance_criteria"]:
        parts += [a["given"], a["when"], a["then"]]
    return "\n".join(parts)


def check(spec: dict, ac_tests: dict[str, list[str]], test_names: set[str], new_symbols: set[str]) -> list[dict]:
    """Ambiguity, completeness, traceability and leakage findings (empty list = clean)."""
    issues = []
    for k in SECTIONS:
        if not spec.get(k):
            issues.append({"rule": "section-missing", "detail": k})
    t = text_of(spec)
    for m in sorted(set(x.group(0).lower() for x in VAGUE.finditer(t))):
        issues.append({"rule": "vague-wording", "detail": m})
    for m in sorted(set(PLACEHOLDER.findall(t))):
        issues.append({"rule": "unresolved-placeholder", "detail": m})
    ids = [a["id"] for a in spec["acceptance_criteria"]]
    if len(ids) != len(set(ids)):
        issues.append({"rule": "duplicate-acceptance-id", "detail": ids})
    for a in spec["acceptance_criteria"]:
        for f in ("given", "when", "then"):
            if not a.get(f, "").strip():
                issues.append({"rule": "acceptance-incomplete", "detail": f"{a['id']}.{f}"})
        tests = ac_tests.get(a["id"], [])
        if not tests:
            issues.append({"rule": "acceptance-untested", "detail": a["id"]})
        for tn in tests:
            if tn not in test_names:
                issues.append({"rule": "acceptance-test-missing", "detail": f"{a['id']} -> {tn}"})
    for oc in spec["source_feature"]["phase3_open_choices"]:
        topic = oc.get("topic") if isinstance(oc, dict) else str(oc)
        if not any(topic and topic.lower() in d["topic"].lower() for d in spec["decisions"]):
            issues.append({"rule": "open-choice-unresolved", "detail": topic})
    iface = repr(spec["interface"])
    for sym in sorted(new_symbols):
        if len(sym) > 3 and re.search(rf"\b{re.escape(sym)}\b", t) and sym not in iface:
            issues.append({"rule": "implementation-leak", "detail": f"spec names internal symbol {sym!r}"})
    return issues


def new_symbols(patch: str, lang: str) -> set[str]:
    """Functions/methods/constants the reference patch defines (used to detect leaks into the spec)."""
    added = "\n".join(l[1:] for l in patch.splitlines() if l.startswith("+") and not l.startswith("+++"))
    if lang == "python":
        return set(re.findall(r"(?m)^\s*def (\w+)\(", added)) | set(re.findall(r"(?m)^([A-Z][A-Z0-9_]+)\s*=", added))
    return set(re.findall(r"(?m)^\s*(?:public|private|protected|static|\s)+[\w<>\[\], ]+\s+(\w+)\s*\(", added))


def render_md(spec: dict, task_id: str) -> str:
    L = [f"# {spec['title']}", "", f"Task `{task_id}`", "", "## Problem", "", spec["problem_statement"], "", "## Interface", ""]
    L += ["```json", _json(spec["interface"]), "```", "", "## Requirements", ""]
    L += [f"{i}. {r}" for i, r in enumerate(spec["requirements"], 1)]
    L += ["", "## Acceptance criteria", "", "| ID | Given | When | Then |", "|---|---|---|---|"]
    L += [f"| {a['id']} | {_c(a['given'])} | {_c(a['when'])} | {_c(a['then'])} |" for a in spec["acceptance_criteria"]]
    for title, key in (("Non-functional constraints", "non_functional"), ("Edge cases", "edge_cases"),
                       ("Out of scope", "out_of_scope"), ("Existing behaviour that must be preserved", "preserve")):
        L += ["", f"## {title}", ""] + [f"- {x}" for x in spec[key]]
    L += ["", "## Decisions taken while specifying", "", "| Topic | Decision | Basis |", "|---|---|---|"]
    L += [f"| {_c(d['topic'])} | {_c(d['choice'])} | {_c(d['basis'])} |" for d in spec["decisions"]]
    return "\n".join(L) + "\n"


def _c(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def _json(o) -> str:
    import json
    return json.dumps(o, indent=2, ensure_ascii=False)

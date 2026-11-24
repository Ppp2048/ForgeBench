"""Rejection rules and diversity-aware selection."""

from __future__ import annotations

import math

REQUIRED_INFRA = {"email-delivery", "schema-change-mechanism", "authentication"}
MAX_DIRECT_CODE = 8
MAX_LAYERS = 4
SIMILAR = 0.75
PER_FAMILY = 2
PER_ENTITY = 3


def rejections(cx, c: dict) -> list[dict]:
    out = []
    code = [k for k in c["components"] if k["action"] != "reuse" and k.get("layer") != "test"]

    missing = [i for i in c["dependencies"]["infrastructure"] if i["name"] in REQUIRED_INFRA and not i["available"]]
    if missing:
        out.append({"rule": "R1-unavailable-infrastructure", "detail": "; ".join(f"{i['name']}: {i['detail']}" for i in missing),
                    "evidence": [e for i in missing for e in i["evidence"]][:3]})

    contra = []
    if c["pattern"] == "crud-gap" and c["read_only_entity"] and c["precondition"]["missing"] in ("update", "delete"):
        contra.append("the entity is exposed read-only (no create/update/delete anywhere): it is reference data managed outside the API")
    gen = [k["file"] for k in code if cx.d.src_generated(k["file"])]
    if gen:
        contra.append(f"would modify generated code: {', '.join(sorted(set(gen)))}")
    if contra:
        out.append({"rule": "R2-architectural-contradiction", "detail": "; ".join(contra), "evidence": []})

    if c["scores"]["dimensions"]["behavior_clarity"]["score"] < 0.5 or not code:
        out.append({"rule": "R3-too-vague", "detail": "behaviour has unresolved choices or no concrete component binding",
                    "evidence": []})

    layers = {k.get("layer") for k in code}
    if len(code) > MAX_DIRECT_CODE or len(layers) > MAX_LAYERS:
        out.append({"rule": "R4-scope-too-large", "detail": f"{len(code)} directly changed code components across {len(layers)} layers",
                    "evidence": []})

    es = c.get("external_service")
    if es and not es["accessible_in_tests"]:
        out.append({"rule": "R5-inaccessible-external-service",
                    "detail": f"{es['name']} has no test double or local substitute in the repository's tests", "evidence": es["evidence"]})

    if not cx.ix.test_frameworks or len(c["acceptance_criteria"]) < 2:
        out.append({"rule": "R6-no-reliable-acceptance-criteria",
                    "detail": "no test framework detected" if not cx.ix.test_frameworks else "fewer than two acceptance criteria",
                    "evidence": []})
    return out


def _direct(c: dict) -> set[str]:
    return {k["target"] for k in c["components"] if k["action"] != "reuse" and k.get("layer") != "test"}


def similarity(a: dict, b: dict) -> float:
    da, db = _direct(a), _direct(b)
    jac = len(da & db) / len(da | db) if da | db else 0.0
    s = 0.35 * (a["entity"] == b["entity"]) + 0.15 * (a["category"] == b["category"]) + 0.35 * jac + 0.15 * (a["family"] == b["family"])
    return round(min(1.0, s), 3)


def select(cands: list[dict], limit: int) -> None:
    """Annotates candidates in place with status: rejected | suppressed | selected | reserve."""
    ok = [c for c in cands if not c["rejections"]]
    for c in cands:
        if c["rejections"]:
            c["status"] = "rejected"
    ok.sort(key=lambda c: (-c["scores"]["total"], c["id"]))
    kept = []
    for c in ok:
        near = [(similarity(c, k), k) for k in kept]
        near = [(s, k) for s, k in near if s >= SIMILAR]
        if near:
            s, k = max(near, key=lambda t: t[0])
            c["status"] = "suppressed"
            c["similar_to"] = {"id": k["id"], "similarity": s}
        else:
            kept.append(c)
    # round-robin over categories, best first, with per-family/per-entity caps
    by_cat: dict[str, list[dict]] = {}
    for c in kept:
        by_cat.setdefault(c["category"], []).append(c)
    fam, ent, chosen = {}, {}, []
    per_entity = max(PER_ENTITY, math.ceil(limit / max(1, len({c["entity"] for c in kept}))))
    # first pass: the best candidate of every category (diversity of feature types beats entity balance)
    for cat in sorted(by_cat, key=lambda k: (-by_cat[k][0]["scores"]["total"], k)):
        if len(chosen) >= limit:
            break
        q = by_cat[cat]
        for i, c in enumerate(q):
            if fam.get(c["family"], 0) < PER_FAMILY:
                q.pop(i)
                fam[c["family"]] = fam.get(c["family"], 0) + 1
                ent[c["entity"]] = ent.get(c["entity"], 0) + 1
                c["status"] = "selected"
                chosen.append(c)
                break
    while len(chosen) < limit and any(by_cat.values()):
        progressed = False
        for cat in sorted(by_cat, key=lambda k: (-by_cat[k][0]["scores"]["total"] if by_cat[k] else 0, k)):
            q = by_cat[cat]
            while q:
                c = q.pop(0)
                if fam.get(c["family"], 0) >= PER_FAMILY or ent.get(c["entity"], 0) >= per_entity:
                    c["status"] = "reserve"
                    c["reserve_reason"] = "family or entity cap reached (diversity)"
                    continue
                fam[c["family"]] = fam.get(c["family"], 0) + 1
                ent[c["entity"]] = ent.get(c["entity"], 0) + 1
                c["status"] = "selected"
                chosen.append(c)
                progressed = True
                break
            if len(chosen) >= limit:
                break
        if not progressed:
            break
    for q in by_cat.values():
        for c in q:
            c["status"] = "reserve"
            c.setdefault("reserve_reason", "selection limit reached")
    for i, c in enumerate(chosen, 1):
        c["rank"] = i

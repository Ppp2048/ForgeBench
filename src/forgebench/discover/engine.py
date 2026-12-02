"""Orchestration: manifest + checkout -> features.json, domain.json, report.md (deterministic)."""

from __future__ import annotations

import hashlib
import json
from importlib import resources
from pathlib import Path

import jsonschema

from ..click_features import CLICK_URL
from ..intel.util import dumps, write_json
from . import CANDIDATES_SCHEMA, CANDIDATES_SCHEMA_VERSION, DISCOVERY_ENGINE, DISCOVERY_VERSION
from .click import p_click
from .domain import Domain
from .extensions import find_extension_points
from .impact import build_impact
from .intel import Intel
from .patterns import CATEGORIES, PATTERNS, Ctx
from .report import render
from .scoring import score
from .selection import rejections, select
from .source import Source


def _cid(c: dict) -> str:
    key = json.dumps([c["pattern"], c["entity"], c["family"], c["precondition"]], sort_keys=True)
    return "F-" + hashlib.sha1(key.encode()).hexdigest()[:10]


def discover(intel_dir: Path, repo: Path, limit: int = 12, strict_commit: bool = True) -> dict:
    ix = Intel(Path(intel_dir))
    src = Source(Path(repo), ix, strict_commit=strict_commit)
    d = Domain(ix, src)
    xp = find_extension_points(d)
    cx = Ctx(d, xp)

    cands, seen, pattern_runs = [], set(), []
    is_click = (ix.manifest["repository"].get("remote_url") or "").removesuffix(".git") == CLICK_URL
    patterns = [*PATTERNS, p_click] if is_click else PATTERNS
    for p in patterns:
        made = p(cx)
        pattern_runs.append({"pattern": p.__name__[2:].replace("_", "-"), "candidates": len(made)})
        for c in made:
            c["id"] = _cid(c)
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            cands.append(c)
    for c in cands:
        c["impact"] = build_impact(cx, c)
        c["scores"] = score(cx, c, c["impact"])
        c["rejections"] = rejections(cx, c)
    select(cands, limit)
    order = {"selected": 0, "reserve": 1, "suppressed": 2, "rejected": 3}
    cands.sort(key=lambda c: (order[c["status"]], c.get("rank", 0), -c["scores"]["total"], c["id"]))

    sel = [c for c in cands if c["status"] == "selected"]
    summary = {
        "candidates_generated": len(cands),
        "by_status": {s: sum(1 for c in cands if c["status"] == s) for s in order},
        "selected_by_category": {k: sum(1 for c in sel if c["category"] == k) for k in CATEGORIES},
        "rejections_by_rule": dict(sorted({r["rule"]: sum(1 for c in cands for x in c["rejections"] if x["rule"] == r["rule"])
                                           for c in cands for r in c["rejections"]}.items())),
        "pattern_runs": pattern_runs,
        "source_files_mismatched": sorted(set(src.mismatched)),
    }
    data = {
        "summary": summary,
        "candidates": cands,
        "skipped_preconditions": cx.skipped,
        "extension_points": xp,
        "limitations": LIMITATIONS,
    }
    env = {"schema": CANDIDATES_SCHEMA, "schema_version": CANDIDATES_SCHEMA_VERSION, "commit": ix.commit,
           "snapshot_id": ix.snapshot_id, "manifest_sha256": ix.manifest_sha256,
           "engine": {"name": DISCOVERY_ENGINE, "version": DISCOVERY_VERSION, "method": "rule-based (no LLM)",
                      "executes_repository_code": False, "limit": limit},
           "data": data}
    return {"features": env, "domain": {**{k: env[k] for k in ("commit", "snapshot_id", "manifest_sha256")},
                                        "schema": "forgebench.domain-model", "schema_version": "1.0.0",
                                        "data": d.to_json()}}


LIMITATIONS = [
    "Candidates come from a fixed catalog of feature patterns; the engine does not invent features outside it.",
    "Component bindings rely on Phase 2 static facts (call graph, roles, ORM models); dynamic dispatch and runtime "
    "registration are invisible, so impact graphs can miss affected code.",
    "Indirect impact is limited to two call hops and 25 references per modified class.",
    "Feasibility scores are formulas over counts; they rank candidates and are not calibrated probabilities.",
    "Related test files are found by static reach, request paths in tests and file names; a test that exercises "
    "the code another way is not found.",
    "Prose (user problem, behaviour, acceptance criteria) is filled from pattern templates with names from the code.",
]


def _schema() -> dict:
    return json.loads(resources.files("forgebench.discover.schemas").joinpath("feature-candidates.schema.json").read_text("utf-8"))


def validate_features(env: dict) -> list[str]:
    v = jsonschema.Draft202012Validator(_schema())
    return [f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in sorted(v.iter_errors(env), key=lambda e: list(map(str, e.absolute_path)))][:50]


def run(intel_dir: Path, repo: Path, out: Path, limit: int = 12, strict_commit: bool = True) -> dict:
    res = discover(intel_dir, repo, limit=limit, strict_commit=strict_commit)
    errs = validate_features(res["features"])
    if errs:
        raise ValueError("features.json does not validate: " + "; ".join(errs[:5]))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    h1 = write_json(out / "features.json", res["features"])
    h2 = write_json(out / "domain.json", res["domain"])
    md = render(res["features"], res["domain"])
    (out / "report.md").write_bytes(md.encode("utf-8"))
    return {"features_sha256": h1, "domain_sha256": h2, "summary": res["features"]["data"]["summary"]}


__all__ = ["discover", "run", "validate_features", "dumps"]

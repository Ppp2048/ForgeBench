"""Rule-based feasibility scoring.

Every dimension is a fixed formula over counts taken from the candidate and its impact graph; the inputs
are recorded next to the score so a reader can recompute it. No model judgement is involved, and the
score is a ranking heuristic, not a probability of success.
"""

from __future__ import annotations

from pathlib import PurePosixPath

WEIGHTS = {
    "architectural_compatibility": 0.20,
    "implementation_scope": 0.15,
    "dependency_complexity": 0.10,
    "testability": 0.20,
    "infrastructure_availability": 0.10,
    "regression_risk": 0.10,
    "behavior_clarity": 0.15,
}
FEASIBLE, RISKY = 0.65, 0.50


def _clamp(x: float) -> float:
    return round(max(0.0, min(1.0, x)), 3)


def score(cx, c: dict, impact: dict) -> dict:
    ix = cx.ix
    comps = c["components"]
    code = [k for k in comps if k["action"] != "reuse" and k.get("layer") != "test"]
    dirs_known = {str(PurePosixPath(f).parent) for f in ix.files}
    new_dirs = sorted({str(PurePosixPath(k["file"]).parent) for k in comps if k["kind"] == "new-file"} - dirs_known)
    analog = any(a.get("evidence") for a in c["analogs"]) or bool(c["reused"])

    dims = {}
    dims["architectural_compatibility"] = {
        "score": _clamp(0.5 + 0.4 * analog + 0.1 * (not new_dirs)),
        "formula": "0.5 + 0.4*has_in_repo_analog + 0.1*no_new_directories",
        "inputs": {"has_in_repo_analog": analog, "new_directories": new_dirs}}

    sym_changes = sum(1 for k in code if k["kind"] in ("symbol", "new-symbol"))
    new_files = sum(1 for k in code if k["kind"] == "new-file")
    schema_files = sum(1 for k in code if k.get("layer") == "migration")
    units = sym_changes + 2 * new_files + schema_files
    dims["implementation_scope"] = {
        "score": _clamp(1 - (units - 1) / 10),
        "formula": "1 - (units-1)/10, units = symbol changes + 2*new non-test files + schema files",
        "inputs": {"symbol_changes": sym_changes, "new_files": new_files, "schema_files": schema_files, "units": units}}

    modules = sorted({str(PurePosixPath(k["file"]).parent) for k in code})
    pk = len(c.get("new_external_packages") or [])
    dims["dependency_complexity"] = {
        "score": _clamp(1 - 0.3 * pk - 0.05 * max(0, len(modules) - 1)),
        "formula": "1 - 0.3*new_external_packages - 0.05*(modules_touched-1)",
        "inputs": {"new_external_packages": pk, "modules_touched": modules}}

    fw = bool(ix.test_frameworks)
    related = any(k.get("layer") == "test" and k["action"] == "modify" for k in comps)
    needs_http = any(a.get("check") == "http" for a in c["acceptance_criteria"])
    harness = bool(cx.d.test_harness["api_client"]) or not needs_http
    dims["testability"] = {
        "score": _clamp(0.3 * fw + 0.4 * related + 0.3 * harness),
        "formula": "0.3*test_framework + 0.4*related_tests_exist + 0.3*harness_for_acceptance_checks",
        "inputs": {"test_frameworks": ix.test_frameworks, "related_tests_exist": related,
                   "http_checks": needs_http, "api_test_harness": bool(cx.d.test_harness["api_client"])}}

    # the HTTP test harness is scored under testability only (not double-counted here)
    infra = [i for i in c["dependencies"]["infrastructure"] if i["name"] != "api-test-harness"]
    avail = sum(1 for i in infra if i["available"])
    dims["infrastructure_availability"] = {
        "score": _clamp(avail / len(infra) if infra else 1.0),
        "formula": "available / required runtime infrastructure items (1.0 when none is required)",
        "inputs": {i["name"]: i["available"] for i in infra}}

    s = impact["summary"]
    fan_in = len(s["indirectly_affected"])
    ind_eps = sum(1 for n in impact["nodes"] if n["type"] == "endpoint" and n["role"] == "indirect")
    dims["regression_risk"] = {
        "score": _clamp(1 - 0.02 * fan_in - 0.08 * ind_eps - 0.2 * bool(c["schema_change"])),
        "formula": "1 - 0.02*indirectly_affected_symbols - 0.08*indirectly_affected_endpoints - 0.2*schema_change",
        "inputs": {"indirectly_affected_symbols": fan_in, "indirectly_affected_endpoints": ind_eps,
                   "schema_change": bool(c["schema_change"])},
        "note": "higher is safer"}

    cl = c["clarity"]
    dims["behavior_clarity"] = {
        "score": _clamp(cl["base"] - 0.15 * len(cl["open_choices"])),
        "formula": "pattern_base - 0.15*open_choices",
        "inputs": {"pattern_base": cl["base"], "open_choices": cl["open_choices"],
                   "acceptance_criteria": len(c["acceptance_criteria"])}}

    total = round(sum(WEIGHTS[k] * v["score"] for k, v in dims.items()), 3)
    verdict = "feasible" if total >= FEASIBLE else "feasible-with-risks" if total >= RISKY else "weak"
    return {"method": "rule-based", "weights": WEIGHTS, "dimensions": dims, "total": total, "verdict": verdict,
            "caveat": "heuristic ranking from repository facts; not a calibrated probability and not model confidence"}

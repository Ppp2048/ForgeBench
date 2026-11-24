"""Module E: quality gate. A task is accepted only if every check passes; each failure names its evidence."""

from __future__ import annotations

THRESHOLDS = {"min_mutation_score": 0.75, "min_valid_mutants": 6, "min_fail_to_pass": 2, "reruns": 2}


def evaluate(ev: dict, thresholds: dict | None = None) -> dict:
    th = {**THRESHOLDS, **(thresholds or {})}
    checks = []

    def add(cid: str, ok: bool, detail: str, rule: str):
        checks.append({"id": cid, "passed": bool(ok), "rule": rule, "detail": detail})

    issues = ev["spec_issues"]
    add("spec-unambiguous", not issues, "; ".join(f"{i['rule']}: {i['detail']}" for i in issues) or "no findings",
        "requirements are complete, concrete, traceable to tests and do not leak implementation symbols")

    rep = ev["reproducibility"]
    add("start-reproducible", rep["head_matches"] and rep["clean"] and rep["tree_stable"] and rep["patches_apply"],
        f"commit {rep['commit'][:12]} tree {rep['tree'][:12]} stable={rep['tree_stable']} patches_apply={rep['patches_apply']}",
        "the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it")

    add("base-suite-green", ev["base"]["failing"] == [],
        f"{ev['base']['summary']}; failing: {ev['base']['failing'][:5]}",
        "the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed)")

    ref = ev["reference"]
    timed_out = ref.get("timed_out", False)
    add("reference-passes", ref["build_error"] is None and not timed_out and ref["feature_failing"] == []
        and ref["feature_missing"] == [],
        f"build_error={ref['build_error']}; timed_out={timed_out}; failing={ref['feature_failing']}; "
        f"not collected={ref['feature_missing']}",
        "the reference build finishes within its time limit and all feature tests are collected and pass")

    add("no-regressions", ref["regressions"] == [], f"{len(ref['regressions'])} previously passing test(s) fail: {ref['regressions'][:5]}",
        "every test that passed at the starting commit still passes with the reference implementation")

    f2p = ev["fail_to_pass"]
    add("fail-to-pass", not f2p["unjustified_base_passes"] and len(f2p["fail_to_pass"]) >= th["min_fail_to_pass"],
        f"{len(f2p['fail_to_pass'])} fail at base and pass on reference; unjustified base passes: {f2p['unjustified_base_passes']}",
        "feature tests fail against the original code unless a written justification says why they guard preserved behaviour")

    fl = ev["flakiness"]
    hung = fl.get("timed_out", [])
    add("deterministic", fl["flaky"] == [] and not hung and fl["reruns"] >= th["reruns"],
        f"{fl['reruns']} extra run(s); flaky: {fl['flaky']}; timed out: {hung}",
        "feature tests give the same outcome on repeated runs, and every run finishes within its time limit")

    lint = ev["lint"]
    add("conventions", lint["ok"], lint["detail"], "the patch passes the repository's own formatter/lint configuration")

    sc = ev["scope"]
    add("patch-scope", sc["ok"], sc["detail"],
        "reference touches only source files, tests only test files, and no dependency manifest or lockfile changes")

    mu = ev["mutation"]
    valid = mu["killed"] + mu["survived"]
    strict = mu.get("score_without_timeouts", mu["score"])
    timeouts = mu.get("timeouts_counted_as_killed", 0)
    sem_killed = mu["semantic_killed"] - mu.get("semantic_killed_by_timeout", 0)
    ok = (valid >= th["min_valid_mutants"] and strict is not None and strict >= th["min_mutation_score"]
          and sem_killed == mu["semantic_valid"])
    add("detects-defects", ok,
        f"score {mu['score']} over {valid} valid mutants ({mu['killed']} killed, {mu['survived']} survived, "
        f"{mu['invalid']} invalid, {mu['equivalent']} equivalent; {timeouts} killed only by timeout, gate score {strict}); "
        f"semantic defects killed {sem_killed}/{mu['semantic_valid']} without timeouts",
        f"mutation score ≥ {th['min_mutation_score']} over ≥ {th['min_valid_mutants']} valid mutants and every valid "
        "hand-written semantic defect is detected, counting mutants killed only by a timeout as survivors")

    failed = [c["id"] for c in checks if not c["passed"]]
    return {"verdict": "accepted" if not failed else "rejected", "failed_checks": failed, "checks": checks, "thresholds": th}

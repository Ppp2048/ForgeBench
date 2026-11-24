"""Feedback loop: what each task's results say about the task itself.

Flags (each with evidence; several can apply):

  invalid               a baseline with a known outcome contradicted it (oracle failed, nop passed)
  needs-stronger-tests  an agent expected to fail passed: a recorded mutant or other known-wrong change got
                        reward 1 (the tests cannot tell it from the reference), or the nop baseline passed
  too-easy              calibration interval lower bound >= feedback.too_easy (enough samples)
  too-hard              calibration interval upper bound <= feedback.too_hard (enough samples)
  non-distinguishing    >= 2 calibration agents and best - worst success rate < feedback.min_spread
  ambiguous             >= feedback.ambiguous_min_agents agents fail on the same single feature test while
                        passing everything else: that requirement may be under-specified in the instruction
  flaky                 an agent marked deterministic got different results on repeated attempts
  infrastructure        at least one trial lost to infrastructure (count and share)

Each flag names the action ForgeBench should take (regenerate tests, review spec, recalibrate, ...).
"""

from __future__ import annotations

from collections import defaultdict

ACTIONS = {
    "invalid": "quarantine the task; re-run Harbor validation (oracle 1, nop 0) before using it",
    "needs-stronger-tests": "add tests that kill the passing change; re-run the ForgeBench mutation gate",
    "too-easy": "raise difficulty (compose features, remove hints) or move to a warm-up split",
    "too-hard": "check the instruction against the tests; split the feature or add interface detail",
    "non-distinguishing": "keep only if it anchors a band; otherwise replace with a task that separates agents",
    "ambiguous": "review the requirement behind the named test and state it in the instruction",
    "flaky": "find the nondeterminism (verifier, services, ordering) before trusting any result on this task",
    "infrastructure": "investigate environment stability; infrastructure trials are excluded from rates",
}


def analyse(trials: list[dict], calibration: dict[str, dict], population: list[str], agents: dict[str, dict],
            thresholds: dict, min_samples: int) -> dict[str, list[dict]]:
    """task -> list of flags {flag, evidence, action}."""
    by_task: dict[str, list[dict]] = defaultdict(list)
    for t in trials:
        by_task[t["task_name"]].append(t)
    out: dict[str, list[dict]] = {}
    for task, rows in sorted(by_task.items()):
        flags: list[dict] = []

        def add(flag: str, evidence: str) -> None:
            flags.append({"flag": flag, "evidence": evidence, "action": ACTIONS[flag]})

        valid = [t for t in rows if t["outcome"] in ("pass", "fail")]
        # baselines and expected-failure controls; one flag per (agent, injected change), listing its trials
        weak: dict[tuple[str, str], list[str]] = {}
        for t in valid:
            a = agents.get(t["agent_id"], {})
            exp = a.get("expect")
            if a.get("role") == "baseline" and exp == "pass" and t["outcome"] == "fail":
                add("invalid", f"{t['agent_id']} (expected to pass) failed: {t['reason']}")
            if exp == "fail" and t["outcome"] == "pass":
                ctrl = t.get("control") or {}
                if ctrl.get("control") == "mutant" and not ctrl.get("mutant"):
                    continue                                    # nothing was injected
                what = ""
                if ctrl.get("mutant"):
                    m = ctrl["mutant"]
                    what = f" with mutant {m.get('operator')} '{m.get('description')}' at {m.get('path')}:{m.get('line')}"
                if a.get("role") == "baseline":
                    add("invalid", f"{t['agent_id']} (expected to fail) passed")
                weak.setdefault((t["agent_id"], what), []).append(t["trial_name"])
        for (agent_id, what), names in weak.items():
            add("needs-stronger-tests", f"{agent_id} passed{what} "
                                        f"({len(names)} trial{'s' if len(names) > 1 else ''}: {', '.join(names)})")
        cal = calibration.get(task) or {}
        if cal.get("ci") and cal["n"] >= min_samples:
            lo, hi = cal["ci"]
            if lo >= thresholds["too_easy"]:
                add("too-easy", f"population success {cal['rate']} (CI {lo}-{hi}, n={cal['n']})")
            if hi <= thresholds["too_hard"]:
                add("too-hard", f"population success {cal['rate']} (CI {lo}-{hi}, n={cal['n']})")
        per = cal.get("per_agent") or {}
        if len(per) >= 2:
            rates = [v["rate"] for v in per.values()]
            spread = max(rates) - min(rates)
            if spread < thresholds["min_spread"]:
                note = "" if cal.get("n", 0) >= min_samples else f" (only {cal.get('n')} trials: provisional)"
                add("non-distinguishing", f"success rates {per and {k: v['rate'] for k, v in per.items()}}, "
                                          f"spread {round(spread, 3)} < {thresholds['min_spread']}{note}")
        # ambiguous: the same single feature test is the only failure for several agents
        single = defaultdict(set)
        for t in valid:
            if t["outcome"] != "fail" or agents.get(t["agent_id"], {}).get("expect") == "fail":
                continue
            ft = [f["test"] for f in t.get("failing_tests") or [] if f["kind"] == "feature"]
            if len(ft) == 1 and not t.get("regression_failed"):
                single[ft[0]].add(t["agent_id"])
        for test, who in sorted(single.items()):
            if len(who) >= thresholds["ambiguous_min_agents"]:
                add("ambiguous", f"only '{test}' failed for agents {sorted(who)}")
        # flaky deterministic agents
        det = defaultdict(set)
        for t in valid:
            if agents.get(t["agent_id"], {}).get("deterministic"):
                det[t["agent_id"]].add(t["outcome"])
        for a, outs in det.items():
            if len(outs) > 1:
                add("flaky", f"deterministic agent {a} both passed and failed")
        infra = [t for t in rows if t["outcome"] == "infrastructure"]
        if infra:
            types = sorted({t.get("exception_type") or "verifier" for t in infra})
            add("infrastructure", f"{len(infra)}/{len(rows)} trials: {types}")
        out[task] = flags
    return out

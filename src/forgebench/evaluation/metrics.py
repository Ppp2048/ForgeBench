"""Metrics over stored trials.

Success rates count only trials with a valid reward (outcome pass/fail); infrastructure failures are reported
next to them, never as agent failures. Every rate comes with its Wilson interval.

  success        k/n per slice (overall, agent, agent x difficulty / language / category / task)
  pass@k         unbiased estimator per (agent, task) from n attempts with c successes, averaged over tasks
  regression     share of graded trials (tests ran) in which at least one regression test failed
  time           agent execution and whole-trial seconds (median, mean), for all and for successful trials
  tokens / cost  sums and means where the agent reports them (None for agents that do not)
  variance       repeated attempts: per (agent, task) Bernoulli variance, share of inconsistent tasks, and the
                 standard deviation of the overall score across attempt rounds (attempt 1, attempt 2, ...)
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict

from .calibration import wilson


def _valid(rows):
    return [t for t in rows if t["outcome"] in ("pass", "fail")]


def rate(rows: list[dict], confidence: float = 0.95) -> dict:
    v = _valid(rows)
    n, k = len(v), sum(t["outcome"] == "pass" for t in v)
    lo, hi = wilson(k, n, confidence)
    return {"n": n, "k": k, "rate": round(k / n, 4) if n else None, "ci": [round(lo, 4), round(hi, 4)],
            "infrastructure": sum(t["outcome"] == "infrastructure" for t in rows), "trials": len(rows)}


def pass_at_k(n: int, c: int, k: int) -> float:
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def _stats(xs: list[float]) -> dict:
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0, "median": None, "mean": None}
    return {"n": len(xs), "median": round(statistics.median(xs), 1), "mean": round(statistics.fmean(xs), 1)}


def _sum(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) if xs else None


def agent_summary(rows: list[dict], confidence: float = 0.95) -> dict:
    v = _valid(rows)
    by_task = defaultdict(list)
    for t in v:
        by_task[t["task_name"]].append(t)
    # pass@k: k up to the smallest number of attempts over this agent's tasks
    kmax = min((len(x) for x in by_task.values()), default=0)
    pak = {}
    for k in sorted({1, kmax} - {0}):
        vals = [pass_at_k(len(x), sum(t["outcome"] == "pass" for t in x), k) for x in by_task.values()]
        pak[f"pass@{k}"] = round(statistics.fmean(vals), 4) if vals else None
    graded = [t for t in v if t.get("tests_reported")]
    reg = sum(bool(t["regression_failed"]) for t in graded)
    return {
        "success": rate(rows, confidence),
        "tasks": len(by_task),
        "tasks_solved_any": sum(any(t["outcome"] == "pass" for t in x) for x in by_task.values()),
        **pak,
        "regression_failure_rate": {"n": len(graded), "k": reg, "rate": round(reg / len(graded), 4) if graded else None},
        "agent_sec": _stats([t["agent_sec"] for t in v]),
        "trial_sec": _stats([t["total_sec"] for t in v]),
        "agent_sec_successful": _stats([t["agent_sec"] for t in v if t["outcome"] == "pass"]),
        "tokens": {"input": _sum([t["n_input_tokens"] for t in rows]), "output": _sum([t["n_output_tokens"] for t in rows]),
                   "cache": _sum([t["n_cache_tokens"] for t in rows])},
        "cost_usd": _sum([t["cost_usd"] for t in rows]),
        "variance": variance(v),
    }


def variance(v: list[dict]) -> dict:
    by_task = defaultdict(list)
    for t in v:
        by_task[t["task_name"]].append(t["outcome"] == "pass")
    repeated = {k: x for k, x in by_task.items() if len(x) >= 2}
    if not repeated:
        return {"repeated_tasks": 0}
    per = {k: statistics.fmean(x) * (1 - statistics.fmean(x)) for k, x in repeated.items()}
    rounds = defaultdict(list)            # attempt number -> outcomes across tasks
    for t in v:
        if t["task_name"] in repeated and t.get("attempt"):
            rounds[t["attempt"]].append(t["outcome"] == "pass")
    scores = [statistics.fmean(x) for a, x in sorted(rounds.items()) if len(x) == len(repeated)]
    return {"repeated_tasks": len(repeated),
            "inconsistent_tasks": sum(0 < statistics.fmean(x) < 1 for x in repeated.values()),
            "mean_bernoulli_variance": round(statistics.fmean(per.values()), 4),
            "round_scores": [round(s, 4) for s in scores],
            "round_score_sd": round(statistics.stdev(scores), 4) if len(scores) >= 2 else None}


def breakdown(rows: list[dict], key, confidence: float = 0.95) -> dict:
    """agent -> slice value -> rate."""
    out: dict = defaultdict(dict)
    groups = defaultdict(list)
    for t in rows:
        groups[(t["agent_id"], key(t))].append(t)
    for (a, s), g in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        out[a][s if s is not None else "unknown"] = rate(g, confidence)
    return dict(out)


def failure_table(rows: list[dict]) -> dict:
    """agent -> category -> count (failed trials), plus infrastructure."""
    out: dict = defaultdict(lambda: defaultdict(int))
    for t in rows:
        if t["outcome"] == "fail":
            out[t["agent_id"]][t["category"]] += 1
            for a in t.get("annotations") or []:
                out[t["agent_id"]][f"annotated:{a['category']}"] += 1
        elif t["outcome"] == "infrastructure":
            out[t["agent_id"]]["infrastructure"] += 1
    return {a: dict(c) for a, c in out.items()}


def compare(rows: list[dict], a: str, b: str) -> dict:
    """Paired per-task comparison of two agents (task success rate a vs b)."""
    ta, tb = defaultdict(list), defaultdict(list)
    for t in _valid(rows):
        if t["agent_id"] == a:
            ta[t["task_name"]].append(t["outcome"] == "pass")
        elif t["agent_id"] == b:
            tb[t["task_name"]].append(t["outcome"] == "pass")
    common = sorted(set(ta) & set(tb))
    wins = sum(statistics.fmean(ta[x]) > statistics.fmean(tb[x]) for x in common)
    losses = sum(statistics.fmean(ta[x]) < statistics.fmean(tb[x]) for x in common)
    # sign test on tasks with a difference (exact two-sided binomial)
    m = wins + losses
    p = min(1.0, 2 * sum(math.comb(m, i) for i in range(0, min(wins, losses) + 1)) / 2 ** m) if m else 1.0
    return {"a": a, "b": b, "tasks": len(common), "a_better": wins, "b_better": losses,
            "ties": len(common) - m, "sign_test_p": round(p, 4)}

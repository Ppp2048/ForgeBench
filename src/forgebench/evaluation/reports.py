"""Reports from the results database: Markdown for people, one JSON with everything for tools.

  index.md         what was run (experiments, provenance) and links
  leaderboard.md   agents ranked by success rate with intervals, pass@k, regression rate, time, tokens, cost
  comparison.md    task x agent success matrix and paired sign tests between agents
  difficulty.md    calibration per task (band, interval, status) and the band distribution
  languages.md     success by language          categories.md   success by task category (feature pattern)
  failures.md      failure categories per agent, infrastructure separately, most-failed tests, failed trials
  feedback.md      task-quality flags with evidence and actions
  report.json      all of the above
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from . import EVALUATION_VERSION, store
from .calibration import calibrate
from .config import DEFAULT_BANDS, DEFAULT_FEEDBACK
from .failures import CATEGORIES
from .feedback import analyse
from .metrics import agent_summary, breakdown, compare, failure_table


def _pct(r: dict | None) -> str:
    if not r or r.get("rate") is None:
        return "–"
    lo, hi = r["ci"]
    return f"{r['rate'] * 100:.0f}% ({r['k']}/{r['n']}; {lo * 100:.0f}–{hi * 100:.0f})"


def _num(x, nd=1) -> str:
    return "–" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def build(db, experiments: list[str] | None = None, settings: dict | None = None) -> dict:
    """Compute every report section. `settings` overrides the experiment's calibration/feedback settings."""
    exps = [dict(r) for r in db.execute("SELECT * FROM experiments ORDER BY started_at")]
    if experiments:
        exps = [e for e in exps if e["experiment_id"] in experiments]
    if not exps:
        raise ValueError("no experiment in the database matches")
    ids = [e["experiment_id"] for e in exps]
    cfg = json.loads(exps[-1]["config_json"] or "{}")
    cal_cfg = {**(cfg.get("calibration") or {}), **((settings or {}).get("calibration") or {})}
    fb_cfg = {**DEFAULT_FEEDBACK, **(cfg.get("feedback") or {}), **((settings or {}).get("feedback") or {})}
    bands = cal_cfg.get("bands") or DEFAULT_BANDS
    conf = float(cal_cfg.get("confidence", 0.95))
    min_n = int(cal_cfg.get("min_samples", 10))
    trials = store.trials(db, ids)
    agents = {}
    for r in db.execute(f"SELECT * FROM agents WHERE experiment_id IN ({','.join('?' * len(ids))})", ids):
        agents[r["agent_id"]] = dict(r)
    population = cal_cfg.get("agents") or [a for a, v in agents.items() if v["role"] == "candidate"] \
        or [a for a, v in agents.items() if v["role"] == "control"]
    calib = calibrate(trials, population, bands, conf, min_n)
    difficulty = {t: c["band"] for t, c in calib.items()}
    by_agent = defaultdict(list)
    for t in trials:
        by_agent[t["agent_id"]].append(t)
    summaries = {a: agent_summary(rows, conf) for a, rows in sorted(by_agent.items())}
    pairs = [compare(trials, a, b) for a, b in combinations(sorted(by_agent), 2)]
    flags = analyse(trials, calib, population, agents, fb_cfg, min_n)
    tests = Counter()
    for t in trials:
        if t["outcome"] == "fail" and agents.get(t["agent_id"], {}).get("role") != "baseline":
            for f in t["failing_tests"]:
                tests[(t["task_name"], f["kind"], f["test"])] += 1
    return {
        "evaluation_version": EVALUATION_VERSION,
        "experiments": [{**e, "config_json": None, "provenance": json.loads(e["provenance_json"] or "{}"),
                         "provenance_json": None} for e in exps],
        "settings": {"population": population, "bands": bands, "confidence": conf, "min_samples": min_n,
                     "feedback": fb_cfg},
        "agents": agents,
        "tasks": {r["task_name"]: dict(r) for r in db.execute("SELECT * FROM tasks")
                  if any(t["task_name"] == r["task_name"] for t in trials)},
        "leaderboard": summaries,
        "by_difficulty": breakdown(trials, lambda t: difficulty.get(t["task_name"]), conf),
        "by_language": breakdown(trials, lambda t: t.get("language"), conf),
        "by_category": breakdown(trials, lambda t: t.get("task_category"), conf),
        "by_task": breakdown(trials, lambda t: t["task_name"], conf),
        "comparisons": pairs,
        "calibration": calib,
        "failures": failure_table(trials),
        "top_failing_tests": [{"task": k[0], "kind": k[1], "test": k[2], "failures": n}
                              for k, n in tests.most_common(25)],
        "failed_trials": [{k: t[k] for k in ("trial_id", "trial_name", "agent_id", "task_name", "attempt",
                                              "outcome", "category", "reason", "exception_type",
                                              "feature_passed", "feature_total", "regression_passed",
                                              "regression_total", "trial_dir")}
                          for t in trials if t["outcome"] != "pass"],
        "feedback": flags,
        "n_trials": len(trials),
    }


def write(rep: dict, out: Path) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    agents = rep["agents"]
    roles = {a: v["role"] for a, v in agents.items()}
    lb = rep["leaderboard"]
    order = sorted(lb, key=lambda a: (-(lb[a]["success"]["rate"] or 0), a))
    pak_keys = sorted({k for s in lb.values() for k in s if k.startswith("pass@")}, key=lambda k: int(k[5:]))
    note = ("Rates count trials with a valid reward; infrastructure failures are listed separately. "
            "Intervals: Wilson, {:.0%}.".format(rep["settings"]["confidence"]))

    exps = rep["experiments"]
    lines = ["# Evaluation report", "", f"Trials: {rep['n_trials']}. Evaluation engine {rep['evaluation_version']}.", ""]
    for e in exps:
        p = e["provenance"]
        fb, hb, dk = p.get("forgebench", {}), p.get("harbor", {}), p.get("docker", {})
        lines += [f"## Experiment `{e['experiment_id']}` ({e['status']})", "",
                  f"- {e.get('description') or ''}".rstrip(),
                  f"- started {e['started_at']}, finished {e.get('finished_at')}",
                  f"- ForgeBench commit `{fb.get('commit')}` (dirty: {fb.get('dirty')}), source sha256 "
                  f"`{(fb.get('source_sha256') or '')[:16]}…`, engine {fb.get('engine_version')}, evaluation "
                  f"{fb.get('evaluation_version')}",
                  f"- Harbor {hb.get('version')}; Docker {dk.get('server')}; host {p.get('host', {}).get('os')}",
                  f"- model calls: {p.get('model_calls')}", ""]
    lines += ["## Reports", ""] + [f"- [{n}]({n}.md)" for n in
                                   ("leaderboard", "comparison", "difficulty", "languages", "categories",
                                    "failures", "feedback")]
    files["index"] = "\n".join(lines)

    rows = []
    for i, a in enumerate(order, 1):
        s = lb[a]
        rows.append([i, f"`{a}`", roles.get(a), _pct(s["success"]), s["success"]["infrastructure"],
                     *[_num(s.get(k), 2) for k in pak_keys], f"{s['tasks_solved_any']}/{s['tasks']}",
                     _num(s["regression_failure_rate"]["rate"], 2), _num(s["agent_sec"]["median"]),
                     _num(s["trial_sec"]["median"]),
                     _num(s["tokens"]["input"]), _num(s["tokens"]["output"]), _num(s["cost_usd"], 4)])
    var_rows = [[f"`{a}`", lb[a]["variance"].get("repeated_tasks", 0), lb[a]["variance"].get("inconsistent_tasks", "–"),
                 lb[a]["variance"].get("mean_bernoulli_variance", "–"), lb[a]["variance"].get("round_scores", "–"),
                 lb[a]["variance"].get("round_score_sd", "–")] for a in order]
    files["leaderboard"] = "\n".join([
        "# Leaderboard", "", note, "",
        _table(["#", "agent", "role", "success (k/n; CI)", "infra", *pak_keys, "tasks solved", "regression rate",
                "agent s (median)", "trial s (median)", "input tokens", "output tokens", "cost USD"], rows), "",
        "Roles: `baseline` (oracle/nop, known outcome), `control` (scripted pipeline checks, not real agents), "
        "`candidate` (agents under evaluation).", "",
        "## Repeated-trial variance", "",
        _table(["agent", "tasks with repeats", "inconsistent tasks", "mean Bernoulli variance",
                "score per attempt round", "SD of round score"], var_rows)])

    tasks = sorted(rep["calibration"])
    bt = rep["by_task"]
    mat = [[f"`{t}`", *[_pct(bt.get(a, {}).get(t)) for a in order]] for t in tasks]
    pair_rows = [[f"`{c['a']}`", f"`{c['b']}`", c["tasks"], c["a_better"], c["b_better"], c["ties"], c["sign_test_p"]]
                 for c in rep["comparisons"]]
    files["comparison"] = "\n".join([
        "# Agent comparison", "", note, "", "## Task x agent", "",
        _table(["task", *[f"`{a}`" for a in order]], mat), "", "## Paired comparison (per task)", "",
        "Sign test over tasks where the two agents' success rates differ (two-sided, exact).", "",
        _table(["a", "b", "common tasks", "a better", "b better", "ties", "p"], pair_rows)])

    cal = rep["calibration"]
    st = rep["settings"]
    band_rows = [[b["name"], f"[{b['min']}, {b['max']})"] for b in sorted(st["bands"], key=lambda b: -b["min"])]
    crows = [[f"`{t}`", rep["tasks"].get(t, {}).get("language"), rep["tasks"].get(t, {}).get("category"),
              c["n"], _num(c["rate"], 2), c["ci"] and f"{c['ci'][0]:.2f}–{c['ci'][1]:.2f}", c["band"] or "–",
              c["status"], ", ".join(c.get("spanned") or []), c.get("samples_for_0_1", "–")] for t, c in sorted(cal.items())]
    dist = Counter((c["band"], c["status"]) for c in cal.values())
    drows = [[b["name"], *[dist.get((b["name"], s), 0) for s in ("confident", "provisional", "insufficient")]]
             for b in sorted(st["bands"], key=lambda b: -b["min"])]
    files["difficulty"] = "\n".join([
        "# Difficulty calibration", "",
        f"Population (agents whose trials calibrate difficulty): {', '.join(f'`{a}`' for a in st['population'])}. "
        f"Confidence {st['confidence']:.0%}; minimum sample {st['min_samples']} trials per task. A band is "
        "*confident* when the whole interval lies inside it, *provisional* when it crosses a boundary, "
        "*insufficient* below the minimum sample.", "", _table(["band", "success rate"], band_rows), "",
        "## Distribution", "", _table(["band", "confident", "provisional", "insufficient"], drows), "",
        "## Per task", "",
        _table(["task", "language", "category", "n", "rate", "CI", "band", "status", "bands in CI",
                "trials for ±0.10"], crows)])

    for key, title, sec in (("languages", "Results by language", "by_language"),
                            ("categories", "Results by task category", "by_category")):
        data = rep[sec]
        vals = sorted({v for a in data.values() for v in a})
        dd = rep["by_difficulty"]
        dvals = [b["name"] for b in sorted(st["bands"], key=lambda b: -b["min"])]
        body = ["# " + title, "", note, "", _table(["agent", *vals], [[f"`{a}`", *[_pct(data[a].get(v)) for v in vals]]
                                                                for a in order if a in data])]
        if key == "categories":
            body += ["", "## By calibrated difficulty", "",
                     _table(["agent", *dvals], [[f"`{a}`", *[_pct(dd.get(a, {}).get(v)) for v in dvals]]
                                                for a in order if a in dd])]
        files[key] = "\n".join(body)

    ft = rep["failures"]
    cats = [c for c in CATEGORIES if any(c in v for v in ft.values())] + ["infrastructure"]
    cats += sorted({k for v in ft.values() for k in v if k.startswith("annotated:")})
    frows = [[f"`{a}`", roles.get(a), *[ft.get(a, {}).get(c, 0) for c in cats]] for a in order]
    trows = [[f"`{x['task']}`", x["kind"], f"`{x['test']}`", x["failures"]] for x in rep["top_failing_tests"]]
    lrows = [[f"`{x['agent_id']}`", f"`{x['task_name']}`", x["attempt"], x["outcome"], x["category"] or "–",
              (x["reason"] or "").replace("|", "/")[:120]] for x in rep["failed_trials"]]
    files["failures"] = "\n".join([
        "# Failure analysis", "",
        "Agent failures and infrastructure failures are separated with Harbor's error policy (`reward_valid`). "
        "Categories: implementation (build or test run broke), missing-requirements (no feature test passed), "
        "edge-cases (some feature tests passed), regression (features done, existing behaviour broken), timeout, "
        "tool-use (agent error), environment (infrastructure). *Architecture* is only assigned by manual "
        "annotation (`forgebench eval annotate`).", "",
        _table(["agent", "role", *cats], frows), "",
        "## Most-failed required tests (excluding baselines)", "",
        _table(["task", "kind", "test", "failed trials"], trows) if trows else "None.", "",
        "## Unsuccessful trials", "", _table(["agent", "task", "attempt", "outcome", "category", "reason"], lrows)
        if lrows else "None."])

    fb = rep["feedback"]
    frows2 = [[f"`{t}`", f["flag"], f["evidence"].replace("|", "/")[:220], f["action"]] for t, fl in sorted(fb.items())
              for f in fl]
    clean = [t for t, fl in sorted(fb.items()) if not fl]
    files["feedback"] = "\n".join([
        "# Task feedback", "",
        "Flags derived from the results (thresholds: " + ", ".join(f"{k}={v}" for k, v in st["feedback"].items())
        + ").", "", _table(["task", "flag", "evidence", "action"], frows2) if frows2 else "No flags.", "",
        f"No flags: {', '.join(f'`{t}`' for t in clean) or 'none'}."])

    paths = []
    for name, text in files.items():
        p = out / f"{name}.md"
        p.write_text(text.rstrip() + "\n", encoding="utf-8")
        paths.append(p)
    pj = out / "report.json"
    pj.write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    return paths + [pj]

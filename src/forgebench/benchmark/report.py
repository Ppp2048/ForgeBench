"""Dataset and benchmark quality report (Phase 7).

Every number is computed from artefacts the pipeline wrote; nothing is entered by hand.

  features.json            (Phase 3)  candidates discovered per repository
  <packages>/*/task.json   (Phase 4)  verdict (accepted / rejected / declined), gate checks, decline reasons
  .../validation/report.json         reference and base runs, regressions, mutation, generation seconds
  <harbor jobs>/*/harbor-validation.json (Phase 5)  oracle 1 / nop 0 / negatives 0 in Harbor itself
  results.sqlite           (Phase 6)  agent trials

Definitions (also printed in the report):

  task validity rate        accepted / (accepted + rejected): of the tasks that reached the quality gate, the share
                            that passed every check. Declined candidates never produced a task and are counted apart.
  generation yield          accepted / attempted (attempted = accepted + rejected + declined)
  reference success rate    packages whose reference implementation passed every feature test and the full suite /
                            packages where the reference was run
  regression pass rate      existing tests still passing with the reference / existing tests passing on the base
  mutation score            killed / (killed + survived), per task; invalid and equivalent mutants excluded
  Harbor validity           exported tasks whose Harbor run gave oracle 1, nop 0 and every negative 0
  diversity                 distinct repositories, languages, patterns, families, entities; normalised Shannon
                            entropy of the pattern distribution (1 = perfectly even)
  agent success             valid-reward trials with reward 1 / valid-reward trials, per experiment and agent
  generation cost           model calls are not part of the pipeline (rule-based, LLM-free); cost is compute time
"""

from __future__ import annotations

import json
import math
import sqlite3
import statistics
from collections import Counter
from pathlib import Path


def _read(p: Path) -> dict | None:
    try:
        return json.loads(Path(p).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def _repo_of(task_id: str) -> str:
    return task_id.split("__", 1)[0]


def collect(features: list[Path], packages: list[Path], harbor_jobs: list[Path], eval_dbs: list[Path],
            experiments: list[str] | None = None) -> dict:
    # Phase 3 ------------------------------------------------------------------------------------------
    discovered = {}
    for f in features:
        d = _read(f) or {}
        cands = (d.get("data") or {}).get("candidates", [])
        repo = Path(f).parent.name
        discovered[repo] = {"candidates": len(cands),
                            "selected": sum(c.get("status") == "selected" for c in cands),
                            "reserve": sum(c.get("status") == "reserve" for c in cands),
                            "commit": d.get("commit")}
    # Phase 4 ------------------------------------------------------------------------------------------
    tasks = []
    for root in packages:
        for tj in sorted(Path(root).glob("*/task.json")):
            doc = _read(tj) or {}
            rep = _read(tj.parent / "validation" / "report.json") or {}
            ev = rep.get("evidence") or {}
            env = _read(tj.parent / "environment" / "environment.json") or {}
            prof = env.get("profile") or {}
            t = {"task_id": doc.get("task_id"), "repo": _repo_of(doc.get("task_id", "")), "verdict": doc.get("verdict"),
                 "pattern": (doc.get("feature") or {}).get("pattern"), "family": (doc.get("feature") or {}).get("family"),
                 "entity": (doc.get("feature") or {}).get("entity"), "language": prof.get("language"),
                 "commit": (doc.get("repository") or {}).get("commit"),
                 "failed_checks": doc.get("failed_checks") or [],
                 "declined": doc.get("declined") or [], "seconds": rep.get("seconds"), "dir": str(tj.parent)}
            if doc.get("verdict") in ("accepted", "rejected"):
                ref, base, mut = ev.get("reference") or {}, ev.get("base") or {}, ev.get("mutation") or {}
                checks = {c["id"]: c["passed"] for c in (doc.get("validation") or {}).get("checks", [])}
                bp = (base.get("summary") or {}).get("passed")
                t.update(reference_ok=checks.get("reference-passes"), base_passed=bp,
                         regressions=len(ref.get("regressions") or []), reference_total=(ref.get("summary") or {}).get("total"),
                         mutation_score=mut.get("score"), mutation_killed=mut.get("killed"), mutation_survived=mut.get("survived"),
                         semantic_valid=mut.get("semantic_valid"), semantic_killed=mut.get("semantic_killed"),
                         f2p=len((ev.get("fail_to_pass") or {}).get("fail_to_pass") or []),
                         flaky=len((ev.get("flakiness") or {}).get("flaky") or []),
                         reproducible=bool((ev.get("reproducibility") or {}).get("head_matches")
                                           and (ev.get("reproducibility") or {}).get("patches_apply")
                                           and (ev.get("reproducibility") or {}).get("tree_stable", True)))
            tasks.append(t)
    # Phase 5 ------------------------------------------------------------------------------------------
    harbor = {}
    for root in harbor_jobs:
        for hv in sorted(Path(root).glob("*/harbor-validation.json")):
            d = _read(hv) or {}
            harbor[d.get("task") or hv.parent.name] = {
                "valid": d.get("valid"), "oracle": (d.get("oracle") or {}).get("reward"),
                "nop": (d.get("nop") or {}).get("reward"),
                "negatives": [n.get("reward") for n in d.get("negatives") or []],
                "oracle_seconds": (d.get("oracle") or {}).get("seconds"), "source": str(hv)}
    # Phase 6 ------------------------------------------------------------------------------------------
    agents = []
    for db_path in eval_dbs:
        db = sqlite3.connect(str(db_path))
        q = ("SELECT t.experiment_id, t.agent_id, a.role, COUNT(*) n, SUM(t.reward_valid=1) valid, "
             "SUM(t.reward_valid=1 AND t.reward>=1) passed, SUM(t.outcome='infrastructure') infra "
             "FROM trials t LEFT JOIN agents a ON a.experiment_id=t.experiment_id AND a.agent_id=t.agent_id")
        args: list = []
        if experiments:
            q += f" WHERE t.experiment_id IN ({','.join('?' * len(experiments))})"
            args = list(experiments)
        for r in db.execute(q + " GROUP BY t.experiment_id, t.agent_id ORDER BY t.experiment_id, t.agent_id", args):
            agents.append({"experiment": r[0], "agent": r[1], "role": r[2], "trials": r[3], "valid": r[4] or 0,
                           "passed": r[5] or 0, "infrastructure": r[6] or 0,
                           "success_rate": round((r[5] or 0) / r[4], 4) if r[4] else None, "db": str(db_path)})
        db.close()
    return {"discovered": discovered, "tasks": tasks, "harbor": harbor, "agents": agents}


def _rate(k: int, n: int) -> dict:
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None}


def _entropy(c: Counter) -> float | None:
    n = sum(c.values())
    if n == 0 or len(c) < 2:
        return None if n == 0 else 0.0
    h = -sum(v / n * math.log(v / n) for v in c.values())
    return round(h / math.log(len(c)), 4)


def summarise(data: dict) -> dict:
    tasks = data["tasks"]
    acc = [t for t in tasks if t["verdict"] == "accepted"]
    rej = [t for t in tasks if t["verdict"] == "rejected"]
    dec = [t for t in tasks if t["verdict"] == "declined"]
    gated = acc + rej
    ran = [t for t in gated if t.get("reference_ok") is not None]
    base = sum(t["base_passed"] or 0 for t in gated)
    regr = sum(t["regressions"] for t in gated)
    scores = [t["mutation_score"] for t in acc if t.get("mutation_score") is not None]
    secs = [t["seconds"] for t in gated if t.get("seconds")]
    exported = [k for k in data["harbor"]]
    hvalid = [k for k, v in data["harbor"].items() if v["valid"]]
    langs = Counter(t["language"] for t in acc if t["language"])
    pats = Counter(t["pattern"] for t in acc)
    per_repo = {}
    for repo in sorted({t["repo"] for t in tasks} | set(data["discovered"])):
        ts = [t for t in tasks if t["repo"] == repo]
        per_repo[repo] = {
            "discovered": data["discovered"].get(repo, {}).get("candidates"),
            "attempted": len(ts), "accepted": sum(t["verdict"] == "accepted" for t in ts),
            "rejected": sum(t["verdict"] == "rejected" for t in ts), "declined": sum(t["verdict"] == "declined" for t in ts),
            "harbor_valid": sum(1 for t in ts if data["harbor"].get(t["task_id"], {}).get("valid")),
            "languages": sorted({t["language"] for t in ts if t["language"]}),
        }
    return {
        "funnel": {"discovered": sum(v["candidates"] for v in data["discovered"].values()),
                   "attempted": len(tasks), "declined": len(dec), "rejected": len(rej), "accepted": len(acc),
                   "exported": len(exported), "harbor_valid": len(hvalid)},
        "task_validity_rate": _rate(len(acc), len(gated)),
        "generation_yield": _rate(len(acc), len(tasks)),
        "reference_success_rate": _rate(sum(1 for t in ran if t["reference_ok"]), len(ran)),
        "regression_pass_rate": _rate(base - regr, base),
        "mutation_score": {"mean": round(statistics.mean(scores), 4) if scores else None,
                           "min": min(scores) if scores else None, "max": max(scores) if scores else None,
                           "semantic_killed": sum(t.get("semantic_killed") or 0 for t in acc),
                           "semantic_valid": sum(t.get("semantic_valid") or 0 for t in acc)},
        "harbor_validity": _rate(len(hvalid), len(exported)),
        "reproducible_start": _rate(sum(1 for t in gated if t.get("reproducible")), len(gated)),
        "flaky_feature_tests": sum(t.get("flaky") or 0 for t in gated),
        "diversity": {"repositories": len({t["repo"] for t in acc}), "languages": dict(langs),
                      "patterns": dict(pats), "families": len({t["family"] for t in acc}),
                      "entities": len({(t["repo"], t["entity"]) for t in acc}),
                      "pattern_evenness": _entropy(pats)},
        "generation_seconds": {"n": len(secs), "median": round(statistics.median(secs), 1) if secs else None,
                               "mean": round(statistics.mean(secs), 1) if secs else None,
                               "total": round(sum(secs), 1) if secs else None},
        "generation_cost_usd": 0.0,
        "generation_cost_basis": "no model calls anywhere in the pipeline (rule-based generation, scripted agents); compute only, on a laptop",
        "decline_reasons": Counter(d["reason"] for t in dec for d in t["declined"][-1:]).most_common(),
        "rejection_checks": Counter(c for t in rej for c in t["failed_checks"]).most_common(),
        "per_repository": per_repo,
        "agents": data["agents"],
    }


def render(data: dict, s: dict) -> str:
    f = s["funnel"]
    pct = lambda r: "–" if r["rate"] is None else f"{r['rate'] * 100:.1f}% ({r['k']}/{r['n']})"  # noqa: E731
    L = ["# ForgeBench dataset and benchmark report", "",
         "Computed by `forgebench bench report` from the pipeline's own artefacts (features.json, task packages, "
         "Harbor validation summaries, the evaluation database). Definitions are in the module docstring of "
         "`forgebench.benchmark.report`.", "",
         "## Funnel", "",
         "| discovered candidates | attempted | declined | rejected by the gate | accepted | exported to Harbor | Harbor-valid |",
         "|---|---|---|---|---|---|---|",
         f"| {f['discovered']} | {f['attempted']} | {f['declined']} | {f['rejected']} | {f['accepted']} | {f['exported']} | {f['harbor_valid']} |",
         "", "## Quality", "", "| metric | value |", "|---|---|",
         f"| task validity rate (accepted / gated) | {pct(s['task_validity_rate'])} |",
         f"| generation yield (accepted / attempted) | {pct(s['generation_yield'])} |",
         f"| reference implementation success rate | {pct(s['reference_success_rate'])} |",
         f"| regression pass rate (existing tests kept green) | {pct(s['regression_pass_rate'])} |",
         f"| mutation score (accepted tasks) | mean {s['mutation_score']['mean']}, min {s['mutation_score']['min']}, "
         f"max {s['mutation_score']['max']}; semantic defects killed {s['mutation_score']['semantic_killed']}/"
         f"{s['mutation_score']['semantic_valid']} |",
         f"| Harbor validity (oracle 1, nop 0, negatives 0) | {pct(s['harbor_validity'])} |",
         f"| reproducible start (pinned commit, clean clone, patches apply) | {pct(s['reproducible_start'])} |",
         f"| flaky feature tests (reruns) | {s['flaky_feature_tests']} |",
         f"| generation time per gated task | median {s['generation_seconds']['median']} s, mean "
         f"{s['generation_seconds']['mean']} s, total {s['generation_seconds']['total']} s |",
         f"| generation cost | ${s['generation_cost_usd']:.2f} ({s['generation_cost_basis']}) |",
         "", "## Diversity", "",
         f"- repositories with accepted tasks: {s['diversity']['repositories']}; languages: "
         + ", ".join(f"{k} {v}" for k, v in sorted(s["diversity"]["languages"].items())),
         "- patterns: " + ", ".join(f"{k} {v}" for k, v in sorted(s["diversity"]["patterns"].items()))
         + f"; pattern evenness {s['diversity']['pattern_evenness']}",
         f"- feature families: {s['diversity']['families']}; distinct entities: {s['diversity']['entities']}",
         "", "## Per repository", "",
         "| repository | discovered | attempted | accepted | rejected | declined | Harbor-valid | languages |",
         "|---|---|---|---|---|---|---|---|"]
    for repo, v in s["per_repository"].items():
        L.append(f"| {repo} | {v['discovered'] if v['discovered'] is not None else '–'} | {v['attempted']} | {v['accepted']} | "
                 f"{v['rejected']} | {v['declined']} | {v['harbor_valid']} | {', '.join(v['languages']) or '–'} |")
    L += ["", "## Tasks", "", "| task | verdict | F2P | reference | regressions | mutation score | Harbor | generation s |",
          "|---|---|---|---|---|---|---|---|"]
    for t in data["tasks"]:
        h = data["harbor"].get(t["task_id"])
        hv = "–" if not h else ("valid" if h["valid"] else f"invalid (oracle {h['oracle']}, nop {h['nop']})")
        if t["verdict"] == "declined":
            L.append(f"| `{t['task_id']}` | declined: {t['declined'][-1]['reason'] if t['declined'] else '?'} | – | – | – | – | – | – |")
        else:
            L.append(f"| `{t['task_id']}` | {t['verdict']}{' (' + ', '.join(t['failed_checks']) + ')' if t['failed_checks'] else ''} | "
                     f"{t.get('f2p')} | {'pass' if t.get('reference_ok') else 'fail'} | {t.get('regressions')} | "
                     f"{t.get('mutation_score')} | {hv} | {t.get('seconds')} |")
    if s["agents"]:
        L += ["", "## Agent success (valid-reward trials)", "",
              "| experiment | agent | role | success | infrastructure |", "|---|---|---|---|---|"]
        for a in s["agents"]:
            rate = "–" if a["success_rate"] is None else f"{a['success_rate'] * 100:.1f}% ({a['passed']}/{a['valid']})"
            L.append(f"| {a['experiment']} | `{a['agent']}` | {a['role']} | {rate} | {a['infrastructure']} |")
        L += ["", "Agents with role `baseline` or `control` are scripted (oracle, nop, mutants, coin flip, crash, stall): "
                  "their rates check the pipeline and are not measurements of AI agents."]
    return "\n".join(L) + "\n"


def write(out: Path, data: dict, s: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps({"summary": s, "data": data}, indent=1, default=str), encoding="utf-8")
    (out / "report.md").write_text(render(data, s), encoding="utf-8")

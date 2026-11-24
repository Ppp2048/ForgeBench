"""Phase 7: dataset report arithmetic on synthetic artefacts (no Docker, no git)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from forgebench.benchmark.report import collect, render, summarise


def _w(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj), encoding="utf-8")


def _pkg(root: Path, tid: str, verdict: str, *, lang="python", pattern="crud-gap", score=1.0, base=10, regr=0,
         ref_ok=True, failed=(), seconds=100.0, declined=None):
    d = root / tid
    doc = {"task_id": tid, "verdict": verdict, "feature": {"pattern": pattern, "family": f"f:{pattern}", "entity": "E"},
           "repository": {"commit": "c" * 40}, "failed_checks": list(failed)}
    if declined:
        doc["declined"] = [{"adapter": "x", "reason": declined}]
    else:
        doc["validation"] = {"checks": [{"id": "reference-passes", "passed": ref_ok}]}
        _w(d / "environment" / "environment.json", {"profile": {"language": lang}})
        _w(d / "validation" / "report.json", {"seconds": seconds, "evidence": {
            "base": {"summary": {"passed": base}}, "reference": {"regressions": ["t"] * regr, "summary": {"total": base + 3}},
            "mutation": {"score": score, "killed": 8, "survived": 0, "semantic_valid": 3, "semantic_killed": 3},
            "fail_to_pass": {"fail_to_pass": ["a", "b", "c"]}, "flakiness": {"flaky": []},
            "reproducibility": {"head_matches": True, "patches_apply": True, "tree_stable": True}}})
    _w(d / "task.json", doc)


def test_report_counts_declines_rejections_and_harbor_validity(tmp_path):
    pk = tmp_path / "packages"
    _pkg(pk, "repo1__F-1__crud-gap", "accepted", score=1.0, seconds=100)
    _pkg(pk, "repo1__F-2__csv-export", "accepted", pattern="csv-export", score=0.8, seconds=300, lang="java")
    _pkg(pk, "repo1__F-3__list-filter", "rejected", pattern="list-filter", ref_ok=False, regr=2,
         failed=["reference-passes", "no-regressions"], seconds=200)
    _pkg(pk, "repo2__F-4__uniqueness-rule", "declined", declined="no generator for pattern 'uniqueness-rule'")
    _w(tmp_path / "jobs" / "repo1__F-1__crud-gap" / "harbor-validation.json",
       {"task": "repo1__F-1__crud-gap", "valid": True, "oracle": {"reward": 1.0}, "nop": {"reward": 0.0}})
    _w(tmp_path / "jobs" / "repo1__F-2__csv-export" / "harbor-validation.json",
       {"task": "repo1__F-2__csv-export", "valid": False, "oracle": {"reward": 0.0}, "nop": {"reward": 0.0}})
    _w(tmp_path / "repo1" / "features.json", {"commit": "c", "data": {"candidates": [{"status": "selected"}] * 5}})
    db = sqlite3.connect(str(tmp_path / "r.sqlite"))
    db.executescript("CREATE TABLE trials (experiment_id, agent_id, reward, reward_valid, outcome);"
                     "CREATE TABLE agents (experiment_id, agent_id, role);"
                     "INSERT INTO agents VALUES ('e','oracle','baseline');"
                     "INSERT INTO trials VALUES ('e','oracle',1,1,'pass'),('e','oracle',1,1,'pass'),"
                     "('e','oracle',NULL,0,'infrastructure');")
    db.commit()
    db.close()
    data = collect([tmp_path / "repo1" / "features.json"], [pk], [tmp_path / "jobs"], [tmp_path / "r.sqlite"])
    s = summarise(data)
    assert s["funnel"] == {"discovered": 5, "attempted": 4, "declined": 1, "rejected": 1, "accepted": 2,
                           "exported": 2, "harbor_valid": 1}
    assert s["task_validity_rate"] == {"k": 2, "n": 3, "rate": 0.6667}          # declines are not gated
    assert s["generation_yield"] == {"k": 2, "n": 4, "rate": 0.5}
    assert s["reference_success_rate"]["k"] == 2 and s["reference_success_rate"]["n"] == 3
    assert s["regression_pass_rate"] == {"k": 28, "n": 30, "rate": 0.9333}
    assert s["mutation_score"]["mean"] == 0.9 and s["mutation_score"]["min"] == 0.8   # accepted tasks only
    assert s["harbor_validity"] == {"k": 1, "n": 2, "rate": 0.5}
    assert s["diversity"]["languages"] == {"python": 1, "java": 1} and s["diversity"]["pattern_evenness"] == 1.0
    assert s["generation_seconds"]["median"] == 200.0 and s["generation_cost_usd"] == 0.0
    assert s["decline_reasons"] == [("no generator for pattern 'uniqueness-rule'", 1)]
    assert dict(s["rejection_checks"]) == {"reference-passes": 1, "no-regressions": 1}
    assert s["agents"] == [{"experiment": "e", "agent": "oracle", "role": "baseline", "trials": 3, "valid": 2, "passed": 2,
                            "infrastructure": 1, "success_rate": 1.0, "db": str(tmp_path / "r.sqlite")}]
    md = render(data, s)
    assert "| 5 | 4 | 1 | 1 | 2 | 2 | 1 |" in md and "declined: no generator" in md

"""ForgeBench grader (Python stacks): JUnit XML -> reward.

usage: python evaluate.py <expected.tsv> <junit dir> <verifier log dir>

expected.tsv has one line per required test: "<kind>\t<test id>", kind = feature | regression, test id =
"<classname>::<name>" exactly as JUnit reports it. Reward is 1 when every required test passed, else 0.
"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def parse(junit_dir: Path) -> dict:
    out = {}
    for f in sorted(junit_dir.glob("*.xml")):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for tc in root.iter("testcase"):
            cls, name = tc.get("classname") or "", tc.get("name") or ""
            tid = f"{cls}::{name}" if cls else name
            outcome, msg = "passed", ""
            for tag in ("failure", "error", "skipped"):
                el = tc.find(tag)
                if el is not None:
                    outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                    msg = (el.get("message") or el.text or "").strip()[:300]
                    break
            if tid in out and out[tid]["outcome"] != "passed":
                continue
            out[tid] = {"outcome": outcome, "message": msg}
    return out


def main() -> int:
    expected_file, junit_dir, vdir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    required = [line.split("\t", 1) for line in expected_file.read_text("utf-8").splitlines() if "\t" in line]
    results = parse(junit_dir)
    groups = {"feature": {"passed": 0, "total": 0, "not_passed": []}, "regression": {"passed": 0, "total": 0, "not_passed": []}}
    for kind, tid in required:
        g = groups[kind]
        g["total"] += 1
        r = results.get(tid)
        if r and r["outcome"] == "passed":
            g["passed"] += 1
        else:
            g["not_passed"].append({"test": tid, "outcome": r["outcome"] if r else "missing",
                                    "message": r["message"] if r else "not reported"})
    req = {tid for _, tid in required}
    extra_failures = sorted(t for t, r in results.items() if t not in req and r["outcome"] in ("failed", "error"))
    ok = bool(required) and all(g["passed"] == g["total"] for g in groups.values())
    reward = 1 if ok else 0
    result = {"reward": reward, "feature": groups["feature"], "regression": groups["regression"],
              "tests_reported": len(results), "unrequired_failures": extra_failures[:50]}
    o = vdir / "forgebench"
    o.mkdir(parents=True, exist_ok=True)
    (o / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    summary = (f"reward {reward}: feature {groups['feature']['passed']}/{groups['feature']['total']}, "
               f"regression {groups['regression']['passed']}/{groups['regression']['total']}, "
               f"{len(results)} tests reported")
    for g in groups.values():
        for n in g["not_passed"][:20]:
            summary += f"\n  {n['outcome']}: {n['test']}  {n['message'][:160]}"
    (o / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    (vdir / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

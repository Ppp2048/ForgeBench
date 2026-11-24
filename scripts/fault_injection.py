"""Failure-handling demonstration: injected generation faults must be rejected by the quality gate, not exported.

    python scripts/fault_injection.py <intel_out> --features <features.json> --repo <checkout> --feature <id>
                                      --fault broken-reference|weak-tests --out <dir> --work <dir> [--workers 2]

The real engine, sandbox and gate run unchanged. Only the adapter's plan is altered in memory before execution,
to imitate two ways generation can go wrong:

  broken-reference  the reference implementation forgets to persist its change (Python: drops `session.commit()`;
                    Java: drops the repository call), so the reference fails its own feature tests
  weak-tests        only one feature test is kept, so wrong implementations survive and the mutation score drops

The package is labelled by `<out>/<task_id>.fault-injection.json` next to it. Expected verdict: `rejected`; `harbor export`
must then refuse it. These are injected faults, not results of normal generation.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

from forgebench.tasks import adapters, engine


def break_reference(plan):
    for e in plan.edits:
        for needle in ("    session.commit()", "\n\t\tthis.owners.delete(owner);"):
            if needle in e.text:
                e.text = e.text.replace(needle, "", 1)
                return f"removed {needle.strip()!r} from the edit to {e.path}"
    raise SystemExit("no persistence call found in the plan's edits")


def weaken_tests(plan):
    keep = None
    for rel, text in list(plan.test_files.items()):
        mod = ast.parse(text)
        tests = [n for n in mod.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
                 and not any("fixture" in ast.unparse(d) for d in n.decorator_list)]   # fixtures excluded
        keep = next((n.name for n in tests if "unknown" in n.name), tests[0].name)
        lines = text.split("\n")
        drop = sorted(((n.lineno - 1, n.end_lineno) for n in tests if n.name != keep), reverse=True)
        for a, b in drop:
            del lines[a:b]
        plan.test_files[rel] = "\n".join(lines)
    plan.ac_tests = {ac: [t for t in names if t == keep] or [keep] for ac, names in plan.ac_tests.items()}
    plan.test_kinds = {k: v for k, v in plan.test_kinds.items() if k == keep}
    plan.base_pass_justified = {k: v for k, v in plan.base_pass_justified.items() if k == keep}
    return f"kept only {keep}"


FAULTS = {"broken-reference": break_reference, "weak-tests": weaken_tests}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("intel_out")
    ap.add_argument("--features", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--feature", required=True)
    ap.add_argument("--fault", required=True, choices=sorted(FAULTS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    applied = {}
    real_plan_for = adapters.plan_for

    def faulty_plan_for(tree, ix, cand):
        plan, declines = real_plan_for(tree, ix, cand)
        if plan is not None:
            applied["detail"] = FAULTS[a.fault](plan)
        return plan, declines

    engine.plan_for = faulty_plan_for          # the engine imported plan_for by name
    doc = engine.generate(Path(a.intel_out), Path(a.features), Path(a.repo), a.feature, Path(a.out), Path(a.work),
                          workers=a.workers)
    # the label sits next to the package, so the package holds exactly what the engine wrote
    (Path(a.out) / f"{doc['task_id']}.fault-injection.json").write_text(json.dumps(
        {"injected_fault": a.fault, "detail": applied.get("detail"), "note": "deliberately injected by "
         "scripts/fault_injection.py to demonstrate rejection; not a result of normal generation"}, indent=1), encoding="utf-8")
    print(f"verdict: {doc.get('verdict')}; failed checks: {doc.get('failed_checks')}; fault: {applied.get('detail')}")
    return 0 if doc.get("verdict") == "rejected" else 1


if __name__ == "__main__":
    sys.exit(main())

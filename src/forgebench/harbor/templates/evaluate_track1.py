"""Grade the India Track 1 test lists against the native pytest report."""

import json
import sys
from pathlib import Path

from evaluate import parse


def group(expected, results):
    missing = []
    passed = 0
    for test in expected:
        outcome = results.get(test, {}).get("outcome", "missing")
        if outcome == "passed":
            passed += 1
        else:
            missing.append({"test": test, "outcome": outcome})
    return {"passed": passed, "total": len(expected), "not_passed": missing}


def main():
    tests, junit_dir, verifier_dir = map(Path, sys.argv[1:])
    out = verifier_dir / "forgebench"
    results = parse(junit_dir)
    feature_tests = json.loads((tests / "fail_to_pass.json").read_text(encoding="utf-8"))
    regression_tests = json.loads((tests / "pass_to_pass.json").read_text(encoding="utf-8"))
    expected = feature_tests + regression_tests
    if not feature_tests or not regression_tests or len(set(expected)) != len(expected):
        raise ValueError("Expected non-empty, disjoint lists of unique feature and regression cases")

    feature = group(feature_tests, results)
    regression = group(regression_tests, results)
    other_failures = sorted(
        test for test in results.keys() - set(expected)
        if results[test]["outcome"] in {"failed", "error"}
    )
    suite_exit = int((out / "suite-exit-code.txt").read_text())
    infrastructure = suite_exit not in {0, 1} or not results
    reward = None
    if not infrastructure:
        clean_regressions = regression["passed"] == regression["total"] and not other_failures
        reward = feature["passed"] / feature["total"] if clean_regressions else 0.0
    record = {
        "reward": reward, "suite_exit_code": suite_exit, "infrastructure_failure": infrastructure,
        "feature": feature, "regression": regression, "tests_reported": len(results),
        "unrequired_failures": other_failures,
    }
    (out / "result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    summary = (
        f"reward {json.dumps(reward)}: feature {feature['passed']}/{feature['total']}, "
        f"regression {regression['passed']}/{regression['total']}, {len(results)} tests reported"
    )
    (out / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    if reward is not None:
        (verifier_dir / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    return int(infrastructure)


if __name__ == "__main__":
    sys.exit(main())

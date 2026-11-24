"""Phase 1.5 prototype: baseline-versus-feature validation in Docker.

For a feature merged as <feature> (a merge or normal commit) with base <base>:
  1. Check out <base> and <feature> into fresh, separate worktrees (LF line endings).
  2. Apply the feature's test changes (only the given test paths) to the base checkout,
     so both runs use the exact same tests.
  3. Run the same pytest command in a pinned Docker image, repo mounted read-only,
     network disabled, once per checkout.
  4. Parse JUnit XML and classify tests:
       FAIL_TO_PASS  failed/errored at base, passed at feature  (the feature's tests)
       PASS_TO_PASS  passed in both                              (regression guard)
       other         anything else (would make the candidate invalid)
  5. Write a JSON record with commits, image digest, commands, timings, results.

Usage:
  python -I validate_feature.py --repo R --base SHA --feature SHA --tests tests/test_more.py
      --image forgebench-proto-py312:1 --out OUT_DIR [--select EXPR] [--runs N]
"""

import argparse
import json
import platform
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def git(repo, *args, check=True):
    r = run(["git", "-c", "core.autocrlf=false", "-C", str(repo), *args])
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout.strip()


def checkout(repo, sha, dest):
    if dest.exists():
        git(repo, "worktree", "remove", "--force", str(dest), check=False)
        shutil.rmtree(dest, ignore_errors=True)
    git(repo, "worktree", "add", "--detach", str(dest), sha)
    return git(dest, "rev-parse", "HEAD")


def docker_pytest(image, workdir, junit_name, tests, select):
    cmd = ["docker", "run", "--rm", "--network", "none",
           "-v", f"{workdir}:/repo:ro", "-v", f"{workdir.parent / 'out'}:/out",
           image, "python", "-m", "pytest", "-p", "no:cacheprovider", "-q",
           f"--junitxml=/out/{junit_name}", *tests]
    if select:
        cmd += ["-k", select]
    started = time.time()
    r = run(cmd)
    return {"command": " ".join(cmd), "exit_code": r.returncode,
            "seconds": round(time.time() - started, 2),
            "stdout_tail": r.stdout.strip().splitlines()[-3:]}


def junit_outcomes(path):
    outcomes = {}
    for case in ET.parse(path).getroot().iter("testcase"):
        name = f"{case.get('classname')}::{case.get('name')}"
        status = "passed"
        for child in case:
            if child.tag in ("failure", "error"):
                status = child.tag
                outcomes[name] = (status, (child.get("message") or "")[:160])
                break
            if child.tag == "skipped":
                status = "skipped"
        outcomes.setdefault(name, (status, ""))
    return outcomes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--feature", required=True)
    ap.add_argument("--tests", nargs="+", required=True)
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--select", default=None)
    ap.add_argument("--runs", type=int, default=1)
    a = ap.parse_args()

    repo = Path(a.repo).resolve()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "out").mkdir(exist_ok=True)

    base_sha = checkout(repo, a.base, out / "base")
    feat_sha = checkout(repo, a.feature, out / "feature")

    # Same tests in both runs: take the test files from the feature commit.
    test_patch = git(repo, "diff", base_sha, feat_sha, "--", *a.tests)
    (out / "test.patch").write_text(test_patch + "\n", encoding="utf-8", newline="\n")
    if test_patch:
        git(out / "base", "apply", "--whitespace=nowarn", str(out / "test.patch"))

    image_id = run(["docker", "image", "inspect", a.image, "--format", "{{.Id}}"]).stdout.strip()

    runs = []
    for i in range(a.runs):
        b = docker_pytest(a.image, out / "base", f"base-{i}.xml", a.tests, a.select)
        f = docker_pytest(a.image, out / "feature", f"feature-{i}.xml", a.tests, a.select)
        runs.append({"base": b, "feature": f,
                     "base_outcomes": junit_outcomes(out / "out" / f"base-{i}.xml"),
                     "feature_outcomes": junit_outcomes(out / "out" / f"feature-{i}.xml")})

    # Classify using the first run; flag any test whose outcome differs across runs.
    first = runs[0]
    f2p, p2p, other = [], [], []
    for name, (fs, _) in sorted(first["feature_outcomes"].items()):
        bs, msg = first["base_outcomes"].get(name, ("missing", ""))
        if fs == "passed" and bs in ("failure", "error", "missing"):
            f2p.append({"test": name, "base": bs, "base_message": msg})
        elif fs == "passed" and bs == "passed":
            p2p.append(name)
        else:
            other.append({"test": name, "base": bs, "feature": fs})
    unstable = sorted({
        name for r in runs[1:]
        for side in ("base_outcomes", "feature_outcomes")
        for name, (s, _) in r[side].items()
        if s != first[side].get(name, ("missing",))[0]
    })

    record = {
        "repo": str(repo), "base": base_sha, "feature": feat_sha,
        "tests": a.tests, "select": a.select, "image": a.image, "image_id": image_id,
        "host": platform.platform(), "runs": a.runs,
        "base_exit_codes": [r["base"]["exit_code"] for r in runs],
        "feature_exit_codes": [r["feature"]["exit_code"] for r in runs],
        "seconds": [[r["base"]["seconds"], r["feature"]["seconds"]] for r in runs],
        "commands": {"base": runs[0]["base"]["command"], "feature": runs[0]["feature"]["command"]},
        "FAIL_TO_PASS": f2p, "PASS_TO_PASS_count": len(p2p), "other": other,
        "unstable_across_runs": unstable,
        "test_patch_lines": len(test_patch.splitlines()),
        "verdict": "VALID" if f2p and not other and not unstable else "INVALID",
    }
    (out / "result.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(json.dumps({k: record[k] for k in (
        "base", "feature", "base_exit_codes", "feature_exit_codes", "seconds",
        "FAIL_TO_PASS", "PASS_TO_PASS_count", "other", "unstable_across_runs", "verdict")}, indent=1))


if __name__ == "__main__":
    main()

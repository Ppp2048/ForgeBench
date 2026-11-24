"""Reproducibility audit of task packages and their Harbor tasks (Phase 7).

For each package this recomputes, from a fresh clone of the pinned commit, every value the package recorded,
and compares the two. Nothing is copied from the package into the result except the recorded value it is
compared with.

  commit-pinned        the commit exists in the checkout; a fresh clone at it has the recorded tree hash
  lockfiles            each recorded lockfile has the recorded sha256 in the fresh clone
  recipe-pinned        every FROM / COPY --from in environment/Dockerfile is pinned by digest
  image-tag            the environment profile, run on the fresh clone, recomputes the recorded image tag
                       (the tag is a hash of the recipe and the lockfiles: same tag = same dependency inputs)
  image-present        the local image with that tag has the recorded image id (skipped when absent)
  package-integrity    schema + patch checksums + referenced files (`forgebench task validate`)
  reference-reapplies  reference.patch and tests.patch apply cleanly to the fresh clone, and the test files
                       they produce are byte-identical to the package's tests/
  outcomes-consistent  feature tests passed identically in the reference run and every rerun (no flaky test)
  harbor-provenance    the Harbor task's forgebench.json names the same commit and patch checksums, and every
                       file it lists still has its recorded sha256
  harbor-reruns        every recorded Harbor oracle trial of the task got reward 1, and every nop trial 0
                       (from harbor validate jobs and evaluation databases)
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from ..tasks import package as fbpackage
from ..tasks import profiles, workspace


class _Ix:
    """What profiles read from Phase 2: the package-manager facts (unused for the decision) and the commit."""
    a = {"tech": {"package_managers": []}}

    def __init__(self, commit: str):
        self.commit = commit


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _chk(cid: str, ok: bool | None, detail: str) -> dict:
    return {"id": cid, "passed": ok, "detail": detail}


def _image_id(tag: str) -> str | None:
    p = subprocess.run(["docker", "image", "inspect", tag, "--format", "{{.Id}}"], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


def audit_package(pkg: Path, checkouts: list[Path], harbor_tasks: list[Path], harbor_jobs: list[Path],
                  eval_dbs: list[Path], scratch: Path) -> dict:
    doc = json.loads((pkg / "task.json").read_text("utf-8"))
    tid, commit = doc["task_id"], doc["repository"]["commit"]
    rep = json.loads((pkg / "validation" / "report.json").read_text("utf-8"))
    ev = rep.get("evidence") or {}
    env = json.loads((pkg / "environment" / "environment.json").read_text("utf-8"))
    checks = []
    src = next((c for c in checkouts if subprocess.run(["git", "-C", str(c), "cat-file", "-e", f"{commit}^{{commit}}"],
                                                         capture_output=True).returncode == 0), None)
    if src is None:
        return {"task_id": tid, "commit": commit, "passed": False, "harbor_runs": {},
                "checks": [_chk("commit-pinned", False, f"commit {commit[:12]} in none of the checkouts")]}
    tree = scratch / tid
    info = workspace.clone_at(src, commit, tree)
    rec_tree = (ev.get("reproducibility") or {}).get("tree")
    checks.append(_chk("commit-pinned", info["commit"] == commit and info["tree"] == rec_tree,
                       f"fresh clone {info['commit'][:12]} tree {info['tree'][:12]} vs recorded {str(rec_tree)[:12]}"))
    bad = [lf["path"] for lf in env.get("lockfiles", []) if not (tree / lf["path"]).exists() or _sha(tree / lf["path"]) != lf["sha256"]]
    checks.append(_chk("lockfiles", not bad, f"{len(env.get('lockfiles', []))} lockfiles" + (f"; differ: {bad}" if bad else " identical")))
    df = (pkg / "environment" / "Dockerfile").read_text("utf-8")
    refs = re.findall(r"(?m)^FROM\s+(\S+)", df) + re.findall(r"COPY --from=(\S+)", df)
    unpinned = [r for r in refs if "@sha256:" not in r]
    checks.append(_chk("recipe-pinned", not unpinned, f"{len(refs)} base images" + (f"; unpinned {unpinned}" if unpinned else ", all by digest")))
    prof = profiles.detect(_Ix(commit), tree, tid.split("__", 1)[0])
    rec_tag = (env.get("image") or {}).get("tag")
    if prof is None:
        checks.append(_chk("image-tag", False, "no profile detected on the fresh clone"))
    else:
        ctx = scratch / f"{tid}-ctx"
        ctx.mkdir(parents=True, exist_ok=True)
        tag, recipe = prof.image_spec(tree, ctx)
        checks.append(_chk("image-tag", tag == rec_tag and recipe == df,
                           f"recomputed {tag} vs recorded {rec_tag}; recipe text {'identical' if recipe == df else 'differs'}"))
        shutil.rmtree(ctx, ignore_errors=True)
    iid = _image_id(rec_tag) if rec_tag else None
    rec_id = (env.get("image") or {}).get("id")
    checks.append(_chk("image-present", None if iid is None else iid == rec_id,
                       "image not in the local store (rebuild from environment/Dockerfile)" if iid is None
                       else f"local {iid[:19]} vs recorded {str(rec_id)[:19]}"))
    errs = fbpackage.check_package(pkg)
    checks.append(_chk("package-integrity", not errs, "; ".join(errs[:3]) or "schema, checksums and files OK"))
    try:
        workspace.apply_patch(tree, (pkg / doc["reference"]["patch"]).read_text("utf-8"))
        workspace.apply_patch(tree, (pkg / doc["tests"]["patch"]).read_text("utf-8"))
        diff = [rel for rel in doc["tests"]["files"] if _sha(tree / rel) != _sha(pkg / "tests" / rel)]
        checks.append(_chk("reference-reapplies", not diff, "both patches apply to the fresh clone"
                           + (f"; test files differ: {diff}" if diff else "; test files byte-identical")))
    except Exception as e:  # noqa: BLE001 - reported as a failed check
        checks.append(_chk("reference-reapplies", False, f"patch does not apply: {str(e)[:200]}"))
    fl = ev.get("flakiness") or {}
    checks.append(_chk("outcomes-consistent", not fl.get("flaky") and not fl.get("timed_out"),
                       f"reference run + {fl.get('reruns')} reruns; flaky {fl.get('flaky') or []}"))
    ht = next((h / tid for h in harbor_tasks if (h / tid / "forgebench.json").exists()), None)
    if ht is None:
        checks.append(_chk("harbor-provenance", None, "no exported Harbor task given"))
    else:
        fj = json.loads((ht / "forgebench.json").read_text("utf-8"))
        p = fj.get("package") or {}
        changed = [rel for rel, h in (fj.get("files") or {}).items() if not (ht / rel).exists() or _sha(ht / rel) != h]
        same = (fj.get("repository") or {}).get("commit") == commit and p.get("reference_patch_sha256") == doc["reference"]["sha256"] \
            and p.get("tests_patch_sha256") == doc["tests"]["sha256"]
        checks.append(_chk("harbor-provenance", same and not changed,
                           f"commit and patch checksums {'match' if same else 'DIFFER'}; {len(fj.get('files') or {})} files, "
                           f"{len(changed)} changed"))
    rewards = {"oracle": [], "nop": []}
    for jobs in harbor_jobs:
        hv = jobs / tid / "harbor-validation.json"
        if hv.exists():
            d = json.loads(hv.read_text("utf-8"))
            for k in rewards:
                if (d.get(k) or {}).get("reward") is not None:
                    rewards[k].append(d[k]["reward"])
    for dbp in eval_dbs:
        db = sqlite3.connect(str(dbp))
        for agent, reward in db.execute("SELECT agent_id, reward FROM trials WHERE task_name=? AND agent_id IN ('oracle','nop') "
                                        "AND reward_valid=1", (tid,)):
            rewards[agent].append(reward)
        db.close()
    n = len(rewards["oracle"]) + len(rewards["nop"])
    checks.append(_chk("harbor-reruns", None if n == 0 else all(r == 1 for r in rewards["oracle"]) and all(r == 0 for r in rewards["nop"]),
                       f"oracle rewards {rewards['oracle']}, nop rewards {rewards['nop']}"))
    shutil.rmtree(tree, ignore_errors=True)
    return {"task_id": tid, "commit": commit, "checks": checks,
            "passed": all(c["passed"] is not False for c in checks),
            "harbor_runs": {k: len(v) for k, v in rewards.items()}}


def audit(packages: list[Path], checkouts: list[Path], harbor_tasks: list[Path], harbor_jobs: list[Path],
          eval_dbs: list[Path]) -> list[dict]:
    pkgs = []
    for p in packages:
        p = Path(p)
        pkgs += [p] if (p / "task.json").exists() else sorted(x.parent for x in p.glob("*/task.json"))
    out = []
    scratch = Path(tempfile.mkdtemp(prefix="fb-repro-"))
    try:
        for p in pkgs:
            if json.loads((p / "task.json").read_text("utf-8")).get("verdict") != "accepted":
                continue
            out.append(audit_package(p, checkouts, harbor_tasks, harbor_jobs, eval_dbs, scratch))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return out


def render(results: list[dict]) -> str:
    ids = [c["id"] for c in results[0]["checks"]] if results else []
    L = ["# Reproducibility audit", "",
         "Recomputed by `forgebench bench repro` from fresh clones of the pinned commits (definitions in "
         "`forgebench.benchmark.repro`). ✔ = recomputed value equals the recorded one, ✘ = differs, – = not applicable "
         "or no data.", "", "| task | " + " | ".join(ids) + " |", "|---|" + "---|" * len(ids)]
    sym = {True: "✔", False: "✘", None: "–"}
    for r in results:
        L.append(f"| `{r['task_id']}` | " + " | ".join(sym[c["passed"]] for c in r["checks"]) + " |")
    L += ["", "## Details", ""]
    for r in results:
        L += [f"### `{r['task_id']}`", ""] + [f"- {sym[c['passed']]} **{c['id']}**: {c['detail']}" for c in r["checks"]] + [""]
    return "\n".join(L)


def write(out: Path, results: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "repro.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    (out / "repro.md").write_text(render(results), encoding="utf-8")

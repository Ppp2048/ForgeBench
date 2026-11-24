"""Task generation engine: Phase 2 manifest + Phase 3 feature candidate + checkout -> validated task package.

Pipeline (all code execution happens in containers; the host runs git and docker only):
  1. clean clones of the exact starting commit (twice, to prove the tree is reproducible)
  2. dependency image built from lockfiles (the only networked step)
  3. Module A/B/C: adapter plan -> spec, anchored reference edits, black-box tests
  4. repository formatter applied in a container; reference.patch and tests.patch taken as diffs
  5. Module D: base suite, tests on base (fail-to-pass), reference + tests full suite (pass-to-pass),
     reruns (flakiness), lint, mutants and semantic defects
  6. Module E: quality gate
  7. package written whatever the verdict (rejected packages say why)
"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import time
from pathlib import Path

from ..discover.intel import Intel
from . import edits as editlib
from . import gate, junit, mutation, package, profiles, sandbox, spec, validate, workspace
from .adapters import plan_for
from .profiles import MavenWrapper


class TaskError(RuntimeError):
    pass


def is_test_path(path: str) -> bool:
    p = "/" + path
    return ("/tests/" in p or "/src/test/" in p or "/test/" in p or Path(path).name.startswith("test_")
            or Path(path).stem.endswith(("Tests", "Test")))


def split_patch(patch: str) -> dict[str, str]:
    """{path: diff section} of a git diff."""
    out, cur, buf = {}, None, []
    for line in patch.splitlines(keepends=True):
        if line.startswith("diff --git "):
            if cur:
                out[cur] = "".join(buf)
            m = re.match(r"diff --git a/(\S+) b/(\S+)", line)
            cur, buf = m.group(2), [line]
        else:
            buf.append(line)
    if cur:
        out[cur] = "".join(buf)
    return out


def load_candidate(features: Path, feature_id: str) -> tuple[dict, str]:
    raw = features.read_bytes()
    d = json.loads(raw)["data"]
    for c in d["candidates"]:
        if c["id"] == feature_id:
            return c, hashlib.sha256(raw).hexdigest()
    raise TaskError(f"feature {feature_id} not in {features}")


def generate(intel_dir: Path, features: Path, checkout: Path, feature_id: str, out_dir: Path, work_dir: Path,
             *, workers: int = 3, thresholds: dict | None = None, log=print) -> dict:
    t_start = time.time()
    if not sandbox.available():
        raise TaskError("Docker with a Linux engine is required; nothing is executed on the host")
    ix = Intel(Path(intel_dir))
    cand, features_sha = load_candidate(Path(features), feature_id)
    slug = Path(intel_dir).name
    W = Path(work_dir) / slug
    task_id = f"{slug}__{cand['id']}__{cand['pattern']}"
    T = W / "tasks" / task_id
    log(f"[{task_id}] clone {ix.commit[:12]}")

    # 1. reproducible start --------------------------------------------------------------------------
    base, verify = W / "base", T / "verify"
    c1 = workspace.clone_at(Path(checkout), ix.commit, base)
    c2 = workspace.clone_at(Path(checkout), ix.commit, verify)
    prof = profiles.detect(ix, base, slug)
    if prof is None:   # recorded like any other decline (never a silent skip, never an export)
        return package.write_declined(Path(out_dir), task_id, cand, [{"adapter": "environment-profile", "reason":
                                      "no environment profile matches this repository (supported: Maven wrapper, uv)"}], ix)

    # 3. plan (Modules A/B/C) ----------------------------------------------------------------------------
    plan, declines = plan_for(base, ix, cand)
    if plan is None:
        return package.write_declined(Path(out_dir), task_id, cand, declines, ix)

    # 2. environment image ------------------------------------------------------------------------------
    ctx = W / "imgctx"
    workspace._empty_dir(ctx)
    tag, dockerfile = prof.image_spec(base, ctx)
    log(f"[{task_id}] environment image {tag}")
    img = sandbox.build_image(tag, ctx, dockerfile, W / "logs" / "image-build.log")
    runner = validate.Runner(prof, img["ref"])
    java = isinstance(prof, MavenWrapper)
    lang = "java" if java else "python"
    exclude = [e["class"] for e in prof.excluded_tests(base)]

    # 4. author tree -> formatter -> patches -------------------------------------------------------------
    author = T / "author"
    workspace.copy_tree(base, author)
    try:
        touched = editlib.apply(author, plan.edits)
    except editlib.AdapterDecline as e:
        return package.write_declined(Path(out_dir), task_id, cand, declines + [{"adapter": plan.adapter, "reason": str(e)}], ix)
    workspace.write_files(author, plan.test_files)
    log(f"[{task_id}] format {len(touched)} source + {len(plan.test_files)} test file(s) in a container")
    fmt = _format(runner, prof, author, touched + list(plan.test_files), T / "runs" / "format")
    full_patch = workspace.diff(author)
    sections = split_patch(full_patch)
    ref_patch = "".join(v for k, v in sorted(sections.items()) if not is_test_path(k))
    tests_patch = "".join(v for k, v in sorted(sections.items()) if is_test_path(k))
    unexpected = sorted(set(sections) - set(touched) - set(plan.test_files))
    lock_paths = {x["path"] for x in prof.lockfiles(base)}

    # trees
    trees = {}
    for name, patches in (("base_tests", [tests_patch]), ("full", [ref_patch, tests_patch])):
        tr = T / name
        validate.light_copy(base, tr)
        for p in patches:
            _apply_plain(tr, p)
        trees[name] = tr
    patches_apply = True
    try:
        workspace.apply_patch(verify, ref_patch, check_only=True)
        workspace.apply_patch(verify, tests_patch, check_only=True)
        workspace.apply_patch(verify, ref_patch)
        workspace.apply_patch(verify, tests_patch, check_only=True)
    except workspace.WorkspaceError:
        patches_apply = False

    # 5. Module D ---------------------------------------------------------------------------------------
    sel = plan.feature_selection
    names = {t for v in plan.ac_tests.values() for t in v} | set(plan.test_kinds)
    log(f"[{task_id}] base suite (cached per commit/image)")
    base_doc = validate.base_full(runner, base, W / "cache" / ix.commit[:12] / img["id"].split(":")[-1][:12], exclude)
    base_failing = sorted(k for k, v in base_doc["results"].items() if v["outcome"] in ("failed", "error"))
    log(f"[{task_id}] feature tests on the starting code")
    bt = runner.run(trees["base_tests"], T / "runs" / "base-with-tests", sel)
    log(f"[{task_id}] full suite on reference + tests")
    ref = runner.run(trees["full"], T / "runs" / "reference-full", None, exclude)
    feat_ids = validate.feature_ids(ref["results"], names, sel, java)
    feat_names = {validate.fname(k) for k in feat_ids}
    reruns = []
    for i in range(gate.THRESHOLDS["reruns"]):
        log(f"[{task_id}] rerun {i + 1} of the feature tests")
        reruns.append(runner.run(trees["full"], T / "runs" / f"rerun-{i + 1}", sel))

    ref_feat = {validate.fname(k): v["outcome"] for k, v in ref["results"].items() if k in feat_ids}
    base_feat = {validate.fname(k): v["outcome"] for k, v in bt["results"].items() if validate.fname(k) in feat_names}
    f2p = sorted(n for n in feat_names if base_feat.get(n, "error") != "passed" and ref_feat.get(n) == "passed")
    base_passes = sorted(n for n in feat_names if base_feat.get(n) == "passed")
    p2p_ids = sorted(k for k, v in base_doc["results"].items() if v["outcome"] == "passed")
    regressions = sorted(k for k in p2p_ids if ref["results"].get(k, {}).get("outcome") != "passed")
    flaky = sorted(n for n in feat_names
                   if len({ref_feat.get(n)} | {_outcome(r, n) for r in reruns}) > 1)

    lint = _lint(runner, prof, trees["full"], sorted(set(touched) | set(plan.test_files)), ref, T / "runs" / "lint", java)

    log(f"[{task_id}] mutation analysis")
    is_test = is_test_path
    added = mutation.added_lines(ref_patch, is_test)
    files = {p: (trees["full"] / p).read_bytes().decode("utf-8") for p in added}
    for d in plan.defects:
        if d["path"] not in files and (trees["full"] / d["path"]).exists():
            files[d["path"]] = (trees["full"] / d["path"]).read_bytes().decode("utf-8")
    ops, not_applicable = mutation.generate(files, added, lang, mutation.changed_spans(ref_patch, is_test))
    muts = mutation.semantic(files, plan.defects) + ops
    for m in muts:
        if m.status != "pending":
            continue
        st, why = mutation.static_check(files[m.path], mutation.mutate_text(files[m.path], m), lang)
        if st:
            m.status, m.reason = st, why
    chosen = mutation.select(muts)
    log(f"[{task_id}] running {len(chosen)} mutants ({workers} in parallel)")
    validate.run_mutants(runner, trees["full"], chosen, sel, lang, T / "mutants", workers)
    mscore = mutation.score(muts)

    # 6. Module E ---------------------------------------------------------------------------------------
    the_spec = spec.build(plan.spec, cand)
    spec_issues = spec.check(the_spec, plan.ac_tests, feat_names or names, spec.new_symbols(ref_patch, lang))
    scope_problems = []
    if not ref_patch.strip():
        scope_problems.append("empty reference patch")
    if not tests_patch.strip():
        scope_problems.append("empty tests patch")
    if unexpected:
        scope_problems.append(f"formatter or edits changed unexpected files: {unexpected}")
    for p in split_patch(ref_patch):
        if p in lock_paths:
            scope_problems.append(f"reference changes dependency file {p}")
    ev = {
        "spec_issues": spec_issues,
        "reproducibility": {"commit": c1["commit"], "tree": c1["tree"], "head_matches": c1["commit"] == ix.commit,
                            "clean": c1["clean"] and c2["clean"], "tree_stable": c1["tree"] == c2["tree"],
                            "patches_apply": patches_apply},
        "base": {"summary": junit.summary(base_doc["results"]), "failing": base_failing, "cached": base_doc.get("cached")},
        "reference": {"build_error": ref["build_error"], "compile_errors": ref["compile_errors"],
                      "timed_out": ref["timed_out"], "exit_code": ref["exit_code"], "seconds": ref["seconds"],
                      "feature_failing": sorted(n for n, o in ref_feat.items() if o != "passed"),
                      "feature_missing": sorted(n for n in names if n not in feat_names), "regressions": regressions,
                      "summary": ref["summary"]},
        "fail_to_pass": {"fail_to_pass": f2p, "base_passes": base_passes,
                         "justified": {n: plan.base_pass_justified[n] for n in base_passes if n in plan.base_pass_justified},
                         "unjustified_base_passes": [n for n in base_passes if n not in plan.base_pass_justified],
                         "base_outcomes": base_feat, "base_build_error": bt["build_error"],
                         "failure_modes": {n: validate.failure_mode(r) for k, r in bt["results"].items()
                                           if (n := validate.fname(k)) in f2p},
                         "build_error_mode": "build-error" if bt["build_error"] else None},
        "flakiness": {"reruns": len(reruns), "flaky": flaky,
                      "timed_out": [f"rerun-{i + 1}" for i, r in enumerate(reruns) if r["timed_out"]]
                      + (["base-with-tests"] if bt["timed_out"] else [])},
        "lint": lint,
        "scope": {"ok": not scope_problems, "detail": "; ".join(scope_problems) or "reference: source only; tests: test files only; "
                  "no dependency files changed"},
        "mutation": mscore,
    }
    verdict = gate.evaluate(ev, thresholds)
    log(f"[{task_id}] verdict {verdict['verdict']} {verdict['failed_checks']}")

    # 7. package ----------------------------------------------------------------------------------------
    (T / "empty").mkdir(exist_ok=True)
    versions = sandbox.run(img["ref"], prof.versions_script(), T / "empty", T / "runs" / "versions", timeout=300)
    doc = package.write(
        Path(out_dir), task_id, plan=plan, cand=cand, spec=the_spec, ix=ix, features_sha=features_sha, prof=prof,
        image=img, dockerfile=dockerfile, base=base, ref_patch=ref_patch, tests_patch=tests_patch, runs_dir=T / "runs",
        mutants=muts, not_applicable=not_applicable, evidence=ev, verdict=verdict, exclude=prof.excluded_tests(base),
        runner=runner, versions=versions.stdout, fmt=fmt, declines=declines, p2p=p2p_ids, f2p_ids=f2p,
        seconds=round(time.time() - t_start, 1), selection=sel)
    shutil.rmtree(T, onerror=workspace._force_rm)
    return doc


def _outcome(run: dict, name: str) -> str | None:
    for k, v in run["results"].items():
        if validate.fname(k) == name:
            return v["outcome"]
    return None


def _apply_plain(tree: Path, patch: str) -> None:
    """Apply a git patch to a tree without .git (git apply works outside a repository)."""
    import subprocess
    if not patch.strip():
        return
    p = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "apply", "--whitespace=nowarn", "-"], cwd=tree, input=patch.encode("utf-8"), capture_output=True)
    if p.returncode != 0:
        raise TaskError(f"patch does not apply: {p.stderr.decode('utf-8', 'replace')[:400]}")


def _format(runner: validate.Runner, prof, tree: Path, files: list[str], out: Path) -> dict:
    if runner.java:
        script = "cd /work && chmod +x mvnw && ./mvnw -B -ntp -o -q spring-javaformat:apply"
    else:
        rel = [f[len(prof.project_dir) + 1:] for f in files if f.startswith(prof.project_dir + "/") and f.endswith(".py")]
        q = " ".join(shlex.quote(f) for f in rel)
        script = f"cd /work/{prof.project_dir} && (ruff check --fix --no-cache {q}; ruff format --no-cache {q})"
    r = sandbox.run(runner.image, script, tree, out, timeout=900)
    if r.exit_code != 0:
        raise TaskError(f"formatter failed ({r.exit_code}): {(r.stdout + r.stderr)[-800:]}")
    return {"command": script, "exit_code": r.exit_code, "seconds": r.seconds}


def _lint(runner: validate.Runner, prof, tree: Path, files: list[str], ref: dict, out: Path, java: bool) -> dict:
    if java:
        tool = "spring-javaformat:validate + checkstyle (run by the Maven build)"
        if ref["timed_out"]:
            return {"ok": False, "tool": tool, "detail": f"not established: the reference build timed out after "
                    f"{ref['seconds']} s, so the build's own format/checkstyle result is unknown"}
        ok = ref["build_error"] is None and ref["exit_code"] == 0
        return {"ok": ok, "tool": tool, "detail": "the reference build ran the repository's format and checkstyle validation"
                + (" and passed" if ok else f" and failed (exit code {ref['exit_code']})")}
    script = prof.lint_script(files)
    if not script:
        return {"ok": True, "tool": "ruff", "detail": "no Python files changed"}
    r = sandbox.run(runner.image, script, tree, out, timeout=600)
    return {"ok": r.exit_code == 0, "tool": "ruff check + ruff format --check", "command": script,
            "detail": "clean" if r.exit_code == 0 else (r.stdout + r.stderr)[-600:]}

"""Validated task package format (written whatever the verdict; a rejected package states why).

<out>/<task_id>/
  task.json                 machine-readable task (schema forgebench.task 1.0.0)
  spec.md                   the task as an implementer sees it
  reference.patch           reference implementation (source files only)
  tests.patch               generated tests (test files only)
  tests/<path>              the generated test files themselves
  environment/Dockerfile    dependency image recipe (lockfile-derived)
  environment/environment.json
  validation/report.json    evidence and gate decision
  validation/report.md      human-readable validation report
  validation/mutants.json   every mutant with its classification
  validation/pass_to_pass.json
  validation/runs/<run>/    JUnit XML, stdout/stderr and parsed results of every sandboxed run
"""

from __future__ import annotations

import hashlib
import json
import shutil
from importlib import resources
from pathlib import Path

import jsonschema

from . import TASK_ENGINE, TASK_ENGINE_VERSION, TASK_SCHEMA, TASK_SCHEMA_VERSION, sandbox, spec as speclib, workspace

KEEP_RUNS = ("base-with-tests", "reference-full", "rerun-1", "rerun-2", "lint", "format", "versions")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _dump(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def schema() -> dict:
    return json.loads(resources.files("forgebench.tasks").joinpath("schemas/task.schema.json").read_text("utf-8"))


def validate_task(doc: dict) -> list[str]:
    v = jsonschema.Draft202012Validator(schema())
    return [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in sorted(v.iter_errors(doc), key=lambda e: list(e.path))]


def check_package(d: Path) -> list[str]:
    """Schema + integrity: patch checksums, referenced files present, test files equal to tests.patch content."""
    doc = json.loads((d / "task.json").read_text("utf-8"))
    if doc.get("verdict") == "declined":
        return []
    errs = validate_task(doc)
    for key in ("reference", "tests"):
        p = d / doc[key]["patch"]
        if not p.exists():
            errs.append(f"{p.name} missing")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != doc[key]["sha256"]:
            errs.append(f"{p.name} checksum mismatch")
    for rel in (doc["spec_file"], doc["environment"], doc["validation"]["report"], doc["validation"]["mutants"],
                doc["tests"]["pass_to_pass_file"], "environment/Dockerfile"):
        if not (d / rel).exists():
            errs.append(f"{rel} missing")
    for rel in doc["tests"]["files"]:
        if not (d / "tests" / rel).exists():
            errs.append(f"tests/{rel} missing")
    return errs


def _repo(ix, features_sha: str | None) -> dict:
    r = ix.manifest["repository"]
    return {"url": r.get("remote_url") or r.get("source"), "commit": ix.commit, "snapshot_id": ix.snapshot_id,
            "phase2_manifest_sha256": ix.manifest_sha256, "phase3_features_sha256": features_sha}


def write_declined(out: Path, task_id: str, cand: dict, declines: list[dict], ix) -> dict:
    d = out / task_id
    workspace._empty_dir(d)
    doc = {"schema": TASK_SCHEMA, "schema_version": TASK_SCHEMA_VERSION,
           "engine": {"name": TASK_ENGINE, "version": TASK_ENGINE_VERSION}, "task_id": task_id, "verdict": "declined",
           "repository": _repo(ix, None),
           "feature": {k: cand[k] for k in ("id", "name", "pattern", "family", "entity")},
           "declined": declines}
    _dump(d / "task.json", doc)
    return doc


def write(out: Path, task_id: str, *, plan, cand, spec, ix, features_sha, prof, image, dockerfile, base, ref_patch, tests_patch,
          runs_dir, mutants, not_applicable, evidence, verdict, exclude, runner, versions, fmt, declines, p2p, f2p_ids,
          seconds, selection) -> dict:
    d = out / task_id
    workspace._empty_dir(d)
    (d / "spec.md").write_text(speclib.render_md(spec, task_id), encoding="utf-8")
    (d / "reference.patch").write_bytes(ref_patch.encode("utf-8"))
    (d / "tests.patch").write_bytes(tests_patch.encode("utf-8"))
    for rel, _ in plan.test_files.items():
        src = runs_dir.parent / "full" / rel
        dst = d / "tests" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    env_dir = d / "environment"
    env_dir.mkdir(parents=True, exist_ok=True)
    (env_dir / "Dockerfile").write_text(dockerfile, encoding="utf-8", newline="\n")
    base_images = []
    built_on = image.get("base_digests") or {}
    for ref in prof.base_images():
        info = sandbox.image_info(ref) or {}
        digest, source = built_on.get(ref), "image build log (digest BuildKit resolved the tag to)"
        if not digest and info.get("repo_digests"):
            digest, source = info["repo_digests"][0].split("@", 1)[-1], "local image store"
        if not digest:
            source = "not recorded: no local copy and no build log for this image (the tag is not pinned)"
        base_images.append({"ref": ref, "id": info.get("id"), "repo_digests": info.get("repo_digests", []),
                            "digest": digest, "digest_source": source})
    environment = {
        "profile": prof.to_json(),
        "image": {"tag": image["ref"], "id": image["id"], "built_from": "environment/Dockerfile",
                  "build_context": prof.context_description()},
        "base_images": base_images,
        "services": [{"image": s.image, "alias": s.alias, "env": s.env} for s in prof.services()],
        "test_env": prof.env(),
        "lockfiles": prof.lockfiles(base),
        "versions": versions.strip().splitlines(),
        "isolation": {"test_runs": "docker run --rm, --network none or an --internal network holding only the services, "
                      "--security-opt no-new-privileges, memory/cpu/pids limits",
                      "network_access": "image build only (dependency download from lockfiles)",
                      "host_execution": "git and docker only; no repository or generated code runs on the host"},
        "excluded_tests": exclude,
    }
    _dump(env_dir / "environment.json", environment)

    v = d / "validation"
    for name in KEEP_RUNS:
        src = runs_dir / name
        if src.exists():
            shutil.copytree(src, v / "runs" / name, dirs_exist_ok=True)
    _dump(v / "mutants.json", {"not_applicable_operators": not_applicable, "mutants": [m.to_json() for m in mutants]})
    _dump(v / "pass_to_pass.json", p2p)
    report = {"task_id": task_id, "verdict": verdict, "evidence": evidence, "seconds": seconds, "format": fmt,
              "adapter_declines": declines}
    _dump(v / "report.json", report)

    excl = [e["class"] for e in exclude]
    commands = {
        "setup": ["git clone <repository.url> repo", f"git -C repo checkout --detach {ix.commit}",
                  f"docker build -f environment/Dockerfile -t {image['ref']} <context: {prof.context_description()}>"],
        "apply_reference": "git apply reference.patch",
        "apply_tests": "git apply tests.patch",
        "feature_tests": runner.script(selection, []),
        "full_suite": runner.script(None, excl),
        "lint": prof.lint_script(sorted(set(plan.test_files) | set(_paths(ref_patch)))) if hasattr(prof, "lint_script") else None,
        "container": "docker run --rm --network none -v <tree>:/work -v <out>:/out " + " ".join(
            f"-e {k}={v}" for k, v in prof.env().items()) + f" {image['ref']} bash -c '<command>'",
    }
    doc = {
        "schema": TASK_SCHEMA, "schema_version": TASK_SCHEMA_VERSION,
        "engine": {"name": TASK_ENGINE, "version": TASK_ENGINE_VERSION, "adapter": plan.adapter},
        "task_id": task_id,
        "verdict": verdict["verdict"],
        "failed_checks": verdict["failed_checks"],
        "repository": _repo(ix, features_sha),
        "feature": {k: cand[k] for k in ("id", "name", "pattern", "family", "entity")},
        "spec": spec,
        "spec_file": "spec.md",
        "environment": "environment/environment.json",
        "commands": commands,
        "reference": {"patch": "reference.patch", "sha256": _sha(ref_patch), "files": _paths(ref_patch),
                      "edits": [e.to_json() for e in plan.edits], "assumptions": plan.assumptions},
        "tests": {"patch": "tests.patch", "sha256": _sha(tests_patch), "files": sorted(plan.test_files),
                  "framework": "pytest" if prof.language == "python" else "junit5 (maven-surefire)",
                  "selection": selection, "acceptance_map": plan.ac_tests, "kinds": plan.test_kinds,
                  "fail_to_pass": f2p_ids, "justified_base_passes": evidence["fail_to_pass"]["justified"],
                  "pass_to_pass_count": len(p2p), "pass_to_pass_file": "validation/pass_to_pass.json"},
        "validation": {"report": "validation/report.json", "report_md": "validation/report.md",
                       "mutants": "validation/mutants.json", "mutation": evidence["mutation"],
                       "checks": [{k: c[k] for k in ("id", "passed")} for c in verdict["checks"]]},
    }
    doc["governance"] = governance(spec, cand)
    errs = validate_task(doc)
    if errs:
        raise ValueError("task.json does not match its schema: " + "; ".join(errs[:5]))
    _dump(d / "task.json", doc)
    (v / "report.md").write_text(render_report(doc, report, mutants, not_applicable, environment), encoding="utf-8")
    return doc


# patterns whose rules reject or remove something the application accepts today
BEHAVIOUR_CHANGING = {"uniqueness-rule": "rejects writes that are accepted today",
                      "crud-gap": "adds a destructive operation",
                      "soft-archive": "hides records that are listed today"}


def rule_origin(decision: dict) -> str:
    """upstream | inferred | invented, from an explicit `origin` or the decision's basis (see
    research/phase-4.5/specification-governance.md)."""
    if decision.get("origin") in ("upstream", "inferred", "invented"):
        return decision["origin"]
    basis = decision.get("basis", "").lower()
    if basis.startswith(("repository convention", "upstream")) or "the application has no" in basis:
        return "upstream"
    if "reuse the existing" in basis or "mirrors" in basis or "follow the existing" in basis or "follow " in basis \
            or "same rule as" in basis or "repository's" in basis:
        return "inferred"
    return "invented"   # phase3 rules and adapter choices are ForgeBench's own


def governance(spec: dict, cand: dict) -> dict:
    """Spec review state. A task is publishable only once a human approves its invented rules (Phase 4.5 D7)."""
    return {"spec_review": {"status": "pending"},
            "rule_origins": {d["topic"]: rule_origin(d) for d in spec.get("decisions", [])},
            "changes_existing_behaviour": cand.get("pattern") in BEHAVIOUR_CHANGING,
            "publishable": False}


def _paths(patch: str) -> list[str]:
    return workspace.changed_files(patch)


def render_report(doc: dict, report: dict, mutants, not_applicable, env: dict) -> str:
    ev, ver = report["evidence"], report["verdict"]
    L = [f"# Validation report — {doc['task_id']}", "", f"**Verdict: {ver['verdict'].upper()}**"
         + (f" (failed: {', '.join(ver['failed_checks'])})" if ver["failed_checks"] else ""), "",
         f"Feature `{doc['feature']['id']}` — {doc['feature']['name']} · repository {doc['repository']['url']} "
         f"@ `{doc['repository']['commit'][:12]}` · adapter `{doc['engine']['adapter']}` · {report['seconds']} s", "",
         "## Quality gate", "", "| Check | Result | Rule | Evidence |", "|---|---|---|---|"]
    for c in ver["checks"]:
        L.append(f"| {c['id']} | {'pass' if c['passed'] else '**FAIL**'} | {_c(c['rule'])} | {_c(c['detail'])} |")
    f2p = ev["fail_to_pass"]
    modes = f2p.get("failure_modes") or {}
    L += ["", "## Tests", "", f"- Fail-to-pass: {len(f2p['fail_to_pass'])} — " + ", ".join(
              f"`{n}`" + (f" ({modes[n]})" if n in modes else "") for n in f2p["fail_to_pass"]),
          "- Behavioural base failures (assertion or HTTP status, advisory): "
          f"{sum(1 for m in modes.values() if m in ('assertion', 'http-status'))} of {len(modes)}" if modes else
          "- Base failure modes: not recorded",
          f"- Pass on the starting code (justified): " + (", ".join(f"`{n}` — {why}" for n, why in f2p["justified"].items()) or "none"),
          f"- Unjustified base passes: {f2p['unjustified_base_passes'] or 'none'}",
          f"- Base suite: {ev['base']['summary']} (excluded: {[e['class'] for e in env['excluded_tests']] or 'none'})",
          f"- Reference + tests full suite: {ev['reference']['summary']}; regressions: {len(ev['reference']['regressions'])}",
          f"- Reruns: {ev['flakiness']['reruns']}, flaky: {ev['flakiness']['flaky'] or 'none'}",
          f"- Lint/format: {ev['lint']['detail'][:300]}", "",
          "| Acceptance criterion | Tests | Kinds |", "|---|---|---|"]
    for ac, tests in doc["tests"]["acceptance_map"].items():
        L.append(f"| {ac} | {', '.join(tests)} | {', '.join(sorted({k for t in tests for k in doc['tests']['kinds'].get(t, [])}))} |")
    mu = ev["mutation"]
    L += ["", "## Mutation analysis", "",
          f"Score **{mu['score']}** = killed {mu['killed']} / (killed {mu['killed']} + survived {mu['survived']}). "
          f"Not counted: {mu['invalid']} invalid, {mu['equivalent']} equivalent, {mu['not_selected']} over the cap. "
          f"Semantic defects killed {mu['semantic_killed']}/{mu['semantic_valid']}. "
          f"Operators with no site in the added lines: {', '.join(not_applicable) or 'none'}.", "",
          "| Id | Kind | Operator | Location | Status | Detail |", "|---|---|---|---|---|---|"]
    order = {"killed": 0, "survived": 1, "invalid": 2, "equivalent": 3, "not_selected": 4}
    for m in sorted(mutants, key=lambda m: (order.get(m.status, 9), m.kind != "semantic", m.path, m.line or 0)):
        if m.status == "not_selected":
            continue
        loc = f"{m.path.rsplit('/', 1)[-1]}:{m.line}"
        detail = m.description + (f" — {m.reason}" if m.reason else "")
        L.append(f"| {m.id} | {m.kind} | {m.operator} | {loc} | {m.status} | {_c(detail)[:160]} |")
    L += ["", "## Environment", "", f"- Image `{env['image']['tag']}` ({env['image']['id'][:19]}), built from `environment/Dockerfile`",
          "- Base images: " + "; ".join(f"`{b['ref']}` {b.get('digest') or 'digest not recorded'}" for b in env["base_images"]),
          "- Lockfiles: " + "; ".join(f"`{x['path']}` {x['sha256'][:16]}" for x in env["lockfiles"]),
          "- Versions: " + "; ".join(env["versions"][:4]),
          f"- Isolation: {env['isolation']['test_runs']}", ""]
    return "\n".join(L)


def _c(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")

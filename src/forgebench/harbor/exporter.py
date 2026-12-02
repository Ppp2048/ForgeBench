"""Harbor adapter and task exporter: an accepted ForgeBench package -> a Harbor 0.27 task directory.

<out>/<task_id>/
  task.toml                     Harbor config (schema 1.4): separate verifier, non-root agent, /app artifact
  instruction.md                what the agent is asked to do (the validated spec, without grading details)
  README.md                     provenance, how it was validated, how to run it
  forgebench.json               metadata + reproducibility record (sources, digests, checksums of every file)
  LICENSES/                     upstream licence text + NOTICE.md naming the files the task modifies
  environment/Dockerfile        agent image (environment.py) ; deps/ = dependency build context ; app/ = repository
  environment/docker-compose.yaml   service sidecars (only when the stack needs them)
  solution/solve.sh             oracle: writes the reference version of each changed file (solution/files/)
  solution/reference.patch      the same change as a diff
  tests/Dockerfile              verifier image ; tests/deps/ its build context
  tests/docker-compose.yaml     a fresh copy of the service sidecars for grading
  tests/test.sh                 verifier entry point
  tests/forgebench/             grader, expected.tsv, feature tests, pristine test directories of the starting commit

Only accepted packages are exported. Nothing here runs repository code; the host runs git only.
"""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import tempfile
import tomllib
from importlib import resources
from pathlib import Path

from ..tasks import package as fbpackage
from . import EXPORTER_VERSION, HARBOR_API_VERSION, HARBOR_TASK_SCHEMA_VERSION, HARBOR_VERSION, TRACK1_HARBOR_VERSION
from . import environment as envgen

AGENT_TIMEOUT = 3600
SUITE_TIMEOUT = {"python-uv": 900, "maven-wrapper": 1500}
VERIFIER_TIMEOUT = {"python-uv": 1200, "maven-wrapper": 1800}
BUILD_TIMEOUT = 1800
CPUS, MEMORY_MB = 4, 4096
# Public network: Harbor 0.27 enforces "no-network" through an egress-control sidecar whose images
# (gogost/gost, alpine) are not on this machine; pulling them needs separate approval. The dependency images
# already hold everything the build and tests need, so the agent does not need the network.
NETWORK_MODE = "public"


class ExportError(RuntimeError):
    pass


def _tpl(name: str) -> str:
    return resources.files("forgebench.harbor").joinpath(f"templates/{name}").read_text("utf-8")


def _write(p: Path, text: str, executable: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))   # LF line endings whatever the host
    if executable:
        p.chmod(0o755)


def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)   # a JSON string is a valid TOML basic string


# --------------------------------------------------------------------------- inputs
class Package:
    def __init__(self, d: Path):
        self.dir = Path(d)
        self.doc = json.loads((self.dir / "task.json").read_text("utf-8"))
        if self.doc.get("verdict") != "accepted":
            raise ExportError(f"{self.dir.name}: only accepted packages are exported (verdict {self.doc.get('verdict')!r})")
        errs = fbpackage.check_package(self.dir)
        if errs:
            raise ExportError(f"{self.dir.name}: package integrity check failed: {errs[:3]}")
        self.env = json.loads((self.dir / "environment" / "environment.json").read_text("utf-8"))
        self.dockerfile = (self.dir / "environment" / "Dockerfile").read_text("utf-8")
        self.report = json.loads((self.dir / "validation" / "report.json").read_text("utf-8"))
        self.mutants = json.loads((self.dir / "validation" / "mutants.json").read_text("utf-8"))["mutants"]
        self.ref_results = json.loads((self.dir / "validation" / "runs" / "reference-full" / "results.json")
                                      .read_text("utf-8"))["results"]

    @property
    def task_id(self) -> str:
        return self.doc["task_id"]

    @property
    def commit(self) -> str:
        return self.doc["repository"]["commit"]


def find_checkout(pkg: Package, repos: list[Path]) -> Path:
    for r in repos:
        if envgen.has_commit(Path(r), pkg.commit):
            return Path(r)
    raise ExportError(f"{pkg.task_id}: none of the given repositories contains commit {pkg.commit[:12]}")


# --------------------------------------------------------------------------- pieces
def instruction(pkg: Package, stack: envgen.Stack) -> str:
    """The validated spec as the agent sees it: no test names, no grading details, no ForgeBench internals."""
    s = pkg.doc["spec"]
    L = [f"# {s['title']}", "",
         f"You are working in the repository at `{envgen.APP}` (a checkout of {pkg.doc['repository']['url']} at commit "
         f"`{pkg.commit[:12]}`). Implement the feature below in the application code.", "",
         "## Problem", "", s["problem_statement"], "", "## Interface", "", "```json",
         json.dumps(s["interface"], indent=2, ensure_ascii=False), "```", "", "## Requirements", ""]
    L += [f"{i}. {r}" for i, r in enumerate(s["requirements"], 1)]
    L += ["", "## Acceptance criteria", "", "| ID | Given | When | Then |", "|---|---|---|---|"]
    L += [f"| {a['id']} | {_c(a['given'])} | {_c(a['when'])} | {_c(a['then'])} |" for a in s["acceptance_criteria"]]
    for title, key in (("Non-functional constraints", "non_functional"), ("Edge cases", "edge_cases"),
                       ("Out of scope", "out_of_scope"), ("Existing behaviour that must be preserved", "preserve")):
        if s.get(key):
            L += ["", f"## {title}", ""] + [f"- {x}" for x in s[key]]
    if s.get("decisions"):
        L += ["", "## Product decisions", "", "These rules are part of the task, even where the repository does not "
              "show them yet.", ""]
        L += [f"- **{_c(d['topic'])}**: {_c(d['choice'])}" for d in s["decisions"]]
    run = _how_to_test(stack)
    L += ["", "## Working environment", "",
          "- All dependencies are already installed; do not add new third-party dependencies.",
          f"- Run the existing tests with: `{run}`" if run else "",
          "- Hidden tests will check the acceptance criteria above and that every existing test still passes. Changes "
          "you make to existing test files are discarded before grading."]
    return _strip_internal("\n".join(x for x in L if x is not None) + "\n")


_INTERNAL = re.compile(r"\s*\([^()\n]*\b(?:[Pp]hase ?\d|phase\d|adapter|ForgeBench)\b[^()\n]*\)")


def _strip_internal(text: str) -> str:
    """Drop parenthetical notes about ForgeBench's own pipeline (e.g. "(Phase 3's AC2 ... does not apply)")."""
    return _INTERNAL.sub("", text)


def _how_to_test(stack: envgen.Stack) -> str:
    if stack.name == "python-uv":
        prof = stack.env["profile"]
        envf = "cp -n .env.example .env && " if prof.get("env_file") else ""
        pre = f"bash {prof['prestart']} && " if prof.get("prestart") else ""
        return f"cd {envgen.APP}/{stack.project_dir} && {envf}{pre}python -m pytest tests/"
    return f"cd {envgen.APP} && ./mvnw -o -B test"


def _c(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def expected_tests(pkg: Package) -> list[tuple[str, str]]:
    """(kind, test id) for every test the reference passes: the feature tests and the regression tests."""
    feature_names = set(pkg.doc["tests"]["kinds"])
    feature_files = pkg.doc["tests"]["files"]
    passed = sorted(k for k, v in pkg.ref_results.items() if v["outcome"] == "passed")
    out = []
    for tid in passed:
        name = tid.split("::")[-1].split("(")[0].split("[")[0]
        cls = tid.split("::")[0]
        in_feature_file = any(cls.replace(".", "/") in f.replace("\\", "/").rsplit(".", 1)[0] for f in feature_files) or \
            any(Path(f).stem == cls.rsplit(".", 1)[-1] for f in feature_files)
        out.append(("feature" if name in feature_names and in_feature_file else "regression", tid))
    kinds = {k for k, _ in out}
    if "feature" not in kinds:
        raise ExportError(f"{pkg.task_id}: no feature test found among the reference run's passing tests")
    # every test the gate counted as pass-to-pass must be required
    p2p = set(json.loads((pkg.dir / "validation" / "pass_to_pass.json").read_text("utf-8")))
    missing = p2p - {t for _, t in out}
    if missing:
        raise ExportError(f"{pkg.task_id}: pass-to-pass tests not passing in the reference run: {sorted(missing)[:3]}")
    return out


def solution_files(pkg: Package, tree: Path, work: Path) -> dict[str, bytes]:
    """{path: content after the reference patch}, computed with `git apply` on a scratch copy (host runs git only)."""
    import subprocess
    files = pkg.doc["reference"]["files"]
    scratch = work / "ref"
    for rel in files:
        (scratch / rel).parent.mkdir(parents=True, exist_ok=True)
        if (tree / rel).exists():
            shutil.copyfile(tree / rel, scratch / rel)
    subprocess.run(["git", "init", "-q", str(scratch)], check=True, capture_output=True)
    p = subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(scratch), "apply", "--whitespace=nowarn",
                        str((pkg.dir / "reference.patch").resolve())], capture_output=True)
    if p.returncode != 0:
        raise ExportError(f"{pkg.task_id}: reference.patch does not apply to the starting tree: {p.stderr.decode()[-400:]}")
    return {rel: (scratch / rel).read_bytes() for rel in files if (scratch / rel).exists()}


def upstream_license(tree: Path) -> Path | None:
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "LICENCE", "COPYING"):
        if (tree / name).is_file():
            return tree / name
    return None


# --------------------------------------------------------------------------- export
def export(package_dir: Path, repos: list[Path], out: Path, *, overwrite: bool = False, track1: bool = False) -> dict:
    pkg = Package(package_dir)
    checkout = find_checkout(pkg, repos)
    stack = envgen.Stack(pkg.env, pkg.dockerfile)
    dest = Path(out) / pkg.task_id
    if dest.exists() and not overwrite:
        raise ExportError(f"{dest} exists (use --overwrite)")
    with tempfile.TemporaryDirectory(prefix="fb-harbor-") as tmp:
        tmp = Path(tmp)
        tree = tmp / "tree"
        envgen.export_tree(checkout, pkg.commit, tree)
        exp = expected_tests(pkg)
        license_id = _track1_license(pkg, stack, tree, exp) if track1 else None
        if dest.exists():
            shutil.rmtree(dest)
        _assemble(pkg, stack, tree, dest, tmp, exp, license_id)
    return json.loads((dest / "forgebench.json").read_text("utf-8"))


def _track1_license(pkg: Package, stack: envgen.Stack, tree: Path, expected: list[tuple[str, str]]) -> str:
    if ((pkg.doc["repository"]["url"] or "").removesuffix(".git") != "https://github.com/pallets/click"
            or stack.name != "python-uv" or not re.fullmatch(r"[0-9a-f]{40}", pkg.commit)):
        raise ExportError("Track 1 export requires a pinned pallets/click Python package")
    manifest = tree / "pyproject.toml"
    license_id = tomllib.loads(manifest.read_text("utf-8")).get("project", {}).get("license") if manifest.is_file() else None
    if license_id != "BSD-3-Clause" or not upstream_license(tree):
        raise ExportError("Track 1 export requires the Click BSD-3-Clause license and its upstream notice")
    base_path = pkg.dir / "validation/runs/base-with-tests/results.json"
    base = json.loads(base_path.read_text("utf-8")) if base_path.is_file() else {}
    feature_ids = [test for kind, test in expected if kind == "feature"]
    if not all(base.get("results", {}).get(test, {}).get("outcome") == "failed" for test in feature_ids):
        raise ExportError("Track 1 requires each graded feature test to report a failure on the baseline")
    regressions = {test for kind, test in expected if kind == "regression"}
    p2p = json.loads((pkg.dir / "validation/pass_to_pass.json").read_text("utf-8"))
    if not regressions or regressions != set(p2p):
        raise ExportError("Track 1 regression tests must match the original passing suite")
    return license_id


def _assemble(pkg: Package, stack: envgen.Stack, tree: Path, dest: Path, tmp: Path,
              exp: list[tuple[str, str]], license_id: str | None) -> None:
    tid = pkg.task_id
    # environment ------------------------------------------------------------------------------------
    env_dir = dest / "environment"
    stack.deps_context(tree, env_dir / "deps")
    shutil.copytree(tree, env_dir / "app", dirs_exist_ok=True)
    _write(env_dir / "Dockerfile", envgen.agent_dockerfile(stack, tid))
    comp = envgen.compose(stack)
    if comp:
        _write(env_dir / "docker-compose.yaml", comp)

    # solution ---------------------------------------------------------------------------------------
    sol = solution_files(pkg, tree, tmp)
    for rel, data in sol.items():
        p = dest / "solution" / "files" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    shutil.copyfile(pkg.dir / "reference.patch", dest / "solution" / "reference.patch")
    _write(dest / "solution" / "solve.sh", _tpl("solve.sh").replace("@@TASK_ID@@", tid)
           .replace("@@DELETES@@", "").replace("@@FILES@@", " ".join(sorted(sol))), executable=True)

    # verifier ---------------------------------------------------------------------------------------
    tests = dest / "tests"
    stack.deps_context(tree, tests / "deps")
    track1 = license_id is not None
    verifier_dockerfile = envgen.verifier_dockerfile(stack, tid)
    if track1:
        for filename, kind in (("fail_to_pass.json", "feature"), ("pass_to_pass.json", "regression")):
            _write(tests / filename, json.dumps([test for k, test in exp if k == kind], indent=2) + "\n")
        verifier_dockerfile += "COPY fail_to_pass.json pass_to_pass.json /tests/\n"
    _write(tests / "Dockerfile", verifier_dockerfile)
    if comp:
        _write(tests / "docker-compose.yaml", comp)
    fb = tests / "forgebench"
    for root in stack.test_roots:
        if (tree / root).exists():
            shutil.copytree(tree / root, fb / "base" / root)
    for rel in pkg.doc["tests"]["files"]:
        (fb / "feature" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pkg.dir / "tests" / rel, fb / "feature" / rel)
    if not track1:
        _write(fb / "expected.tsv", "".join(f"{k}\t{t}\n" for k, t in exp))
    if stack.grader == "python":
        _write(fb / "evaluate.py", _tpl("evaluate.py"))
        grader = "python /tests/forgebench/evaluate.py"
        if track1:
            _write(fb / "evaluate_track1.py", _tpl("evaluate_track1.py"))
            grader = "python /tests/forgebench/evaluate_track1.py"
    else:
        _write(fb / "Evaluate.java", _tpl("Evaluate.java"))
        grader = "java /tests/forgebench/Evaluate.java"
    out_dir = "/logs/verifier/forgebench"
    suite = stack.suite_command(pkg.doc["commands"]["full_suite"], out_dir)
    test_sh = (_tpl("test_track1.sh" if track1 else "test.sh").replace("@@TASK_ID@@", tid)
               .replace("@@TEST_ROOTS@@", " ".join(shlex.quote(r) for r in stack.test_roots))
               .replace("@@CLEANUP@@", " ".join(shlex.quote(c) for c in stack.cleanup))
               .replace("@@SUITE_TIMEOUT@@", str(SUITE_TIMEOUT[stack.name]))
               .replace("@@SUITE_COMMAND@@", shlex.quote(suite))
               .replace("@@GRADER@@", grader))
    _write(tests / "test.sh", test_sh, executable=True)

    # licences ---------------------------------------------------------------------------------------
    lic = upstream_license(tree)
    (dest / "LICENSES").mkdir(parents=True, exist_ok=True)
    if lic:
        shutil.copyfile(lic, dest / "LICENSES" / lic.name)
    _write(dest / "LICENSES" / "NOTICE.md", _notice(pkg, lic, sorted(sol)))

    # instruction, config, metadata ------------------------------------------------------------------
    _write(dest / "instruction.md", instruction(pkg, stack))
    meta = _metadata(pkg, stack, exp, lic)
    if track1:
        meta["harbor"] = {"version": TRACK1_HARBOR_VERSION, "schema_version": HARBOR_TASK_SCHEMA_VERSION,
                          "contract": "india-track1"}
        meta["environment"]["network_mode"] = "no-network"
        meta["license"]["spdx"] = license_id
    _write(dest / "task.toml", _task_toml(pkg, stack, meta))
    _write(dest / "README.md", _readme(pkg, stack, meta))
    files = sorted(p for p in dest.rglob("*") if p.is_file())
    record = {**meta, "files": {p.relative_to(dest).as_posix(): _sha_file(p) for p in files
                                 if not p.relative_to(dest).as_posix().startswith(("environment/app/", "environment/deps/",
                                                                                   "tests/deps/"))},
              "tree_digests": {d: _tree_sha(dest / d) for d in ("environment/app", "environment/deps", "tests/deps")
                               if (dest / d).exists()}}
    _write(dest / "forgebench.json", json.dumps(record, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def _tree_sha(d: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in d.rglob("*") if x.is_file()):
        h.update(p.relative_to(d).as_posix().encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def _metadata(pkg: Package, stack: envgen.Stack, exp: list, lic: Path | None) -> dict:
    mu = pkg.doc["validation"]["mutation"]
    gov = pkg.doc.get("governance") or {"spec_review": {"status": "pending"}, "publishable": False}
    return {
        "forgebench_task_id": pkg.task_id,
        "exporter": {"name": "forgebench-harbor", "version": EXPORTER_VERSION},
        "engine": pkg.doc["engine"],
        "harbor": {"version": HARBOR_VERSION, "api_version": HARBOR_API_VERSION, "schema_version": HARBOR_TASK_SCHEMA_VERSION},
        "repository": pkg.doc["repository"],
        "feature": pkg.doc["feature"],
        "package": {"task_json_sha256": _sha_file(pkg.dir / "task.json"), "reference_patch_sha256": pkg.doc["reference"]["sha256"],
                    "tests_patch_sha256": pkg.doc["tests"]["sha256"]},
        "validation": {"verdict": pkg.doc["verdict"], "mutation_score": mu["score"],
                       "semantic_killed": f"{mu['semantic_killed']}/{mu['semantic_valid']}",
                       "fail_to_pass": len(pkg.doc["tests"]["fail_to_pass"]),
                       "required_tests": {"feature": sum(1 for k, _ in exp if k == "feature"),
                                          "regression": sum(1 for k, _ in exp if k == "regression")}},
        "environment": {"profile": stack.name, "base_images": stack.base_images(),
                        "lockfiles": pkg.env.get("lockfiles", []), "versions": pkg.env.get("versions", [])[:3],
                        "network_mode": NETWORK_MODE},
        "governance": {"spec_review": gov.get("spec_review", {}).get("status", "pending"),
                       "publishable": False,
                       "distribution": "internal and private use only (Phase 4.5 decision D4)"},
        "license": {"upstream_file": lic.name if lic else None},
    }


def _task_toml(pkg: Package, stack: envgen.Stack, meta: dict) -> str:
    f = pkg.doc["feature"]
    network = meta["environment"]["network_mode"]
    L = [f"# Harbor task generated by ForgeBench from package {pkg.task_id}.",
         f'schema_version = "{HARBOR_TASK_SCHEMA_VERSION}"', "",
         "[[artifacts]]", f'source = "{envgen.APP}"',
         "exclude = [" + ", ".join(_toml_str(x) for x in envgen.ARTIFACT_EXCLUDES) + "]", "",
         "[metadata]",
         f"forgebench_task_id = {_toml_str(pkg.task_id)}",
         f"repository = {_toml_str(pkg.doc['repository']['url'] or '')}",
         f"commit = {_toml_str(pkg.commit)}",
         f"feature_id = {_toml_str(f['id'])}",
         f"pattern = {_toml_str(f['pattern'])}",
         f"category = {_toml_str('feature-development')}",
         f"language = {_toml_str(pkg.env['profile'].get('language') or '')}",
         f"mutation_score = {meta['validation']['mutation_score']}",
         f"spec_review = {_toml_str(meta['governance']['spec_review'])}",
         f"distribution = {_toml_str(meta['governance']['distribution'])}",
         f"exporter = {_toml_str('forgebench-harbor ' + EXPORTER_VERSION)}",
         f"harbor_version = {_toml_str(meta['harbor']['version'])}"]
    if "spdx" in meta["license"]:
        L.extend([
            f"base_commit = {_toml_str(pkg.commit)}",
            f"license = {_toml_str(meta['license']['spdx'])}",
            'contract = "india-track1"',
        ])
    L += ["", "[agent]", f"timeout_sec = {float(AGENT_TIMEOUT)}", f'user = "{envgen.AGENT_USER}"', "",
         "[environment]", f"build_timeout_sec = {float(BUILD_TIMEOUT)}", 'os = "linux"', f"cpus = {CPUS}",
         f"memory_mb = {MEMORY_MB}", f'network_mode = "{network}"', f'workdir = "{envgen.APP}"', "",
         "[verifier]", f"timeout_sec = {float(VERIFIER_TIMEOUT[stack.name])}", 'environment_mode = "separate"', "",
         "[verifier.environment]", f"build_timeout_sec = {float(BUILD_TIMEOUT)}", 'os = "linux"', f"cpus = {CPUS}",
         f"memory_mb = {MEMORY_MB}", f'network_mode = "{network}"', f'workdir = "{envgen.APP}"', ""]
    return "\n".join(L)


def _notice(pkg: Package, lic: Path | None, files: list[str]) -> str:
    r = pkg.doc["repository"]
    L = ["# Notice", "",
         f"This task contains the source code of {r['url']} at commit `{r['commit']}` "
         f"(in `environment/app/`, and the dependency build contexts), distributed under the upstream licence "
         f"{'in `' + lic.name + '`' if lic else '(no licence file found at the repository root)'}.", "",
         "The task's reference solution (`solution/`) modifies these upstream files:", ""]
    L += [f"- `{p}` (modified by ForgeBench)" for p in files]
    L += ["", "The feature tests (`tests/forgebench/feature/`), the verifier and the task text are written by ForgeBench.",
          "", "Use: internal and private benchmark use only. Not cleared for public distribution "
          "(see ForgeBench research/phase-4.5/repository-licensing-review.md).", ""]
    return "\n".join(L)


def _readme(pkg: Package, stack: envgen.Stack, meta: dict) -> str:
    v = meta["validation"]
    scoring = ("regression tests (any failure forces 0, otherwise reward is the feature pass fraction)"
               if meta["harbor"].get("contract") else "regression tests (reward 1 only when all pass)")
    return "\n".join([
        f"# {pkg.doc['spec']['title']}", "",
        f"Harbor task generated by ForgeBench from validated package `{pkg.task_id}`.", "",
        f"- Repository: {pkg.doc['repository']['url']} @ `{pkg.commit}`",
        f"- Feature: `{pkg.doc['feature']['id']}` ({pkg.doc['feature']['pattern']})",
        f"- ForgeBench validation: accepted; mutation score {v['mutation_score']}, semantic defects killed "
        f"{v['semantic_killed']}, {v['fail_to_pass']} fail-to-pass tests",
        f"- Graded by {v['required_tests']['feature']} feature tests and {v['required_tests']['regression']} "
        + scoring,
        f"- Environment: profile `{stack.name}`, base images pinned by digest: " + ", ".join(f"`{b}`" for b in stack.base_images()),
        f"- Specification review: {meta['governance']['spec_review']}; distribution: {meta['governance']['distribution']}",
        "", "## Layout", "",
        "- `environment/`: agent image (dependency recipe + repository in `/app`, user `agent`)",
        "- `tests/`: separate verifier image and grading files (never visible to the agent)",
        "- `solution/`: the reference implementation, used by Harbor's oracle agent",
        "- `forgebench.json`: provenance and checksums", "",
        "## Validate locally", "",
        "```bash",
        "harbor lint <task> --select ALL",
        "harbor run -p <task> -a oracle   # expected reward 1",
        "harbor run -p <task> -a nop      # expected reward 0",
        "```", ""])

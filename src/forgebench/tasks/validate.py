"""Module D: sandboxed validation of one task.

Every run happens in a fresh container (see sandbox.py) on a disposable copy of a tree; the host never
executes repository or generated code. Results are read from the native runner's JUnit XML."""

from __future__ import annotations

import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import junit, mutation, sandbox, workspace
from .profiles import MavenWrapper, Profile


_HTTP = re.compile(r"Status expected|status value|assert \d{3} == \d{3}|\.status_code|status_code ==")
_ASSERT = re.compile(r"^(AssertionError|assert\b|Expecting\b|expected\b|org\.opentest4j|java\.lang\.AssertionError)|expected:<", re.I)


def failure_mode(r: dict) -> str:
    """Why a fail-to-pass test failed on the starting code (advisory; the gate does not use it yet).

    http-status: a wrong HTTP status; assertion: any other failed assertion (both behavioural);
    exception: the test or the app raised (e.g. a RuntimeError from a catch-all route); error: pytest setup or
    collection error; unknown: no message."""
    msg = (r.get("message") or "").strip()
    if r.get("outcome") == "error":
        return "error"
    if _HTTP.search(msg):
        return "http-status"
    if _ASSERT.search(msg):
        return "assertion"
    return "exception" if msg else "unknown"


def fname(tid: str) -> str:
    """Test function/method name from a JUnit id (drops class, parameters and '()')."""
    return tid.split("::")[-1].split("(")[0].split("[")[0]


def light_copy(src: Path, dest: Path) -> None:
    """Copy of a tree without VCS metadata or build output (for runs that never need git)."""
    workspace._empty_dir(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", "target", "node_modules", "__pycache__", ".venv"),
                    dirs_exist_ok=True)


class Runner:
    def __init__(self, prof: Profile, image: str, timeout: float = 1800):
        self.prof, self.image, self.timeout = prof, image, timeout
        self.java = isinstance(prof, MavenWrapper)

    def script(self, selection: list[str] | None, exclude: list[str], relaxed: bool = False) -> str:
        if self.java:
            s = self.prof.test_script(selection, exclude=exclude)
            if relaxed:  # mutants are not re-formatted; style plugins must not mask the test verdict
                s = s.replace("-Djacoco.skip=true", "-Djacoco.skip=true -Dspring-javaformat.skip=true -Dcheckstyle.skip=true")
            return s
        return self.prof.test_script(selection)

    def run(self, tree: Path, out: Path, selection: list[str] | None = None, exclude: list[str] = (),
            relaxed: bool = False, memory: str = "4g", cpus: str = "4") -> dict:
        if out.exists():
            workspace._empty_dir(out)
        r = sandbox.run(self.image, self.script(selection, list(exclude), relaxed), tree, out, env=self.prof.env(),
                        services=self.prof.services(), timeout=self.timeout, memory=memory, cpus=cpus)
        res = junit.parse_dir(out / "junit")
        text = r.stdout + "\n" + r.stderr
        build_error = None
        if not res and not r.timed_out:
            if "COMPILATION ERROR" in text:
                build_error = "compilation error"
            elif r.exit_code != 0:
                build_error = "run failed before producing test results"
        doc = {"exit_code": r.exit_code, "timed_out": r.timed_out, "seconds": r.seconds, "network": r.network,
               "services": r.services, "command": _redact(r.command), "summary": junit.summary(res), "results": res,
               "build_error": build_error, "compile_errors": _compile_errors(text) if build_error else []}
        (out / "results.json").write_text(json.dumps(doc, indent=1, sort_keys=True), encoding="utf-8")
        return doc


def _redact(cmd: list[str]) -> list[str]:
    """Host paths in -v mounts are machine-specific; keep only the container side."""
    out = []
    for i, c in enumerate(cmd):
        if i > 0 and cmd[i - 1] == "-v":
            out.append("<host>:" + c.rsplit(":", 1)[-1])
        else:
            out.append(c)
    return out


def _compile_errors(text: str) -> list[str]:
    return sorted(set(re.findall(r"\[ERROR\] (/work/\S+\.java:\[\d+,\d+\] .+)", text)))[:10]


def base_full(runner: Runner, tree: Path, cache: Path, exclude: list[str]) -> dict:
    """Full suite at the starting commit, cached per (repo, commit, environment image)."""
    f = cache / "results.json"
    if f.exists():
        doc = json.loads(f.read_text("utf-8"))
        doc["cached"] = True
        return doc
    work = cache.parent / (cache.name + "-tree")
    light_copy(tree, work)
    doc = runner.run(work, cache, None, exclude)
    shutil.rmtree(work, onerror=workspace._force_rm)
    doc["cached"] = False
    return doc


def feature_ids(results: dict, plan_names: set[str], selection: list[str], java: bool) -> list[str]:
    keys = []
    for tid in results:
        cls = tid.split("::")[0]
        if java:
            if any(cls.endswith("." + s) or cls == s for s in selection):
                keys.append(tid)
        elif any(cls == s.removesuffix(".py").replace("/", ".") or cls.endswith("." + Path(s).stem) for s in selection):
            keys.append(tid)
    return sorted(k for k in keys if fname(k) in plan_names) or sorted(keys)


def run_mutants(runner: Runner, full_tree: Path, muts: list[mutation.Mutant], selection: list[str], lang: str,
                outdir: Path, workers: int) -> None:
    def one(m: mutation.Mutant) -> None:
        tree = outdir / "trees" / m.id
        light_copy(full_tree, tree)
        p = tree / m.path
        p.write_bytes(mutation.mutate_text(p.read_bytes().decode("utf-8"), m).encode("utf-8"))
        doc = runner.run(tree, outdir / "runs" / m.id, selection, relaxed=True,
                         memory="3g" if runner.java else "2g", cpus="2")
        m.seconds = doc["seconds"]
        res = doc["results"]
        bad = sorted(fname(k) for k, v in res.items() if v["outcome"] in ("failed", "error"))
        if doc["timed_out"]:
            m.status, m.timed_out, m.reason = "killed", True, "test run timed out"
        elif doc["build_error"] == "compilation error":
            m.status, m.reason = "invalid", "does not compile: " + "; ".join(doc["compile_errors"][:2])
        elif doc["build_error"]:
            m.status, m.reason = "invalid", doc["build_error"] + " (not counted as killed)"
        elif bad:
            m.status, m.failing_tests, m.reason = "killed", bad, f"{len(bad)} feature test(s) failed"
        else:
            m.status, m.reason = "survived", f"all {len(res)} feature tests passed"
        shutil.rmtree(tree, onerror=workspace._force_rm)
    (outdir / "trees").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, muts))
    shutil.rmtree(outdir / "trees", onerror=workspace._force_rm)
    del lang

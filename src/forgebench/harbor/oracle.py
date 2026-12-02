"""Oracle validation pipeline for exported Harbor tasks (no model, no credentials, no publishing).

For each task:
  1. `harbor lint <task> --select ALL --json`          -> no findings
  2. `harbor run -p <task> -a oracle`                   -> reward 1 (the reference solution passes the verifier)
  3. `harbor run -p <task> -a nop`                      -> reward 0 (the untouched repository fails it)
  4. negative checks: every semantic defect the ForgeBench gate killed is applied to the reference solution and run
     through the oracle                                 -> reward 0 (the Harbor verifier catches the same defects)

Harbor runs with provider credentials removed from its environment (Phase 4.5 policy), so nothing can be passed
to a model by accident; the oracle and nop agents never call one.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import tomllib
from pathlib import Path

from . import HARBOR_VERSION, TRACK1_HARBOR_VERSION

TRACK1_MIN_BUILD_SPACE = 7 * 1024**3

DEFAULT_HARBOR = Path(r"D:\sideproject\tool-builds\phase15\venv\Scripts\harbor.exe")
SECRET = re.compile(r"(API_KEY|APIKEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)", re.I)
PROVIDERS = re.compile(r"^(ANTHROPIC|OPENAI|CODEX|GEMINI|GOOGLE_API|AZURE_OPENAI|MISTRAL|GROQ|TOGETHER|OPENROUTER|"
                       r"DEEPSEEK|XAI|LLM|MSWEA|HF_|HUGGINGFACE|AWS_|CLAUDE_CODE)", re.I)


class HarborError(RuntimeError):
    pass


def harbor_exe() -> Path:
    p = Path(os.environ.get("FORGEBENCH_HARBOR", DEFAULT_HARBOR))
    if not p.exists():
        found = shutil.which("harbor")
        if not found:
            raise HarborError("harbor CLI not found (set FORGEBENCH_HARBOR)")
        p = Path(found)
    return p


def clean_env() -> dict:
    """The host environment minus anything that looks like a credential or a model-provider setting."""
    env = {k: v for k, v in os.environ.items() if not (SECRET.search(k) or PROVIDERS.match(k))}
    env["PYTHONUTF8"] = "1"            # Harbor prints non-cp1252 characters on Windows consoles
    env["PYTHONWARNINGS"] = "ignore::SyntaxWarning"
    tmp = os.environ.get("FORGEBENCH_TMP")
    if tmp:
        env["TMP"] = env["TEMP"] = tmp
    return env


def _harbor(args: list[str], timeout: float, log: Path | None = None) -> subprocess.CompletedProcess:
    p = subprocess.run([str(harbor_exe()), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=clean_env(), stdin=subprocess.DEVNULL, timeout=timeout)
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(f"$ harbor {' '.join(args)}\n--- exit {p.returncode}\n{p.stdout}\n--- stderr ---\n{p.stderr}",
                       encoding="utf-8")
    return p


def version() -> str:
    p = _harbor(["--version"], 120)
    m = re.search(r"\d+\.\d+\.\d+\S*", p.stdout + p.stderr)
    return m.group(0) if m else "unknown"


def lint(task: Path, log: Path | None = None) -> dict:
    p = _harbor(["lint", str(task), "--select", "ALL", "--json"], 600, log)
    out = p.stdout.strip()
    start = out.find("[")
    try:
        findings = json.loads(out[start:]) if start >= 0 else None
    except json.JSONDecodeError:
        findings = None
    return {"passed": p.returncode == 0 and findings == [], "exit_code": p.returncode,
            "findings": findings if findings is not None else out[-2000:]}


def run(task: Path, agent: str, jobs: Path, job_name: str, timeout: float = 7200, *, track1: bool = False) -> dict:
    """One Harbor trial; returns the reward (None if the trial errored) and where its logs are."""
    t0 = time.time()
    job_dir = jobs / job_name
    if track1 and shutil.disk_usage(Path.home()).free < TRACK1_MIN_BUILD_SPACE:
        return {"agent": agent, "job": str(job_dir), "exit_code": None, "seconds": 0.0,
                "reward": None, "exception": "internal storage below the 7 GiB build threshold"}
    if job_dir.exists():
        if track1:
            raise HarborError(f"{job_dir} already exists; choose a fresh jobs directory")
        shutil.rmtree(job_dir)
    try:
        flags = ["-e", "docker", "-k", "1", "--no-delete", "-y"] if track1 else ["-n", "1", "-q"]
        p = _harbor(["run", "-p", str(task), "-a", agent, "-o", str(jobs), "--job-name", job_name, *flags],
                    timeout, jobs / f"{job_name}.log")
        exit_code = p.returncode
    except subprocess.TimeoutExpired:
        exit_code = None
    trials = sorted(d for d in job_dir.glob("*/") if (d / "result.json").exists()) if job_dir.exists() else []
    res = {"agent": agent, "job": str(job_dir), "exit_code": exit_code, "seconds": round(time.time() - t0, 1),
           "reward": None, "exception": None}
    if exit_code is None:
        res["exception"] = f"harbor run exceeded {timeout} s"
    if trials:
        r = json.loads((trials[0] / "result.json").read_text("utf-8"))
        rewards = (r.get("verifier_result") or {}).get("rewards") or {}
        res["reward"] = rewards.get("reward")
        exc = r.get("exception_info")
        if exc:
            res["exception"] = f"{exc.get('exception_type')}: {str(exc.get('exception_message'))[:500]}"
        summary = trials[0] / "verifier" / "forgebench" / "summary.txt"
        if summary.exists():
            res["verifier_summary"] = summary.read_text("utf-8").strip()[:2000]
        if track1:
            grade = trials[0] / "verifier" / "forgebench" / "result.json"
            if grade.is_file():
                res["grade"] = json.loads(grade.read_text("utf-8"))
        res["trial"] = str(trials[0])
    elif res["exception"] is None:
        res["exception"] = "no trial result written"
    return res


# --------------------------------------------------------------------------- negative checks
def semantic_defects(package_dir: Path) -> list[dict]:
    muts = json.loads((Path(package_dir) / "validation" / "mutants.json").read_text("utf-8"))["mutants"]
    return [m for m in muts if m["kind"] == "semantic" and m["status"] == "killed"]


def defect_variant(task: Path, defect: dict, dest: Path) -> Path | None:
    """A copy of the task whose solution carries the defect; None if the defect cannot be placed unambiguously."""
    src = task / "solution" / "files" / defect["path"]
    if not src.exists():
        return None
    text = src.read_bytes().decode("utf-8")
    original, mutated = defect["original"], defect["mutated"].strip()
    spans = defect.get("spans")
    if spans:
        # recorded sites in the same formatted reference file: apply exactly there (last site first)
        if any(not (0 <= a < b <= len(text)) for a, b in spans) or text[spans[0][0]:spans[0][1]] != original:
            return None          # the solution file is not the file the sites were recorded in
        new = text
        for a, b in sorted(spans, reverse=True):
            new = new[:a] + mutated + new[b:]
    else:
        n = text.count(original)
        every = re.search(r"\(\d+ sites\)$", defect["description"]) is not None
        if n == 0 or (n > 1 and not every):
            return None
        new = text.replace(original, mutated) if every else text.replace(original, mutated, 1)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(task, dest)
    (dest / "solution" / "files" / defect["path"]).write_bytes(new.encode("utf-8"))
    fmt = formatter_command(task)
    if fmt:
        # A textual defect can break the repository's enforced code style (e.g. spring-javaformat:validate runs in
        # every Maven build), and the build would then fail before any test runs. Format the variant the way a
        # developer would, so that the tests, not the formatter, decide the reward.
        solve = dest / "solution" / "solve.sh"
        solve.write_bytes(solve.read_bytes().rstrip(b"\n") + f"\n# negative check: repository formatter\n{fmt}\n".encode())
    return dest


def formatter_command(task: Path) -> str | None:
    """The repository's own offline formatter, when its build enforces one."""
    pom = task / "environment" / "app" / "pom.xml"
    if pom.exists() and "spring-javaformat-maven-plugin" in pom.read_text("utf-8", "replace"):
        return "cd /app && ./mvnw -o -B -q spring-javaformat:apply"
    return None


def validate(task: Path, package_dir: Path | None, jobs: Path, *, negatives: int | None = None, log=print) -> dict:
    task, jobs = Path(task).resolve(), Path(jobs).resolve()
    tid = task.name
    work = jobs / tid
    with (task / "task.toml").open("rb") as file:
        track1 = tomllib.load(file).get("metadata", {}).get("contract") == "india-track1"
    expected_version = TRACK1_HARBOR_VERSION if track1 else HARBOR_VERSION
    installed_version = version()
    if track1:
        if installed_version != expected_version:
            raise HarborError(f"Track 1 requires Harbor {expected_version}, found {installed_version}")
        if package_dir is None or negatives is not None or not semantic_defects(package_dir):
            raise HarborError("Track 1 validation requires the source package and every semantic control")
    try:
        work.mkdir(parents=True, exist_ok=not track1)
    except FileExistsError as exc:
        raise HarborError(f"{work} already exists; choose a fresh jobs directory") from exc
    rep = {"task": tid, "harbor_version": installed_version, "expected_harbor_version": expected_version,
           "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    log(f"[{tid}] harbor lint")
    rep["lint"] = lint(task, work / "lint.log")
    log(f"[{tid}] oracle")
    rep["oracle"] = run(task, "oracle", work, "oracle", track1=track1)
    log(f"[{tid}] oracle reward {rep['oracle']['reward']}; nop")
    rep["nop"] = run(task, "nop", work, "nop", track1=track1)
    log(f"[{tid}] nop reward {rep['nop']['reward']}")
    rep["negatives"] = []
    if package_dir is not None and negatives != 0:
        defects = semantic_defects(package_dir)
        if negatives:
            defects = defects[:negatives]
        for i, d in enumerate(defects, 1):
            name = re.sub(r"[^a-z0-9-]+", "-", d["operator"].split(":", 1)[-1].lower())[:40]
            variant = defect_variant(task, d, work / "variants" / f"{tid[:40]}__neg-{name}")
            if variant is None:
                rep["negatives"].append({"defect": d["operator"], "skipped": "defect anchor not unique in the solution"})
                continue
            log(f"[{tid}] negative {i}/{len(defects)}: {d['operator']}")
            r = run(variant, "oracle", work, f"neg-{name}", track1=track1)
            r["defect"] = d["operator"]
            r["description"] = d["description"]
            rep["negatives"].append(r)
            shutil.rmtree(variant, ignore_errors=True)
    for n in rep["negatives"]:
        if "skipped" not in n:
            # reward 0 proves the tests caught the defect only if tests actually ran (not a build failure)
            m = re.search(r"(\d+) tests reported", n.get("verifier_summary") or "")
            n["conclusive"] = bool(m and int(m.group(1)) > 0)
    neg_ok = all(n.get("reward") == 0 and n.get("conclusive") for n in rep["negatives"] if "skipped" not in n)
    rep["checks"] = {
        "lint": rep["lint"]["passed"],
        "oracle_reward_1": rep["oracle"]["reward"] == 1,
        "nop_reward_0": rep["nop"]["reward"] == 0 and not rep["nop"]["exception"],
        "negatives_reward_0": neg_ok,        # every defect scored 0 *with tests running*
        "negatives_none_skipped": not any("skipped" in n for n in rep["negatives"]),
        "harbor_version": rep["harbor_version"] == expected_version,
    }
    if track1:
        cases = [rep["oracle"], rep["nop"], *rep["negatives"]]
        rep["checks"].pop("negatives_reward_0")
        rep["checks"]["negatives_reward_below_1"] = all(
            (reward := n.get("reward")) is not None and 0 <= reward < 1 for n in rep["negatives"]
        )
        rep["checks"]["all_trials_complete"] = all(_track1_trial_complete(case) for case in cases)
        nop = rep["nop"].get("grade", {})
        regression = nop.get("regression", {})
        rep["checks"]["nop_regressions_pass"] = regression.get("passed", 0) == regression.get("total")
        rep["checks"]["nop_features_fail"] = nop.get("feature", {}).get("passed") == 0
    rep["valid"] = all(rep["checks"].values())
    rep["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    (work / "harbor-validation.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    log(f"[{tid}] {'VALID' if rep['valid'] else 'INVALID'} {rep['checks']}")
    return rep


def _track1_trial_complete(case: dict) -> bool:
    grade = case.get("grade", {})
    return (
        case.get("exit_code") == 0 and not case.get("exception") and case.get("reward") is not None
        and grade.get("reward") == case["reward"] and not grade.get("infrastructure_failure", True)
        and all(group.get("total", 0) > 0 and all(
            item["outcome"] in {"failed", "error"} for item in group["not_passed"]
        ) for group in (grade["feature"], grade["regression"]))
    )

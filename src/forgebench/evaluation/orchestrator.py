"""Run an experiment through Harbor and record it.

Harbor does the execution: `harbor run -c <job.json>` with the experiment's tasks, agents and attempts (Harbor's
`n_attempts`, `n_concurrent_trials`, retries, timeouts, environments, verifier, job/trial result files, pass@k).
This module only
  1. checks the model policy and the task set,
  2. records provenance (ForgeBench commit and source digest, Harbor and Docker versions, host, task metadata),
  3. writes one Harbor JobConfig per group of agents sharing attempts and task subset,
  4. runs or resumes each job with a credential-free environment (oracle.clean_env),
  5. ingests every trial into the results database.

Re-running the same experiment file creates a new experiment id; an interrupted run is resumed with
`--resume <experiment_id>` (finished Harbor jobs are only re-ingested, unfinished ones go through
`harbor job resume`).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from ..harbor import oracle
from . import EVALUATION_VERSION, store
from .config import CONTROL_MODULE, ConfigError, Experiment, check_policy
from .failures import parse_trial

SRC = Path(__file__).resolve().parents[2]          # .../src (put on Harbor's PYTHONPATH for control agents)
REPO = SRC.parent


def _cmd(args: list[str], cwd: Path | None = None) -> str | None:
    try:
        p = subprocess.run(args, capture_output=True, text=True, cwd=cwd, timeout=60, stdin=subprocess.DEVNULL)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def source_digest(root: Path = SRC / "forgebench") -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def provenance(exp: Experiment) -> dict:
    from ..tasks import TASK_ENGINE_VERSION as ENGINE_VERSION
    status = _cmd(["git", "status", "--porcelain"], REPO)
    return {
        "forgebench": {"commit": _cmd(["git", "rev-parse", "HEAD"], REPO),
                       "dirty": bool(status) if status is not None else None,
                       "source_sha256": source_digest(), "engine_version": ENGINE_VERSION,
                       "evaluation_version": EVALUATION_VERSION},
        "harbor": {"version": oracle.version(), "executable": str(oracle.harbor_exe())},
        "docker": {"server": _cmd(["docker", "version", "--format", "{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"]),
                   "context": _cmd(["docker", "context", "show"])},
        "host": {"os": platform.platform(), "python": sys.version.split()[0], "cpus": os.cpu_count(),
                 "machine": platform.machine()},
        "experiment_file": str(exp.source) if exp.source else None,
        "experiment_file_sha256": hashlib.sha256(exp.source.read_bytes()).hexdigest() if exp.source else None,
        "model_calls": "allowed" if exp.allow_model_calls else "none (free agents only)",
    }


# --------------------------------------------------------------------------- job planning
def write_controls(exp: Experiment, tasks: list[Path], out: Path) -> Path | None:
    """Per-task mutant data for MutantAgent (from the ForgeBench packages); never enters an agent container."""
    if exp.packages_dir is None:
        return None
    out.mkdir(parents=True, exist_ok=True)
    for t in tasks:
        m = exp.packages_dir / t.name / "validation" / "mutants.json"
        if m.exists():
            mut = json.loads(m.read_text("utf-8"))["mutants"]
            (out / f"{t.name}.json").write_text(json.dumps({"task": t.name, "mutants": mut}, indent=1), "utf-8")
    return out


def agent_key(cfg: dict) -> str:
    """How a trial's agent config is matched back to the experiment's agent id."""
    return json.dumps([cfg.get("import_path") or cfg.get("name"), cfg.get("model_name"),
                       cfg.get("kwargs") or {}], sort_keys=True)


def plan_jobs(exp: Experiment, exp_id: str, tasks: list[Path], controls: Path | None) -> list[dict]:
    """Group agents that share attempts and task subset into one Harbor job each."""
    groups: dict[tuple, list] = {}
    for a in exp.agents:
        groups.setdefault((a.attempts, tuple(sorted(a.tasks))), []).append(a)
    jobs = []
    for i, ((attempts, subset), agents) in enumerate(sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1]))):
        names = set(subset)
        unknown = names - {t.name for t in tasks}
        if unknown:
            raise ConfigError(f"agent task subset not in the experiment: {sorted(unknown)}")
        task_list = [t for t in tasks if not names or t.name in names]
        acfgs, ids = [], {}
        for a in agents:
            c = a.harbor()
            if a.import_path and a.import_path.startswith(CONTROL_MODULE) and controls and "controls_dir" not in c["kwargs"]:
                c["kwargs"]["controls_dir"] = str(controls)
            k = agent_key(c)
            if k in ids:
                raise ConfigError(f"agents {ids[k]} and {a.id} have identical Harbor configs in one job")
            ids[k] = a.id
            acfgs.append(c)
        name = f"{exp_id.replace('@', '__').replace(':', '')}__j{i + 1}"
        jobs.append({"job_name": name, "agent_ids": ids, "config": {
            "job_name": name, "n_attempts": attempts, "n_concurrent_trials": exp.n_concurrent,
            "timeout_multiplier": exp.timeout_multiplier, "quiet": True,
            "agents": acfgs, "tasks": [{"path": str(t)} for t in task_list]}})
    return jobs


def harbor_env(exp: Experiment) -> dict:
    env = oracle.clean_env()
    if exp.allow_model_calls and os.environ.get("FORGEBENCH_ALLOW_MODEL_CALLS") == "1":
        for k in exp.pass_env:              # explicitly approved variables only
            if k in os.environ:
                env[k] = os.environ[k]
    env["PYTHONPATH"] = str(SRC) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _job_finished(job_dir: Path) -> bool:
    r = job_dir / "result.json"
    if not r.exists():
        return False
    d = json.loads(r.read_text("utf-8"))
    return bool(d.get("finished_at")) and not (d.get("stats") or {}).get("n_pending_trials")


def run_job(exp: Experiment, job: dict, jobs_dir: Path, log=print) -> dict:
    job_dir = jobs_dir / job["job_name"]
    cfg_path = jobs_dir / f"{job['job_name']}.json"
    cfg = {**job["config"], "jobs_dir": str(jobs_dir)}
    cfg_path.write_text(json.dumps(cfg, indent=1), "utf-8")
    t0 = time.time()
    if _job_finished(job_dir):
        log(f"  {job['job_name']}: finished earlier, ingesting only")
        return {"exit_code": 0, "seconds": 0.0, "skipped": True}
    if job_dir.exists() and (job_dir / "config.json").exists():
        args = ["job", "resume", "-p", str(job_dir)]
    else:
        args = ["run", "-c", str(cfg_path), "-y"]
    n = len(cfg["tasks"]) * len(cfg["agents"]) * cfg["n_attempts"]
    log(f"  {job['job_name']}: {len(cfg['agents'])} agent(s) x {len(cfg['tasks'])} task(s) x {cfg['n_attempts']} "
        f"attempt(s) = {n} trials, {cfg['n_concurrent_trials']} concurrent")
    logf = jobs_dir / f"{job['job_name']}.log"
    with open(logf, "a", encoding="utf-8") as fh:
        fh.write(f"$ harbor {' '.join(args)}\n")
        fh.flush()
        p = subprocess.run([str(oracle.harbor_exe()), *args], stdout=fh, stderr=subprocess.STDOUT,
                           env=harbor_env(exp), stdin=subprocess.DEVNULL, cwd=str(jobs_dir))
    return {"exit_code": p.returncode, "seconds": round(time.time() - t0, 1), "skipped": False}


# --------------------------------------------------------------------------- ingest
def ingest_job(db, exp_id: str, job_dir: Path, agent_ids: dict[str, str], tasks_meta: dict[str, dict],
               harbor_config: dict, run_info: dict | None = None) -> int:
    """Store every trial of a Harbor job directory; returns the number of trials stored."""
    job_dir = Path(job_dir)
    jr = json.loads((job_dir / "result.json").read_text("utf-8")) if (job_dir / "result.json").exists() else None
    n = 0
    for d in sorted(p for p in job_dir.iterdir() if p.is_dir()):
        t = parse_trial(d)
        if t is None:
            continue
        cfg = json.loads((d / "config.json").read_text("utf-8")).get("agent", {}) if (d / "config.json").exists() else {}
        aid = agent_ids.get(agent_key(cfg))
        if aid is None:
            raise ConfigError(f"trial {d.name}: agent config matches no experiment agent")
        meta = tasks_meta.get(t["task_name"])
        if meta is None and t.get("task_path") and Path(t["task_path"]).exists():
            meta = tasks_meta[t["task_name"]] = store.task_metadata(Path(t["task_path"]))
        if meta:
            store.put_task(db, meta, t["task_checksum"])
        store.put_trial(db, exp_id, aid, t)
        n += 1
    store.put_job(db, (jr or {}).get("id") or job_dir.name, exp_id, job_dir.name, job_dir, harbor_config, jr,
                  (run_info or {}).get("exit_code"), (run_info or {}).get("seconds") or 0.0)
    db.commit()
    return n


def run_experiment(exp: Experiment, resume: str | None = None, log=print) -> str:
    check_policy(exp)
    tasks = exp.task_dirs()
    started = time.strftime("%Y-%m-%dT%H-%M-%S")
    exp_id = resume or f"{exp.name}@{started}"
    exp_dir = exp.jobs_dir / exp_id.replace("@", "__")
    jobs_dir = exp_dir / "harbor-jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    db = store.connect(exp.db)
    if resume and not db.execute("SELECT 1 FROM experiments WHERE experiment_id=?", (resume,)).fetchone():
        raise ConfigError(f"unknown experiment {resume}")
    if not resume:
        prov = provenance(exp)
        store.put_experiment(db, exp_id, exp.name, exp.description, started, exp.raw, prov)
        (exp_dir / "provenance.json").write_text(json.dumps(prov, indent=1), "utf-8")
    for a in exp.agents:
        store.put_agent(db, exp_id, a)
    db.commit()
    meta = {t.name: store.task_metadata(t) for t in tasks}
    controls = write_controls(exp, tasks, exp_dir / "controls")
    jobs = plan_jobs(exp, exp_id, tasks, controls)
    (exp_dir / "plan.json").write_text(json.dumps(jobs, indent=1), "utf-8")
    log(f"experiment {exp_id}: {len(tasks)} tasks, {len(exp.agents)} agents, {len(jobs)} Harbor job(s)")
    status = "complete"
    for job in jobs:
        info = run_job(exp, job, jobs_dir, log)
        job_dir = jobs_dir / job["job_name"]
        n = ingest_job(db, exp_id, job_dir, job["agent_ids"], meta, job["config"], info) if job_dir.exists() else 0
        log(f"  {job['job_name']}: harbor exit {info['exit_code']}, {n} trials ingested, {info['seconds']} s")
        if info["exit_code"] != 0 or not _job_finished(job_dir):
            status = "incomplete"
    store.number_attempts(db, exp_id)
    store.finish_experiment(db, exp_id, time.strftime("%Y-%m-%dT%H-%M-%S"), status)
    log(f"experiment {exp_id}: {status}; database {exp.db}")
    return exp_id

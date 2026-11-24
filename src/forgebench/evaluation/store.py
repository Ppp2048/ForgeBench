"""SQLite results database.

One database holds any number of experiments. Each trial row keeps its Harbor ids (trial id, trial name, job id),
the task version (Harbor's task checksum), the agent (id from the experiment, Harbor name or import path, version,
model, kwargs), the reward and its validity, the ForgeBench verifier breakdown, timings, tokens and cost, and the
paths of its logs and trajectory. Raw Harbor results stay in Harbor's job directories; the database indexes them.
Ingest is idempotent (keyed by Harbor's trial id).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from . import DB_SCHEMA_VERSION

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS experiments (
  experiment_id TEXT PRIMARY KEY,         -- <name>@<started>
  name TEXT NOT NULL, description TEXT, started_at TEXT, finished_at TEXT, status TEXT,
  config_json TEXT, provenance_json TEXT
);
CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY, experiment_id TEXT, job_name TEXT, job_dir TEXT, harbor_config_json TEXT,
  harbor_result_json TEXT, exit_code INTEGER, seconds REAL
);
CREATE TABLE IF NOT EXISTS tasks (
  task_name TEXT, task_checksum TEXT, path TEXT, repository TEXT, commit_sha TEXT, feature_id TEXT,
  feature_name TEXT, language TEXT, category TEXT, family TEXT, required_feature INTEGER,
  required_regression INTEGER, mutation_score REAL, spec_review TEXT, metadata_json TEXT,
  PRIMARY KEY (task_name, task_checksum)
);
CREATE TABLE IF NOT EXISTS agents (
  experiment_id TEXT, agent_id TEXT, harbor_name TEXT, import_path TEXT, model TEXT, role TEXT, expect TEXT,
  deterministic INTEGER, attempts INTEGER, kwargs_json TEXT,
  PRIMARY KEY (experiment_id, agent_id)
);
CREATE TABLE IF NOT EXISTS trials (
  trial_id TEXT PRIMARY KEY, experiment_id TEXT, job_id TEXT, trial_name TEXT, agent_id TEXT,
  task_name TEXT, task_checksum TEXT, attempt INTEGER,
  agent_name TEXT, agent_import_path TEXT, agent_version TEXT, model TEXT,
  reward REAL, reward_valid INTEGER, outcome TEXT, category TEXT, regression_failed INTEGER, reason TEXT,
  exception_type TEXT, exception_message TEXT, verifier_error TEXT,
  feature_passed INTEGER, feature_total INTEGER, regression_passed INTEGER, regression_total INTEGER,
  tests_reported INTEGER,
  started_at TEXT, finished_at TEXT, total_sec REAL, env_setup_sec REAL, agent_setup_sec REAL, agent_sec REAL,
  verifier_sec REAL, n_input_tokens INTEGER, n_cache_tokens INTEGER, n_output_tokens INTEGER, cost_usd REAL,
  control_json TEXT, trial_dir TEXT, trajectory_path TEXT
);
CREATE INDEX IF NOT EXISTS trials_exp ON trials (experiment_id, agent_id, task_name);
CREATE TABLE IF NOT EXISTS failing_tests (trial_id TEXT, kind TEXT, test TEXT, outcome TEXT, message TEXT);
CREATE INDEX IF NOT EXISTS failing_trial ON failing_tests (trial_id);
CREATE TABLE IF NOT EXISTS annotations (     -- manual labels, e.g. category 'architecture'
  trial_id TEXT, category TEXT, note TEXT, author TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

TRIAL_COLS = ["trial_id", "experiment_id", "job_id", "trial_name", "agent_id", "task_name", "task_checksum",
              "attempt", "agent_name", "agent_import_path", "agent_version", "model", "reward", "reward_valid",
              "outcome", "category", "regression_failed", "reason", "exception_type", "exception_message",
              "verifier_error", "feature_passed", "feature_total", "regression_passed", "regression_total",
              "tests_reported", "started_at", "finished_at", "total_sec", "env_setup_sec", "agent_setup_sec",
              "agent_sec", "verifier_sec", "n_input_tokens", "n_cache_tokens", "n_output_tokens", "cost_usd",
              "control_json", "trial_dir", "trajectory_path"]


def connect(path: Path | str) -> sqlite3.Connection:
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path))
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    cols = {r[1] for r in db.execute("PRAGMA table_info(failing_tests)")}
    for c in ("outcome", "message"):                       # databases created before these columns
        if c not in cols:
            db.execute(f"ALTER TABLE failing_tests ADD COLUMN {c} TEXT")
    db.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(DB_SCHEMA_VERSION),))
    db.commit()
    return db


def put_experiment(db, experiment_id: str, name: str, description: str, started_at: str, config: dict,
                   provenance: dict, status: str = "running") -> None:
    db.execute("INSERT OR REPLACE INTO experiments VALUES (?,?,?,?,?,?,?,?)",
               (experiment_id, name, description, started_at, None, status, json.dumps(config),
                json.dumps(provenance)))
    db.commit()


def finish_experiment(db, experiment_id: str, finished_at: str, status: str) -> None:
    db.execute("UPDATE experiments SET finished_at=?, status=? WHERE experiment_id=?",
               (finished_at, status, experiment_id))
    db.commit()


def put_agent(db, experiment_id: str, a) -> None:
    db.execute("INSERT OR REPLACE INTO agents VALUES (?,?,?,?,?,?,?,?,?,?)",
               (experiment_id, a.id, a.name, a.import_path, a.model, a.role, a.expect, int(a.deterministic),
                a.attempts, json.dumps(a.kwargs, sort_keys=True)))


def task_metadata(task_dir: Path) -> dict:
    """ForgeBench metadata of an exported Harbor task (forgebench.json + task.toml [metadata])."""
    import tomllib
    task_dir = Path(task_dir)
    fb = json.loads((task_dir / "forgebench.json").read_text("utf-8")) if (task_dir / "forgebench.json").exists() else {}
    md = tomllib.loads((task_dir / "task.toml").read_text("utf-8")).get("metadata", {})
    val = fb.get("validation") or {}
    req = val.get("required_tests") or {}
    feat = fb.get("feature") or {}
    return {
        "task_name": task_dir.name, "path": str(task_dir),
        "repository": (fb.get("repository") or {}).get("url") or md.get("repository"),
        "commit_sha": (fb.get("repository") or {}).get("commit") or md.get("commit"),
        "feature_id": feat.get("id") or md.get("feature_id"), "feature_name": feat.get("name"),
        "language": md.get("language"), "category": feat.get("pattern") or md.get("pattern"),
        "family": feat.get("family"), "required_feature": req.get("feature"),
        "required_regression": req.get("regression"),
        "mutation_score": val.get("mutation_score", md.get("mutation_score")),
        "spec_review": (fb.get("governance") or {}).get("spec_review") or md.get("spec_review"),
    }


def put_task(db, meta: dict, checksum: str | None) -> None:
    db.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (meta["task_name"], checksum, meta.get("path"), meta.get("repository"), meta.get("commit_sha"),
                meta.get("feature_id"), meta.get("feature_name"), meta.get("language"), meta.get("category"),
                meta.get("family"), meta.get("required_feature"), meta.get("required_regression"),
                meta.get("mutation_score"), meta.get("spec_review"), json.dumps(meta)))


def put_job(db, job_id: str, experiment_id: str, job_name: str, job_dir: Path, harbor_config: dict,
            harbor_result: dict | None, exit_code: int | None, seconds: float) -> None:
    db.execute("INSERT OR REPLACE INTO jobs VALUES (?,?,?,?,?,?,?,?)",
               (job_id, experiment_id, job_name, str(job_dir), json.dumps(harbor_config),
                json.dumps(harbor_result) if harbor_result else None, exit_code, seconds))


def put_trial(db, experiment_id: str, agent_id: str, t: dict) -> None:
    row = {**t, "experiment_id": experiment_id, "agent_id": agent_id,
           "reward_valid": None if t.get("reward_valid") is None else int(bool(t["reward_valid"])),
           "regression_failed": int(bool(t.get("regression_failed"))),
           "control_json": json.dumps(t["control"]) if t.get("control") else None, "attempt": t.get("attempt")}
    db.execute(f"INSERT OR REPLACE INTO trials ({','.join(TRIAL_COLS)}) VALUES ({','.join('?' * len(TRIAL_COLS))})",
               [row.get(c) for c in TRIAL_COLS])
    db.execute("DELETE FROM failing_tests WHERE trial_id=?", (t["trial_id"],))
    db.executemany("INSERT INTO failing_tests VALUES (?,?,?,?,?)",
                   [(t["trial_id"], f["kind"], f["test"], f.get("outcome"), f.get("message"))
                    for f in t.get("failing_tests") or []])


def number_attempts(db, experiment_id: str) -> None:
    """attempt = 1..n per (agent, task), in start order (Harbor does not number attempts)."""
    rows = db.execute("SELECT trial_id, agent_id, task_name FROM trials WHERE experiment_id=? "
                      "ORDER BY agent_id, task_name, started_at, trial_id", (experiment_id,)).fetchall()
    n, last = 0, None
    for r in rows:
        key = (r["agent_id"], r["task_name"])
        n = n + 1 if key == last else 1
        last = key
        db.execute("UPDATE trials SET attempt=? WHERE trial_id=?", (n, r["trial_id"]))
    db.commit()


def trials(db, experiments: list[str] | None = None) -> list[dict]:
    q = ("SELECT t.*, k.language, k.category AS task_category, k.family, a.role, a.expect, a.deterministic "
         "FROM trials t LEFT JOIN tasks k ON k.task_name=t.task_name AND k.task_checksum=t.task_checksum "
         "LEFT JOIN agents a ON a.experiment_id=t.experiment_id AND a.agent_id=t.agent_id")
    args: list = []
    if experiments:
        q += f" WHERE t.experiment_id IN ({','.join('?' * len(experiments))})"
        args = list(experiments)
    rows = [dict(r) for r in db.execute(q + " ORDER BY t.agent_id, t.task_name, t.attempt", args)]
    fails: dict[str, list] = {}
    for f in db.execute("SELECT * FROM failing_tests"):
        fails.setdefault(f["trial_id"], []).append({"kind": f["kind"], "test": f["test"], "outcome": f["outcome"],
                                                    "message": f["message"]})
    ann: dict[str, list] = {}
    for a in db.execute("SELECT * FROM annotations"):
        ann.setdefault(a["trial_id"], []).append(dict(a))
    for r in rows:
        r["failing_tests"] = fails.get(r["trial_id"], [])
        r["annotations"] = ann.get(r["trial_id"], [])
        r["control"] = json.loads(r["control_json"]) if r.get("control_json") else None
    return rows


def annotate(db, trial_id: str, category: str, note: str = "", author: str = "") -> None:
    if not db.execute("SELECT 1 FROM trials WHERE trial_id=?", (trial_id,)).fetchone():
        raise KeyError(f"unknown trial {trial_id}")
    db.execute("INSERT INTO annotations (trial_id, category, note, author) VALUES (?,?,?,?)",
               (trial_id, category, note, author))
    db.commit()

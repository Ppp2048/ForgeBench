"""Experiment definition (TOML) and its validation.

An experiment = a validated Harbor task set x a list of agents x attempts, plus the calibration bands and feedback
thresholds used to analyse it. Example: configs/experiments/phase6-controls.toml.

Model policy (Phase 4.5 D2, Phase 6 approvals): only free agents run unless the config sets
`[policy] allow_model_calls = true` *and* the environment variable FORGEBENCH_ALLOW_MODEL_CALLS=1 is set. Even
then Harbor gets only the variables named in `[policy] pass_env`; everything credential-like is stripped.
"""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

FREE_HARBOR_AGENTS = {"oracle", "nop"}
CONTROL_MODULE = "forgebench.evaluation.control_agents:"
ROLES = {"baseline", "control", "candidate"}

DEFAULT_BANDS = [            # success rate of the calibration population -> difficulty
    {"name": "trivial", "min": 0.90, "max": 1.00},
    {"name": "easy", "min": 0.70, "max": 0.90},
    {"name": "medium", "min": 0.40, "max": 0.70},
    {"name": "hard", "min": 0.15, "max": 0.40},
    {"name": "very-hard", "min": 0.00, "max": 0.15},
]
DEFAULT_FEEDBACK = {
    "too_easy": 0.90,           # Wilson lower bound of the population success rate at or above -> too easy
    "too_hard": 0.10,           # Wilson upper bound at or below -> too hard
    "min_spread": 0.20,         # best - worst agent success rate below this (>= 2 agents) -> non-distinguishing
    "ambiguous_min_agents": 2,  # the same single feature test is the only failure for >= this many agents
}


class ConfigError(ValueError):
    pass


@dataclass
class AgentSpec:
    id: str
    name: str | None = None
    import_path: str | None = None
    model: str | None = None
    kwargs: dict = field(default_factory=dict)
    attempts: int = 1
    tasks: list[str] = field(default_factory=list)
    role: str = "candidate"
    expect: str | None = None            # "pass" | "fail" for controls/baselines with a known outcome
    deterministic: bool = False
    agent_timeout_sec: float | None = None
    env: dict = field(default_factory=dict)

    @property
    def free(self) -> bool:
        """Cannot call a model: Harbor's oracle/nop or a ForgeBench control agent, with no model set."""
        if self.model:
            return False
        if self.import_path:
            return self.import_path.startswith(CONTROL_MODULE)
        return self.name in FREE_HARBOR_AGENTS

    @property
    def label(self) -> str:
        return self.import_path or self.name or "?"

    def harbor(self) -> dict:
        """Harbor AgentConfig (JSON)."""
        d: dict = {"kwargs": dict(self.kwargs)}
        if self.import_path:
            d["import_path"] = self.import_path
        else:
            d["name"] = self.name
        if self.model:
            d["model_name"] = self.model
        if self.agent_timeout_sec:
            d["override_timeout_sec"] = float(self.agent_timeout_sec)
        if self.env:
            d["env"] = dict(self.env)
        return d


@dataclass
class Experiment:
    name: str
    tasks_dir: Path
    jobs_dir: Path
    db: Path
    agents: list[AgentSpec]
    description: str = ""
    tasks: list[str] = field(default_factory=list)
    packages_dir: Path | None = None
    n_concurrent: int = 2
    timeout_multiplier: float = 1.0
    calibration_agents: list[str] = field(default_factory=list)
    confidence: float = 0.95
    min_samples: int = 10
    bands: list[dict] = field(default_factory=lambda: [dict(b) for b in DEFAULT_BANDS])
    feedback: dict = field(default_factory=lambda: dict(DEFAULT_FEEDBACK))
    allow_model_calls: bool = False
    pass_env: list[str] = field(default_factory=list)
    source: Path | None = None
    raw: dict = field(default_factory=dict)

    def task_dirs(self) -> list[Path]:
        all_tasks = sorted(p for p in self.tasks_dir.iterdir() if (p / "task.toml").exists())
        if self.tasks:
            known = {p.name for p in all_tasks}
            missing = [t for t in self.tasks if t not in known]
            if missing:
                raise ConfigError(f"tasks not found in {self.tasks_dir}: {missing}")
            all_tasks = [p for p in all_tasks if p.name in self.tasks]
        if not all_tasks:
            raise ConfigError(f"no Harbor tasks in {self.tasks_dir}")
        return all_tasks

    def agent(self, agent_id: str) -> AgentSpec:
        for a in self.agents:
            if a.id == agent_id:
                return a
        raise KeyError(agent_id)

    def population(self) -> list[str]:
        """Agents whose results calibrate difficulty: configured, else every candidate, else every control."""
        if self.calibration_agents:
            return list(self.calibration_agents)
        cands = [a.id for a in self.agents if a.role == "candidate"]
        return cands or [a.id for a in self.agents if a.role == "control"]


def _path(v, base: Path) -> Path:
    p = Path(os.path.expandvars(str(v)))
    return p if p.is_absolute() else (base / p).resolve()


def load(path: str | Path) -> Experiment:
    path = Path(path)
    raw = tomllib.loads(path.read_text("utf-8"))
    return from_dict(raw, base=path.parent, source=path)


def from_dict(raw: dict, base: Path = Path("."), source: Path | None = None) -> Experiment:
    e = raw.get("experiment") or {}
    for k in ("name", "tasks_dir", "jobs_dir", "db"):
        if not e.get(k):
            raise ConfigError(f"[experiment] {k} is required")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", e["name"]):
        raise ConfigError("experiment name: letters, digits, . _ - only")
    agents = []
    for a in raw.get("agents") or []:
        a = dict(a)
        if "model" not in a and "model_name" in a:
            a["model"] = a.pop("model_name")
        unknown = set(a) - set(AgentSpec.__dataclass_fields__)
        if unknown:
            raise ConfigError(f"agent {a.get('id')}: unknown keys {sorted(unknown)}")
        spec = AgentSpec(**a)
        if not spec.id or not re.fullmatch(r"[A-Za-z0-9._-]+", spec.id):
            raise ConfigError(f"agent id {spec.id!r}: letters, digits, . _ - only")
        if bool(spec.name) == bool(spec.import_path):
            raise ConfigError(f"agent {spec.id}: set exactly one of name / import_path")
        if spec.role not in ROLES:
            raise ConfigError(f"agent {spec.id}: role must be one of {sorted(ROLES)}")
        if spec.expect not in (None, "pass", "fail"):
            raise ConfigError(f"agent {spec.id}: expect must be 'pass' or 'fail'")
        if spec.attempts < 1:
            raise ConfigError(f"agent {spec.id}: attempts must be >= 1")
        agents.append(spec)
    if not agents:
        raise ConfigError("at least one [[agents]] entry is required")
    ids = [a.id for a in agents]
    if len(ids) != len(set(ids)):
        raise ConfigError("agent ids must be unique")
    cal = raw.get("calibration") or {}
    pol = raw.get("policy") or {}
    exp = Experiment(
        name=e["name"], description=e.get("description", ""),
        tasks_dir=_path(e["tasks_dir"], base), jobs_dir=_path(e["jobs_dir"], base), db=_path(e["db"], base),
        tasks=list(e.get("tasks") or []),
        packages_dir=_path(e["packages_dir"], base) if e.get("packages_dir") else None,
        n_concurrent=int(e.get("n_concurrent", 2)), timeout_multiplier=float(e.get("timeout_multiplier", 1.0)),
        agents=agents, calibration_agents=list(cal.get("agents") or []),
        confidence=float(cal.get("confidence", 0.95)), min_samples=int(cal.get("min_samples", 10)),
        bands=[dict(b) for b in (cal.get("bands") or DEFAULT_BANDS)],
        feedback={**DEFAULT_FEEDBACK, **(raw.get("feedback") or {})},
        allow_model_calls=bool(pol.get("allow_model_calls", False)), pass_env=list(pol.get("pass_env") or []),
        source=source, raw=raw)
    for a in exp.calibration_agents:
        if a not in ids:
            raise ConfigError(f"[calibration] agents: unknown agent {a}")
    check_bands(exp.bands)
    if not 0.5 < exp.confidence < 1:
        raise ConfigError("[calibration] confidence must be in (0.5, 1)")
    return exp


def check_bands(bands: list[dict]) -> None:
    """Bands must be named, inside [0, 1], and together cover [0, 1] without gaps or overlaps."""
    if not bands:
        raise ConfigError("at least one difficulty band is required")
    for b in bands:
        if not b.get("name") or not (0 <= b["min"] < b["max"] <= 1):
            raise ConfigError(f"bad band {b}")
    s = sorted(bands, key=lambda b: b["min"])
    if s[0]["min"] != 0 or s[-1]["max"] != 1 or any(abs(x["max"] - y["min"]) > 1e-9 for x, y in zip(s, s[1:])):
        raise ConfigError("difficulty bands must cover [0, 1] without gaps or overlaps")


def check_policy(exp: Experiment, environ: dict | None = None) -> None:
    """Refuse model-capable agents unless model calls were explicitly allowed (config + environment)."""
    environ = os.environ if environ is None else environ
    paid = [a.id for a in exp.agents if not a.free]
    if not paid:
        return
    if not exp.allow_model_calls or environ.get("FORGEBENCH_ALLOW_MODEL_CALLS") != "1":
        raise ConfigError(
            f"agents {paid} may call a model. Model calls need approval: set [policy] allow_model_calls = true "
            "in the experiment and FORGEBENCH_ALLOW_MODEL_CALLS=1 in the environment.")

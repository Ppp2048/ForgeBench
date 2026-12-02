"""Read one Harbor trial directory and classify its outcome.

Agent failures are separated from infrastructure failures with Harbor's own error policy: Harbor stores
`reward_valid` in every trial result (from `harbor.models.trial.error_policy`). An invalid reward (environment
build/start failures, verifier crashes, model-API outages, cancellations) is infrastructure: excluded from success
rates and reported separately. A valid reward with an exception (agent timeout, non-zero exit, context overflow,
crash of the agent) is the agent's failure.

Failure categories (one primary category per failed trial):

  implementation        the suite did not run: the build broke or no test was reported
  missing-requirements  no feature test passed beyond those already passing on the starting code
  edge-cases            some, not all, feature tests passed (partial implementation)
  regression            every feature test passed but existing behaviour broke
  timeout               Harbor's agent timeout fired
  tool-use              the agent itself failed (non-zero exit, crash, context/output limits, refusal)
  environment           infrastructure (reward invalid): build, start, verifier or provider failure
  unknown               reward 0 with no explanation in the verifier output
  architecture          never assigned automatically (needs judgement): a manual annotation in the database

`regression_failed` is recorded for every trial where any regression test failed, whatever the primary category.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

AGENT_TIMEOUT = {"AgentTimeoutError"}
CATEGORIES = ["implementation", "missing-requirements", "edge-cases", "regression", "timeout", "tool-use",
              "environment", "unknown", "architecture"]
# Harbor 0.27 error policy, for result files written before `reward_valid` existed (copied, not imported:
# this code runs outside Harbor's venv). Exception types not listed are "valid reward" in Harbor too.
INVALID_REWARD = {
    "EnvironmentStartTimeoutError", "SandboxBuildFailedError", "AgentSetupTimeoutError", "HealthcheckError",
    "SandboxLikelyOutOfMemoryError", "MemoryLimitExceededError", "SSHAccessError", "RuntimeRequestError",
    "AddTestsDirError", "DownloadVerifierDirError", "ApiError", "ApiRateLimitError", "ApiInternalServerError",
    "ApiOverloadedError", "ApiConnectionClosedError", "ApiResponseStalledError", "UnknownApiError",
    "NetworkConnectionError", "ApiConnectionError", "ApiUsageLimitError", "RateLimitError", "InternalServerError",
    "ServiceUnavailableError", "APIConnectionError", "APIError", "Timeout", "UnsupportedModelParametersError",
    "BadRequestError", "UnprocessableEntityError", "UnsupportedParamsError", "APIResponseValidationError",
    "BudgetExceededError", "VerifierTimeoutError", "RewardFileNotFoundError", "RewardFileEmptyError",
    "VerifierOutputParseError", "AgentAuthenticationError", "ModelNotFoundError", "ApiProviderResourceNotFoundError",
    "AgentVersionTooOldError", "AuthenticationError", "PermissionDeniedError", "NotFoundError", "CancelledError",
}
VERIFIER_FAULT = ("the grader failed", "unexpected error at line")   # our test.sh's own failures
CONTROL_STAGING_PREFIX = "copying files into /app failed (exit "


def _ts(v: str | None) -> datetime | None:
    if not v:
        return None
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def _secs(block: dict | None) -> float | None:
    if not block:
        return None
    a, b = _ts(block.get("started_at")), _ts(block.get("finished_at"))
    return round((b - a).total_seconds(), 3) if a and b else None


def _read_json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def _failing(kind: str, x) -> dict:
    """A grader `not_passed` entry ({test, outcome, message}; plain names from older graders)."""
    if isinstance(x, dict):
        return {"kind": kind, "test": x.get("test"), "outcome": x.get("outcome"),
                "message": (x.get("message") or "")[:1000] or None}
    return {"kind": kind, "test": str(x), "outcome": None, "message": None}


def _fail_to_pass(task_path: str | None) -> int | None:
    """Feature tests that fail on the starting code (the rest already pass there and show no progress)."""
    if not task_path:
        return None
    fb = _read_json(Path(task_path) / "forgebench.json") or {}
    v = (fb.get("validation") or {}).get("fail_to_pass")
    return int(v) if isinstance(v, int) else None


def parse_trial(trial_dir: Path) -> dict | None:
    """Everything the database keeps about one trial, or None if Harbor wrote no result."""
    trial_dir = Path(trial_dir)
    r = _read_json(trial_dir / "result.json")
    if r is None:
        return None
    cfg = r.get("config") or {}
    acfg = cfg.get("agent") or {}
    info = r.get("agent_info") or {}
    ares = r.get("agent_result") or {}
    exc = r.get("exception_info") or {}
    rewards = (r.get("verifier_result") or {}).get("rewards") or {}
    v = _read_json(trial_dir / "verifier" / "forgebench" / "result.json")
    verr = trial_dir / "verifier" / "forgebench" / "verifier-error.txt"
    control = _read_json(trial_dir / "agent" / "control.json")
    traj = trial_dir / "agent" / "trajectory.json"
    t = {
        "trial_id": r["id"],
        "trial_name": r.get("trial_name"),
        "job_id": cfg.get("job_id"),
        "task_name": r.get("task_name"),
        "task_path": ((r.get("task_id") or {}).get("path")),
        "task_checksum": r.get("task_checksum"),
        "agent_name": info.get("name") or acfg.get("name"),
        "agent_import_path": acfg.get("import_path"),
        "agent_version": info.get("version"),
        "agent_kwargs": acfg.get("kwargs") or {},
        "model": acfg.get("model_name") or ((info.get("model_info") or {}).get("name")),
        "reward": rewards.get("reward"),
        "reward_valid": r.get("reward_valid"),
        "exception_type": exc.get("exception_type"),
        "exception_message": (str(exc.get("exception_message"))[:2000] if exc else None),
        "started_at": r.get("started_at"),
        "finished_at": r.get("finished_at"),
        "total_sec": _secs(r),
        "env_setup_sec": _secs(r.get("environment_setup")),
        "agent_setup_sec": _secs(r.get("agent_setup")),
        "agent_sec": _secs(r.get("agent_execution")),
        "verifier_sec": _secs(r.get("verifier")),
        "n_input_tokens": ares.get("n_input_tokens"),
        "n_cache_tokens": ares.get("n_cache_tokens"),
        "n_output_tokens": ares.get("n_output_tokens"),
        "cost_usd": ares.get("cost_usd"),
        "feature_passed": None, "feature_total": None, "regression_passed": None, "regression_total": None,
        "tests_reported": None, "failing_tests": [],
        "verifier_error": verr.read_text("utf-8", "replace").strip()[:2000] if verr.exists() else None,
        "control": control,
        "trial_dir": str(trial_dir),
        "trajectory_path": str(traj) if traj.exists() else None,
        "verifier_environment_mode": r.get("verifier_environment_mode"),
    }
    if v:
        f, g = v.get("feature") or {}, v.get("regression") or {}
        t.update(feature_passed=f.get("passed"), feature_total=f.get("total"), regression_passed=g.get("passed"),
                 regression_total=g.get("total"), tests_reported=v.get("tests_reported"))
        t["failing_tests"] = [_failing(kind, x) for kind, grp in (("feature", f), ("regression", g))
                              for x in grp.get("not_passed") or []]
    if t["reward_valid"] is None:      # older Harbor: derive from the error policy
        t["reward_valid"] = t["reward"] is not None and t["exception_type"] not in INVALID_REWARD
    # The trusted scripted fixture never reached the application under test.
    # Harbor may still return a reward for the unchanged tree, which is not a valid control result.
    if _control_staging_fault(t):
        t["reward_valid"] = False
    t["feature_fail_to_pass"] = _fail_to_pass(t.get("task_path"))
    t.update(classify(t))
    return t


def _control_staging_fault(t: dict) -> bool:
    if t.get("agent_name") != "forgebench-control":
        return False
    exc = t.get("exception_type")
    return (exc == "ControlStagingError"
            or (exc == "RuntimeError"
                and (t.get("exception_message") or "").startswith(CONTROL_STAGING_PREFIX)))


def classify(t: dict) -> dict:
    """outcome (pass / fail / infrastructure), primary failure category, regression flag."""
    reg_failed = bool(t.get("regression_total") and (t.get("regression_passed") or 0) < t["regression_total"])
    exc = t.get("exception_type")
    verr = (t.get("verifier_error") or "")
    if _control_staging_fault(t):
        return {"outcome": "infrastructure", "category": "environment", "regression_failed": False,
                "reason": "ForgeBench scripted control failed while staging fixture files"}
    if not t.get("reward_valid") or t.get("reward") is None:
        return {"outcome": "infrastructure", "category": "environment", "regression_failed": False,
                "reason": f"{exc or 'no reward'}: reward not valid (Harbor error policy)"}
    if any(s in verr for s in VERIFIER_FAULT):
        return {"outcome": "infrastructure", "category": "environment", "regression_failed": False,
                "reason": f"verifier fault: {verr[:200]}"}
    if t["reward"] >= 1:
        return {"outcome": "pass", "category": None, "regression_failed": False, "reason": None}
    fp, ft = t.get("feature_passed"), t.get("feature_total")
    if exc in AGENT_TIMEOUT:
        cat, why = "timeout", f"{exc}"
    elif exc:
        cat, why = "tool-use", f"agent failed: {exc}"
    elif not t.get("tests_reported"):
        cat, why = "implementation", (verr[:200] or "no test reported: the build or the test run failed")
    elif ft and fp <= ft - (t.get("feature_fail_to_pass") or ft):
        # no feature test passed beyond those that already pass on the starting code
        cat, why = "missing-requirements", f"feature {fp}/{ft} (no progress over the starting code)"
    elif ft and fp < ft:
        cat, why = "edge-cases", f"feature {fp}/{ft}"
    elif reg_failed:
        cat, why = "regression", f"regression {t.get('regression_passed')}/{t.get('regression_total')}"
    else:
        cat, why = "unknown", "reward 0 with every required test passing"
    if exc and t.get("tests_reported"):
        why += f"; feature {fp}/{ft}"
    return {"outcome": "fail", "category": cat, "regression_failed": reg_failed, "reason": why}

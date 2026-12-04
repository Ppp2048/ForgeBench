"""Local dashboard for the pinned Click static analysis workflow."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import mimetypes
import math
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "web" / "dist"
SSD = Path("/Volumes/ForgeBenchRuns")
RUNS = SSD / "runs" / "dashboard-analysis"
CHECKOUT = SSD / "runs" / "forgebench-team-handoff.pBoldM" / "replay" / "click-track1.wMq5lN" / "click"
SAVED = SSD / "runs" / "click-final-source.7jrx5jus" / "handoff-audit.json"
SAVED_SHA256 = "2fd93df4468186d5da9efb4c58de3f837e75182df3891b07f3e0476d8474a2d1"
TRUSTED_MANIFEST = ROOT / "web" / "trusted-audits.json"
TRUSTED_MANIFEST_SHA256 = "9316f59ad288b2cd2b7225db810880bfe29d8fa9a8adc182011b1b2eb4d1c00c"
COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
REPO_URL = "https://github.com/pallets/click"
JOB_PATTERN = re.compile(r"run-[0-9a-f]{32}\Z")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def storage_ready() -> bool:
    try:
        return SSD.is_dir() and SSD.stat().st_dev != Path("/").stat().st_dev
    except OSError:
        return False


def preflight() -> tuple[bool, str]:
    if not storage_ready():
        return False, "Connect the ForgeBenchRuns SSD."
    if not CHECKOUT.joinpath(".git").is_dir():
        return False, "The pinned Click checkout is unavailable."
    try:
        if shutil.disk_usage("/").free < 7 * 1024 ** 3:
            return False, "At least 7 GiB of internal free space is required."
    except OSError:
        return False, "Internal free space could not be checked."
    try:
        if os.statvfs(SSD).f_flag & os.ST_RDONLY:
            return False, "The ForgeBenchRuns volume is read-only; use captured evidence."
    except OSError:
        return False, "The ForgeBenchRuns volume write status could not be checked."
    try:
        result = subprocess.run(
            ["git", "-C", str(CHECKOUT), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True, timeout=10,
        )
        status = subprocess.run(
            ["git", "-C", str(CHECKOUT), "status", "--porcelain"],
            capture_output=True, text=True, check=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False, "The Click checkout could not be checked."
    if result.stdout.strip() != COMMIT or status.stdout.strip():
        return False, "The pinned Click checkout has changed."
    return True, ""


def save_state(directory: Path, state: dict) -> None:
    temporary = directory / "state.tmp"
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    temporary.replace(directory / "state.json")


def locked_file():
    RUNS.mkdir(parents=True, exist_ok=True)
    if RUNS.resolve().parent != (SSD / "runs").resolve():
        raise ValueError("Invalid run directory")
    descriptor = os.open(RUNS / ".active.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(descriptor)
        return None
    return descriptor


def run_worker(job_id: str, lock_fd: int) -> None:
    try:
        _run_worker(job_id, lock_fd)
    finally:
        os.close(lock_fd)


def _run_worker(job_id: str, lock_fd: int) -> None:
    directory = RUNS / job_id
    state = json.loads((directory / "state.json").read_text(encoding="utf-8"))
    state["status"] = "running"
    save_state(directory, state)
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TMPDIR": str(SSD / "tmp"),
           "PYTHONDONTWRITEBYTECODE": "1"}
    commands = [
        [sys.executable, "-m", "forgebench.cli", "intel", "analyze", str(CHECKOUT),
         "--ref", COMMIT, "--out", str(directory / "intel"), "--validate"],
        [sys.executable, "-m", "forgebench.cli", "discover", "run", str(directory / "intel"),
         "--repo", str(CHECKOUT), "--out", str(directory / "discover")],
        [sys.executable, "-m", "forgebench.cli", "discover", "validate", str(directory / "discover")],
    ]
    try:
        with (directory / "output.log").open("w", encoding="utf-8") as log:
            for command in commands:
                subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                               check=True, timeout=600, pass_fds=(lock_fd,))
        data = json.loads((directory / "discover" / "features.json").read_text(encoding="utf-8"))
        summary = data["data"]["summary"]
        state.update(status="succeeded", summary=f"{summary['candidates_generated']} candidates identified.",
                     report={"candidate_count": summary["candidates_generated"],
                             "selected_count": summary["by_status"]["selected"]})
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        state.update(status="failed", summary=f"Analysis did not complete: {type(error).__name__}.")
    finally:
        state["finished_at"] = now()
        save_state(directory, state)


def trusted_audit_hashes() -> set[str]:
    """Load only a preauthorized, hash-anchored fixed-path allowlist.

    A missing or altered manifest cannot add trust; the original audit remains pinned.
    """
    trusted = {SAVED_SHA256}
    try:
        contents = TRUSTED_MANIFEST.read_bytes()
        if hashlib.sha256(contents).hexdigest() != TRUSTED_MANIFEST_SHA256:
            return trusted
        index = json.loads(contents)
        if (not isinstance(index, dict) or set(index) != {"version", "sha256"}
                or index["version"] != 1 or not isinstance(index["sha256"], list)
                or len(index["sha256"]) > 32
                or any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                       for value in index["sha256"])):
            return trusted
        trusted.update(index["sha256"])
    except (OSError, ValueError, TypeError):
        pass
    return trusted


def saved_runs() -> list[dict]:
    if not SAVED.is_file():
        return []
    try:
        content = SAVED.read_bytes()
        audit_hash = hashlib.sha256(content).hexdigest()
        if audit_hash not in trusted_audit_hashes():
            return []
        data = json.loads(content)
        if not isinstance(data, dict) or data.get("input_commit") != COMMIT:
            return []
        packages = data["packages"]
        if (not isinstance(packages, list) or not 1 <= len(packages) <= 50
                or type(data["technical_packages_verified"]) is not int
                or data["technical_packages_verified"] != len(packages)
                or type(data["trials_verified"]) is not int
                or type(data["infrastructure_errors"]) is not int
                or data["infrastructure_errors"] < 0):
            return []
        ids = set()
        trial_count = 0
        for package in packages:
            feature = package["feature"]
            trials = package["trials"]
            if (not isinstance(feature, str) or not re.fullmatch(r"F-[A-Za-z0-9_-]{1,80}", feature)
                    or feature in ids or not isinstance(trials, list) or not 1 <= len(trials) <= 50):
                return []
            ids.add(feature)
            cases = set()
            for trial in trials:
                case = trial["case"]
                reward = trial["reward"]
                counts = trial["test_counts"]
                if (not isinstance(case, str) or not case or len(case) > 100 or case in cases
                        or type(reward) not in (int, float) or not math.isfinite(reward) or not 0 <= reward <= 1
                        or not isinstance(counts, dict)
                        or type(counts["tests"]) is not int or counts["tests"] < 0
                        or type(counts["skipped"]) is not int or not 0 <= counts["skipped"] <= counts["tests"]
                        or type(trial["feature_passes"]) is not int or trial["feature_passes"] < 0
                        or type(trial["regression_passes"]) is not int or trial["regression_passes"] < 0
                        or trial["feature_passes"] + trial["regression_passes"] > counts["tests"]):
                    return []
                cases.add(case)
            trial_count += len(trials)
        if trial_count != data["trials_verified"]:
            return []
        package_rewards = [
            {
                "id": package["feature"],
                "task_id": package.get("task") if isinstance(package.get("task"), str)
                           and re.fullmatch(r"[A-Za-z0-9_-]{1,160}", package["task"]) else None,
                "export_digest": package.get("harbor_export_digest")
                                 if isinstance(package.get("harbor_export_digest"), str)
                                 and re.fullmatch(r"sha256:[0-9a-f]{64}", package["harbor_export_digest"])
                                 else None,
                "rewards": [trial["reward"] for trial in package["trials"]],
                "trials": [
                    {key: trial[key] for key in ("case", "reward", "feature_passes", "regression_passes", "test_counts")}
                    for trial in package["trials"]
                ],
            }
            for package in packages
        ]
        snapshot_id = audit_hash
        is_original = audit_hash == SAVED_SHA256
        return [{"id": "saved-click-validation", "preset": "click-captured", "status": "succeeded",
                 "started_at": "2026-12-02" if is_original else None,
                 "summary": "Captured Click Harbor validation from Dec 2." if is_original
                            else "Captured Click Harbor validation; capture date not recorded.",
                 "report": {"packages": data["technical_packages_verified"], "trials": data["trials_verified"],
                            "infrastructure_errors": data["infrastructure_errors"],
                            "snapshot_id": snapshot_id, "package_rewards": package_rewards}}]
    except (OSError, ValueError, KeyError, TypeError):
        return []



def evidence_snapshot_id(packages: list[dict]) -> str:
    """Identify the actual sanitized evidence used for a view plan."""
    encoded = json.dumps(packages, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


class StaleEvidence(ValueError):
    """The requested snapshot is no longer the active captured evidence."""


def open_local_model(request: Request, timeout: int):
    """Do not send a local question through environment-configured HTTP proxies."""
    return build_opener(ProxyHandler({})).open(request, timeout=timeout)


def suggest_view_plan(question: str, expected_snapshot: str) -> dict:
    """Ask the local model for a bounded view plan over known evidence only."""
    saved = saved_runs()
    if not saved:
        raise ValueError("Captured evidence is unavailable.")
    report = saved[0]["report"]
    packages = report["package_rewards"]
    snapshot = report.get("snapshot_id") or evidence_snapshot_id(packages)
    if expected_snapshot != snapshot:
        raise StaleEvidence("Evidence changed; refresh and try again.")
    known = {
        "parameters": ("F-00beaac1b4", "parameter sources and partial credit"),
        "echo": ("F-19dcac5d9c", "echo terminator and a control breaking regressions"),
        "help": ("F-901f00121d", "grouped command help"),
        "date": ("F-a9bb2a4447", "ISO date parsing"),
        "confirmation": ("F-afa48710a2", "confirmation retry budget"),
    }
    ids = {item["id"] for item in packages}
    catalog = {key: label for key, (task_id, label) in known.items() if task_id in ids}
    if not catalog:
        raise ValueError("No supported captured tasks are available.")
    allowed_components = {"summary", "matrix", "regression_comparison", "task_detail"}
    prompt = (
        'Return only JSON: {"scope":"all or one catalog key", "components":[component names]}. '
        'Allowed component names: summary, matrix, regression_comparison, task_detail. '
        'Choose one to four unique components in display order. '
        'regression_comparison and task_detail require a single task scope. '
        'For a question about an implementation breaking existing behavior, select echo '
        'and include regression_comparison and task_detail. '
        f'Catalog: {json.dumps(catalog)}. Question: {question}'
    )
    schema = {
        "type": "object", "additionalProperties": False, "required": ["scope", "components"],
        "properties": {
            "scope": {"type": "string", "enum": ["all", *catalog]},
            "components": {"type": "array", "minItems": 1, "maxItems": 4,
                           "uniqueItems": True,
                           "items": {"type": "string", "enum": sorted(allowed_components)}},
        },
    }
    payload = json.dumps({"model": "qwen2.5:3b-instruct", "prompt": prompt, "stream": False,
                          "format": schema, "options": {"temperature": 0, "num_predict": 120}}).encode()
    request = Request("http://127.0.0.1:11435/api/generate", data=payload,
                      headers={"Content-Type": "application/json"})
    with open_local_model(request, timeout=20) as response:
        raw = response.read(32769)
    if len(raw) > 32768:
        raise ValueError("Model response is too large.")
    result = json.loads(raw)
    answer = json.loads(result["response"])
    if not isinstance(answer, dict) or set(answer) != {"scope", "components"}:
        raise ValueError("The local model returned an invalid plan.")
    scope, components = answer["scope"], answer["components"]
    if not isinstance(scope, str) or (scope != "all" and scope not in catalog):
        raise ValueError("The local model selected an unknown scope.")
    if (not isinstance(components, list) or not 1 <= len(components) <= 4
            or any(not isinstance(item, str) or item not in allowed_components for item in components)
            or len(set(components)) != len(components)):
        raise ValueError("The local model selected unsupported components.")
    if scope == "all" and any(item in {"task_detail", "regression_comparison"} for item in components):
        raise ValueError("A task-specific component needs a task scope.")
    # Re-read after the potentially slow model call: a plan must never outlive its evidence.
    latest = saved_runs()
    if not latest:
        raise StaleEvidence("Evidence changed; refresh and try again.")
    latest_report = latest[0]["report"]
    latest_id = latest_report.get("snapshot_id") or evidence_snapshot_id(latest_report["package_rewards"])
    if latest_id != snapshot:
        raise StaleEvidence("Evidence changed; refresh and try again.")
    return {"snapshot": snapshot, "scope": "all" if scope == "all" else known[scope][0],
            "components": components}


def suggest_task(question: str) -> str:
    """Select an audited task using an optional loopback-only model."""
    saved = saved_runs()
    if not saved:
        raise ValueError("Captured evidence is unavailable.")
    packages = saved[0]["report"]["package_rewards"]
    names = {
        "parameters": ("F-00beaac1b4", "parameter provenance and partial-credit controls"),
        "echo": ("F-19dcac5d9c", "echo terminator and a failing regression control"),
        "help": ("F-901f00121d", "grouped command help"),
        "date": ("F-a9bb2a4447", "ISO 8601 date parsing"),
        "confirmation": ("F-afa48710a2", "confirmation retry limit and partial-credit control"),
    }
    allowed = {item["id"] for item in packages}
    catalog = {key: description for key, (feature, description) in names.items() if feature in allowed}
    prompt = (
        "Choose the catalog item that best answers the question. "
        'Return JSON with exactly one key "task". Its value must be one catalog key '
        'or "all" if the user wants an overview. '
        f"Catalog: {json.dumps(catalog)}. Question: {question}"
    )
    payload = json.dumps({
        "model": "qwen2.5:3b-instruct", "prompt": prompt, "stream": False,
        "format": "json", "options": {"temperature": 0, "num_predict": 80},
    }).encode()
    request = Request("http://127.0.0.1:11435/api/generate", data=payload,
                      headers={"Content-Type": "application/json"})
    with open_local_model(request, timeout=45) as response:
        result = json.loads(response.read(32769))
    answer = json.loads(result["response"])
    if not isinstance(answer, dict) or set(answer) != {"task"}:
        raise ValueError("The local model returned an invalid selection.")
    task = answer["task"]
    if task == "all":
        return task
    if not isinstance(task, str) or task not in catalog:
        raise ValueError("The local model selected an unknown task.")
    return names[task][0]

def runs() -> list[dict]:
    result = []
    active = False
    lock = RUNS / ".active.lock"
    if storage_ready() and lock.is_file() and not lock.is_symlink():
        try:
            fd = os.open(lock, os.O_RDWR | os.O_NOFOLLOW)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(fd, fcntl.LOCK_UN)
            except BlockingIOError:
                active = True
            finally:
                os.close(fd)
        except OSError:
            active = True
    if storage_ready() and RUNS.is_dir():
        for entry in sorted(RUNS.iterdir(), reverse=True):
            if not JOB_PATTERN.fullmatch(entry.name) or entry.is_symlink() or not entry.is_dir():
                continue
            try:
                state = json.loads((entry / "state.json").read_text(encoding="utf-8"))
                if isinstance(state, dict) and state.get("id") == entry.name and isinstance(state.get("started_at", ""), str):
                    if state.get("status") in {"queued", "running"} and not active:
                        state["status"] = "failed"
                        state["summary"] = "The analysis ended before its result was recorded."
                    result.append(state)
            except (OSError, ValueError):
                continue
    result.sort(key=lambda state: state.get("started_at", ""), reverse=True)
    return result[:30] + saved_runs()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'")
        self.end_headers()
        self.wfile.write(data)

    def json(self, status: int, data: dict) -> None:
        self.respond(status, json.dumps(data).encode(), "application/json; charset=utf-8")

    def safe_host(self) -> bool:
        return self.headers.get("Host", "") in {f"localhost:{self.server.server_port}",
                                                f"127.0.0.1:{self.server.server_port}"}

    def do_GET(self):
        if not self.safe_host():
            return self.json(403, {"error": "Invalid host."})
        path = urlsplit(self.path).path
        if path == "/api/status":
            available, reason = preflight()
            return self.json(200, {"available": available, "reason": reason,
                                   "repository": REPO_URL, "revision": COMMIT})
        if path == "/api/runs":
            return self.json(200, {"runs": runs()})
        target = (DIST / path.lstrip("/")).resolve()
        if path == "/":
            target = (DIST / "index.html").resolve()
        if not target.is_relative_to(DIST.resolve()) or not target.is_file():
            return self.json(404, {"error": "Not found."})
        self.respond(200, target.read_bytes(), mimetypes.guess_type(target)[0] or "application/octet-stream")

    def do_POST(self):
        if not self.safe_host() or self.headers.get("Origin") != f"http://{self.headers.get('Host', '')}":
            return self.json(403, {"error": "Invalid origin."})
        if self.path not in {"/api/runs", "/api/evidence-selection", "/api/evidence-plan"}:
            return self.json(404, {"error": "Not found."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1024:
                raise ValueError
            data = json.loads(self.rfile.read(length))
        except (ValueError, json.JSONDecodeError):
            return self.json(400, {"error": "Invalid request."})
        if self.path == "/api/evidence-plan":
            if (not isinstance(data, dict) or set(data) != {"question", "snapshot"}
                    or not isinstance(data["question"], str)
                    or not 1 <= len(data["question"].strip()) <= 300
                    or not isinstance(data["snapshot"], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", data["snapshot"])):
                return self.json(400, {"error": "Invalid question or evidence snapshot."})
            try:
                return self.json(200, suggest_view_plan(data["question"].strip(), data["snapshot"]))
            except StaleEvidence:
                return self.json(409, {"error": "Evidence changed; refresh and try again."})
            except (OSError, ValueError, KeyError, TypeError):
                return self.json(503, {"error": "Local model unavailable or unable to plan this view."})
        if self.path == "/api/evidence-selection":
            if (not isinstance(data, dict) or set(data) != {"question"}
                    or not isinstance(data["question"], str)
                    or not 1 <= len(data["question"].strip()) <= 300):
                return self.json(400, {"error": "Enter a question of up to 300 characters."})
            try:
                return self.json(200, {"task": suggest_task(data["question"].strip())})
            except (OSError, ValueError, KeyError, TypeError):
                return self.json(503, {"error": "Local model unavailable or unable to choose a task."})
        if data != {"preset": "click-analysis"}:
            return self.json(400, {"error": "Unsupported workflow."})
        available, reason = preflight()
        if not available:
            return self.json(409, {"error": reason})
        try:
            fd = locked_file()
            if fd is None:
                return self.json(409, {"error": "An analysis is already running."})
            job_id = "run-" + uuid.uuid4().hex
            directory = RUNS / job_id
            directory.mkdir(mode=0o700)
            state = {"id": job_id, "preset": "click-analysis", "status": "queued", "started_at": now()}
            save_state(directory, state)
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", job_id, str(fd)],
                             cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, pass_fds=(fd,))
            os.close(fd)
        except (OSError, ValueError):
            if "fd" in locals() and fd is not None:
                os.close(fd)
            return self.json(500, {"error": "Could not start analysis."})
        return self.json(202, state)


def main() -> None:
    global SAVED
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--audit", type=Path, help="Local captured audit file (still subject to the trusted hash check)")
    parser.add_argument("--worker", nargs=2, metavar=("ID", "LOCK_FD"))
    args = parser.parse_args()
    if args.audit is not None:
        SAVED = args.audit.expanduser().resolve()
    if args.worker:
        job_id, fd = args.worker
        if not JOB_PATTERN.fullmatch(job_id):
            raise SystemExit("Invalid job ID")
        run_worker(job_id, int(fd))
        return
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"ForgeBench dashboard at http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

"""Docker execution for dependency images, services and test runs.

Isolation rules (enforced here, not by callers):
* image builds are the only step with network access, and the build context contains only files the
  profile selects (lockfiles/manifests, or the clean starting tree for compiled stacks);
* every run is ``--rm`` with ``--network none`` or a per-run ``--internal`` network that only holds
  the service containers it needs (no route to the internet);
* the only host directories mounted are a disposable workspace copy (rw) and an output dir (rw);
* resource limits (memory, pids, cpus) and a wall-clock timeout apply to every run.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path


class SandboxError(RuntimeError):
    pass


def _env() -> dict:
    e = dict(os.environ)
    e["MSYS_NO_PATHCONV"] = "1"  # Git Bash on Windows rewrites /paths otherwise
    e["DOCKER_CLI_HINTS"] = "false"
    return e


def docker(args: list[str], timeout: float | None = None, check: bool = True, input_: str | None = None) -> subprocess.CompletedProcess:
    exe = shutil.which("docker")
    if not exe:
        raise SandboxError("docker CLI not found")
    p = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=_env(), input=input_)
    if check and p.returncode != 0:
        raise SandboxError(f"docker {' '.join(args[:3])} failed ({p.returncode}): {p.stderr.strip()[-2000:]}")
    return p


def available() -> bool:
    try:
        return docker(["info", "--format", "{{.OSType}}"], timeout=30, check=False).stdout.strip() == "linux"
    except Exception:
        return False


def host_path(p: Path) -> str:
    """Path as Docker Desktop expects it in -v (forward slashes)."""
    return str(Path(p).resolve()).replace("\\", "/")


def image_info(ref: str) -> dict | None:
    p = docker(["image", "inspect", ref, "--format", "{{json .}}"], check=False)
    if p.returncode != 0:
        return None
    d = json.loads(p.stdout)
    return {"ref": ref, "id": d["Id"], "repo_digests": d.get("RepoDigests") or [], "created": d.get("Created"),
            "size": d.get("Size")}


def build_image(tag: str, context: Path, dockerfile: str, log: Path, timeout: float = 3600, rebuild: bool = False) -> dict:
    """Build `tag` from `dockerfile` text and `context`; reuses an existing tag unless `rebuild`."""
    if not rebuild:
        info = image_info(tag)
        if info:
            return {**info, "built": False, "base_digests": _read_digests(log, info["id"], from_refs(dockerfile))}
    (context / "Dockerfile.forgebench").write_text(dockerfile, encoding="utf-8", newline="\n")
    t0 = time.time()
    p = docker(["build", "--progress=plain", "-f", host_path(context / "Dockerfile.forgebench"), "-t", tag, host_path(context)],
               timeout=timeout, check=False)
    log.parent.mkdir(parents=True, exist_ok=True)
    text = p.stdout + "\n--- stderr ---\n" + p.stderr
    log.write_text(text, encoding="utf-8")
    if p.returncode != 0:
        raise SandboxError(f"image build {tag} failed; see {log}")
    info = image_info(tag)
    digests = base_digests_from_log(text, from_refs(dockerfile))
    _digest_file(log, info["id"]).write_text(json.dumps(digests, indent=1), encoding="utf-8")
    return {**info, "built": True, "seconds": round(time.time() - t0, 1), "base_digests": digests}


def from_refs(dockerfile: str) -> list[str]:
    """Image references named in FROM lines (and COPY --from=<image>), stage names excluded."""
    stages, refs = set(), []
    for line in dockerfile.splitlines():
        m = re.match(r"\s*FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", line, re.I)
        if m:
            if m.group(1) not in stages and m.group(1) not in refs:
                refs.append(m.group(1))
            if m.group(2):
                stages.add(m.group(2))
        for c in re.findall(r"COPY\s+--from=(\S+)", line, re.I):
            if c not in stages and not c.isdigit() and c not in refs:
                refs.append(c)
    return refs


def base_digests_from_log(log_text: str, refs: list[str]) -> dict[str, str | None]:
    """BuildKit resolves each base tag to a digest and prints `<ref>@sha256:...`; take that (it is what was built on)."""
    out = {}
    for ref in refs:
        if "@sha256:" in ref:
            out[ref] = ref.split("@", 1)[1]
            continue
        m = re.search(re.escape(ref) + r"@(sha256:[0-9a-f]{64})", log_text)
        out[ref] = m.group(1) if m else None
    return out


def _digest_file(log: Path, image_id: str) -> Path:
    return log.with_name(f"base-digests-{image_id.split(':')[-1][:12]}.json")


def _read_digests(log: Path, image_id: str, refs: list[str]) -> dict | None:
    """Digests recorded when this exact image was built; None when that build's log is not available."""
    f = _digest_file(log, image_id)
    if f.exists():
        return json.loads(f.read_text("utf-8"))
    if log.exists():  # a log written before the sidecar existed counts only if it exported this very image
        text = log.read_text("utf-8", errors="replace")
        if image_id.split(":")[-1] in text:
            digests = base_digests_from_log(text, refs)
            f.write_text(json.dumps(digests, indent=1), encoding="utf-8")
            return digests
    return None


@dataclass
class Service:
    """A service container (e.g. Postgres) reachable only on the run's internal network."""
    image: str
    alias: str
    env: dict = field(default_factory=dict)
    ready_cmd: list[str] | None = None
    ready_timeout: float = 90


@dataclass
class RunResult:
    exit_code: int | None
    timed_out: bool
    seconds: float
    stdout: str
    stderr: str
    command: list[str]
    network: str
    services: list[dict]


def run(image: str, script: str, workspace: Path, out: Path, *, env: dict | None = None, services: list[Service] = (),
        timeout: float = 1800, memory: str = "4g", cpus: str = "4", workdir: str = "/work") -> RunResult:
    """Run `script` (bash -c) in a fresh container; the workspace is mounted at /work and `out` at /out."""
    out.mkdir(parents=True, exist_ok=True)
    rid = "fb-" + uuid.uuid4().hex[:12]
    net = "none"
    started: list[str] = []
    svc_meta = []
    try:
        if services:
            net = rid + "-net"
            docker(["network", "create", "--internal", net])
            for s in services:
                name = f"{rid}-{s.alias}"
                args = ["run", "-d", "--rm", "--name", name, "--network", net, "--network-alias", s.alias,
                        "--memory", "1g", "--pids-limit", "512"]
                for k, v in s.env.items():
                    args += ["-e", f"{k}={v}"]
                docker(args + [s.image])
                started.append(name)
                svc_meta.append({"image": s.image, "alias": s.alias, "image_id": (image_info(s.image) or {}).get("id")})
                if s.ready_cmd:
                    t_end = time.time() + s.ready_timeout
                    while True:
                        if docker(["exec", name, *s.ready_cmd], check=False, timeout=30).returncode == 0:
                            break
                        if time.time() > t_end:
                            raise SandboxError(f"service {s.alias} not ready after {s.ready_timeout}s")
                        time.sleep(1)
        cmd = ["run", "--rm", "--name", rid, "--network", net, "--memory", memory, "--cpus", cpus, "--pids-limit", "2048",
               "--security-opt", "no-new-privileges", "-v", f"{host_path(workspace)}:/work", "-v", f"{host_path(out)}:/out",
               "-w", workdir, "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "CI=1"]
        for k, v in (env or {}).items():
            cmd += ["-e", f"{k}={v}"]
        cmd += [image, "bash", "-c", script]
        t0 = time.time()
        try:
            p = docker(cmd, timeout=timeout, check=False)
            res = RunResult(p.returncode, False, round(time.time() - t0, 1), p.stdout, p.stderr, ["docker", *cmd], net, svc_meta)
        except subprocess.TimeoutExpired as e:
            docker(["rm", "-f", rid], check=False)
            res = RunResult(None, True, round(time.time() - t0, 1), (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""),
                            "", ["docker", *cmd], net, svc_meta)
        (out / "stdout.txt").write_text(res.stdout, encoding="utf-8")
        (out / "stderr.txt").write_text(res.stderr, encoding="utf-8")
        return res
    finally:
        for n in started:
            docker(["rm", "-f", n], check=False)
        if net != "none":
            docker(["network", "rm", net], check=False)

"""Free, deterministic control agents for testing the evaluation pipeline inside Harbor.

They never call a model. They run on the host inside Harbor's trial (like Harbor's own oracle) and change `/app`
through Harbor's environment API. Most of them start from the task's reference solution, so they are *controls*
with a known expected outcome, not real agents; their results measure the pipeline (verifier, metrics,
calibration, failure analysis), never task difficulty for real agents.

  PartialAgent    applies only the first half of the reference change (in file order)     -> expected: fail
  MutantAgent     reference solution + one recorded mutant from the ForgeBench package     -> killed: fail,
                  (`pool` = "killed" | "survived"; picked by trial name, logged)              survived: pass
  CoinFlipAgent   reference solution with probability `p`, otherwise nothing (per trial)  -> success rate ~p
  CrashAgent      raises an exception                                                     -> agent error
  StallAgent      sleeps until Harbor's agent timeout fires                               -> agent timeout

Harbor gives a custom agent no task directory; it is read from the trial's `config.json`, which Harbor writes
before the agent starts (`<trial>/config.json`, the parent of the agent's logs dir). Package data (mutants) comes
from `controls_dir/<task>.json`, written by the orchestrator. Nothing here is copied into the agent container
except the files the control writes into `/app`.

Imports: Harbor and the standard library only (this module is imported by Harbor's own Python).
"""

from __future__ import annotations

import asyncio
import difflib
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

try:  # Harbor is only importable inside Harbor's venv; the pure helpers below are tested without it.
    from harbor.agents.base import BaseAgent
    from harbor.environments.base import BaseEnvironment
    from harbor.models.agent.context import AgentContext
except ImportError:  # pragma: no cover - exercised only outside Harbor
    BaseAgent = object  # type: ignore[assignment,misc]
    BaseEnvironment = AgentContext = object  # type: ignore[assignment,misc]

STAGE = "/tmp/forgebench-control"
VERSION = "0.1.1"


class ControlStagingError(RuntimeError):
    """A scripted fixture could not be staged for the non-root control worker."""


# --------------------------------------------------------------------------- pure helpers (unit-tested)
def unit_draw(*parts: str) -> float:
    """A reproducible number in [0, 1) from strings (trial name + seed)."""
    h = hashlib.sha256("\x1f".join(parts).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2 ** 64


def partial_files(task_dir: Path, fraction: float = 0.5) -> tuple[dict[str, str], dict]:
    """The reference change cut after the first `fraction` of its changed blocks (difflib opcodes, file order)."""
    sol = task_dir / "solution" / "files"
    files = sorted(p.relative_to(sol).as_posix() for p in sol.rglob("*") if p.is_file())
    per_file = {}                                # path -> (old lines, new lines, opcodes)
    blocks = []                                  # (path, opcode index) for every changed block, in file order
    for rel in files:
        new = (sol / rel).read_bytes().decode("utf-8").splitlines(keepends=True)
        orig_path = task_dir / "environment" / "app" / rel
        old = orig_path.read_bytes().decode("utf-8").splitlines(keepends=True) if orig_path.exists() else []
        ops = difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
        per_file[rel] = (old, new, ops)
        blocks += [(rel, i) for i, op in enumerate(ops) if op[0] != "equal"]
    keep = int(len(blocks) * fraction)
    kept = set(blocks[:keep])
    out = {}
    for rel, (old, new, ops) in per_file.items():
        res = []
        for i, (tag, i1, i2, j1, j2) in enumerate(ops):
            res.extend(new[j1:j2] if tag == "equal" or (rel, i) in kept else old[i1:i2])
        if res != old:
            out[rel] = "".join(res)
    return out, {"changed_blocks": len(blocks), "applied_blocks": keep, "files": sorted(out)}


def apply_mutant(text: str, m: dict) -> str | None:
    """Apply one recorded ForgeBench mutant to the reference text; None if it cannot be placed exactly."""
    original, mutated = m["original"], m["mutated"]
    spans = m.get("spans")
    if spans:                                    # semantic defect with recorded character sites
        if any(not (0 <= a < b <= len(text)) for a, b in spans) or text[spans[0][0]:spans[0][1]] != original:
            return None
        new = text
        for a, b in sorted(spans, reverse=True):
            new = new[:a] + mutated.strip() + new[b:]
        return new
    if m.get("kind") == "operator" and m.get("line"):
        lines = text.split("\n")
        i = int(m["line"]) - 1
        if 0 <= i < len(lines) and lines[i] == original:
            lines[i] = mutated
            return "\n".join(lines)
        return None
    n = text.count(original)
    every = re.search(r"\(\d+ sites\)$", m.get("description", "")) is not None
    if n == 0 or (n > 1 and not every):
        return None
    return text.replace(original, mutated.strip()) if every else text.replace(original, mutated.strip(), 1)


def formatter_command(task_dir: Path) -> str | None:
    pom = task_dir / "environment" / "app" / "pom.xml"
    if pom.exists() and "spring-javaformat-maven-plugin" in pom.read_text("utf-8", "replace"):
        return "cd /app && ./mvnw -o -B -q spring-javaformat:apply"
    return None


def reference_files(task_dir: Path) -> dict[str, str]:
    sol = task_dir / "solution" / "files"
    return {p.relative_to(sol).as_posix(): p.read_bytes().decode("utf-8") for p in sol.rglob("*") if p.is_file()}


# --------------------------------------------------------------------------- Harbor agents
class _Control(BaseAgent):  # type: ignore[misc,valid-type]
    """Shared plumbing: find the task, write files into /app, log what was done."""

    control = "control"

    def __init__(self, logs_dir: Path, model_name: str | None = None, controls_dir: str | None = None,
                 seed: str = "", **kwargs):
        super().__init__(logs_dir=logs_dir, model_name=model_name, **kwargs)
        self.controls_dir = Path(controls_dir) if controls_dir else None
        self.seed = str(seed)

    @staticmethod
    def name() -> str:
        return "forgebench-control"

    def version(self) -> str:
        return VERSION

    async def setup(self, environment: BaseEnvironment) -> None:
        return

    # -- helpers
    def trial_dir(self) -> Path:
        return Path(self.logs_dir).parent

    def task_dir(self) -> Path:
        cfg = json.loads((self.trial_dir() / "config.json").read_text("utf-8"))
        return Path(cfg["task"]["path"])

    def trial_name(self) -> str:
        return self.trial_dir().name

    def record(self, **info) -> None:
        Path(self.logs_dir).mkdir(parents=True, exist_ok=True)
        (Path(self.logs_dir) / "control.json").write_text(
            json.dumps({"control": self.control, "version": VERSION, **info}, indent=1), encoding="utf-8")

    async def write_files(self, environment: BaseEnvironment, files: dict[str, str]) -> None:
        if not files:
            return
        tmp = Path(tempfile.mkdtemp(prefix="fb-control-"))
        try:
            for rel, text in files.items():
                p = tmp / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(text.encode("utf-8"))
            await environment.upload_dir(source_dir=tmp, target_dir=STAGE)
            try:
                # The upload can retain the host's private temp-directory mode while becoming root-owned.
                # Hand only this trial's staged files to ForgeBench's non-root task user.
                await self._exec_checked(
                    environment, f"chmod -R u=rwX,go= {STAGE} && chown -R agent:agent {STAGE}",
                    user="root", action="preparing control upload",
                )
                await self._exec_checked(
                    environment, f"cp -R {STAGE}/. /app/", user="agent", action="copying files into /app",
                )
            finally:
                await environment.exec(command=f"rm -rf {STAGE}", user="root")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @staticmethod
    async def _exec_checked(environment: BaseEnvironment, command: str, *, user: str, action: str) -> None:
        res = await environment.exec(command=command, user=user)
        if getattr(res, "return_code", 0) not in (0, None):
            raise ControlStagingError(f"{action} failed (exit {res.return_code}): "
                                      f"{(res.stdout or '')[-500:]} {(res.stderr or '')[-500:]}")

    async def format(self, environment: BaseEnvironment, task_dir: Path) -> str | None:
        cmd = formatter_command(task_dir)
        if cmd:
            await environment.exec(command=cmd, timeout_sec=900)
        return cmd


class PartialAgent(_Control):
    """Applies the first half of the reference change: an incomplete implementation."""

    control = "partial"

    def __init__(self, logs_dir: Path, fraction: float = 0.5, **kwargs):
        super().__init__(logs_dir=logs_dir, **kwargs)
        self.fraction = float(fraction)

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        task = self.task_dir()
        files, info = partial_files(task, self.fraction)
        await self.write_files(environment, files)
        fmt = await self.format(environment, task) if files else None
        self.record(task=task.name, fraction=self.fraction, formatter=fmt, **info)


class MutantAgent(_Control):
    """The reference solution with one mutant the ForgeBench gate recorded (killed or survived)."""

    control = "mutant"

    def __init__(self, logs_dir: Path, pool: str = "killed", **kwargs):
        super().__init__(logs_dir=logs_dir, **kwargs)
        if pool not in ("killed", "survived"):
            raise ValueError("pool must be 'killed' or 'survived'")
        self.pool = pool

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        task = self.task_dir()
        if self.controls_dir is None:
            raise RuntimeError("MutantAgent needs controls_dir")
        data = json.loads((self.controls_dir / f"{task.name}.json").read_text("utf-8"))
        pool = [m for m in data["mutants"] if m["status"] == self.pool]
        files = reference_files(task)
        placeable = [m for m in pool if m["path"] in files and apply_mutant(files[m["path"]], m) is not None]
        if not placeable:
            # nothing to inject: behave like the reference (recorded, so analysis can exclude it)
            await self.write_files(environment, files)
            self.record(task=task.name, pool=self.pool, mutant=None, note="no placeable mutant in pool")
            return
        m = placeable[int(unit_draw(self.trial_name(), self.seed) * len(placeable))]
        files[m["path"]] = apply_mutant(files[m["path"]], m)
        await self.write_files(environment, files)
        fmt = await self.format(environment, task)
        self.record(task=task.name, pool=self.pool, mutant={k: m.get(k) for k in ("id", "kind", "operator",
                    "description", "path", "line", "status")}, candidates=len(placeable), formatter=fmt)


class CoinFlipAgent(_Control):
    """Reference solution with probability p (drawn from the trial name), otherwise no change."""

    control = "coin-flip"

    def __init__(self, logs_dir: Path, p: float = 0.5, **kwargs):
        super().__init__(logs_dir=logs_dir, **kwargs)
        self.p = float(p)

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        task = self.task_dir()
        draw = unit_draw(self.trial_name(), self.seed)
        solve = draw < self.p
        if solve:
            await self.write_files(environment, reference_files(task))
        self.record(task=task.name, p=self.p, draw=round(draw, 6), solved=solve)


class CrashAgent(_Control):
    """Fails immediately: exercises agent-error handling."""

    control = "crash"

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        self.record(task=self.task_dir().name, action="raise")
        raise RuntimeError("forgebench control agent: deliberate crash")


class StallAgent(_Control):
    """Does nothing until Harbor's agent timeout fires: exercises timeout handling."""

    control = "stall"

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        self.record(task=self.task_dir().name, action="sleep")
        await asyncio.sleep(10 ** 6)

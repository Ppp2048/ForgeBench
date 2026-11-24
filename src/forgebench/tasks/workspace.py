"""Clean, verified working copies at the exact starting commit, and patch handling."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from ..intel.util import git


class WorkspaceError(RuntimeError):
    pass


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def clone_at(source: Path, commit: str, dest: Path) -> dict:
    """Clone `source` into `dest` (objects shared read-only via alternates; `source` is never written)
    and check out `commit` detached. Verifies HEAD and a clean tree."""
    dest = Path(dest).resolve()          # git runs in dest.parent: a relative dest would nest the clone
    _empty_dir(dest)
    # LF working tree regardless of the host (`* text=auto` would otherwise give CRLF on Windows)
    git(["-c", "core.autocrlf=false", "-c", "core.eol=lf", "clone", "--quiet", "--shared", "--no-checkout", str(Path(source).resolve()), str(dest)],
        cwd=dest.parent)
    git(["config", "core.autocrlf", "false"], cwd=dest)
    git(["config", "core.eol", "lf"], cwd=dest)
    git(["-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", commit], cwd=dest)
    head = git(["rev-parse", "HEAD"], cwd=dest).strip()
    dirty = git(["status", "--porcelain"], cwd=dest).strip()
    if head != commit:
        raise WorkspaceError(f"HEAD {head} != requested {commit}")
    if dirty:
        raise WorkspaceError(f"fresh checkout is not clean: {dirty[:200]}")
    tree = git(["rev-parse", "HEAD^{tree}"], cwd=dest).strip()
    return {"commit": head, "tree": tree, "clean": True}


def copy_tree(src: Path, dest: Path) -> None:
    """Disposable copy of a working tree (with .git so diffs stay possible)."""
    _empty_dir(dest)
    shutil.copytree(src, dest, symlinks=True, dirs_exist_ok=True)


def _empty_dir(d: Path) -> None:
    """Remove a directory's contents (not the directory itself, which another process may hold as its cwd)."""
    d.mkdir(parents=True, exist_ok=True)
    for c in d.iterdir():
        if c.is_dir() and not c.is_symlink():
            shutil.rmtree(c, onerror=_force_rm)
        else:
            _force_rm(lambda p: Path(p).unlink(), c, None)


def apply_patch(tree: Path, patch: str, check_only: bool = False) -> None:
    if not patch.strip():
        return
    args = ["-c", "core.autocrlf=false", "-c", "core.eol=lf", "apply", "--whitespace=nowarn"] + (["--check"] if check_only else []) + ["-"]
    p = subprocess.run(["git", *args], cwd=tree, input=patch.encode("utf-8"), capture_output=True)
    if p.returncode != 0:
        raise WorkspaceError(f"git apply failed: {p.stderr.decode('utf-8', 'replace')[:500]}")


def write_files(tree: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = tree / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))


def diff(tree: Path, paths: list[str] | None = None) -> str:
    """Unified diff of the working tree (incl. new files) against HEAD, binary-safe, deterministic."""
    git(["add", "-A", "--intent-to-add", "."], cwd=tree)
    args = ["-c", "core.quotepath=off", "diff", "--no-color", "--no-ext-diff", "--full-index", "HEAD", "--"] + (paths or [])
    out = git(args, cwd=tree)
    git(["reset", "--quiet"], cwd=tree)
    return out if out.endswith("\n") or not out else out + "\n"


def changed_files(patch: str) -> list[str]:
    out = []
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            out.append(line[6:])
    return sorted(set(out))


def _force_rm(func, path, exc):
    import os
    import stat
    os.chmod(path, stat.S_IWRITE)
    func(path)

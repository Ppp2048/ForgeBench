"""Repository ingestion: obtain a pinned snapshot and the list of files to analyse.

Rules:
* Nothing from the repository is executed. Git runs with hooks disabled (see ``util.git``),
  LFS smudge off, and only read operations are performed on a user's local repository.
* A local repository is analysed in place at HEAD unless a ref is requested; a requested
  ref is checked out into a separate clone so the user's checkout is never touched.
* Remote repositories are cloned into the work directory (optionally shallow).
* Submodules are recorded (path, URL, pinned gitlink SHA) but only fetched on request.
"""

from __future__ import annotations

import configparser
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import pathspec

from .util import GitError, git, sha256_bytes

DEFAULT_EXCLUDES = [
    "node_modules/", "bower_components/", "vendor/", "third_party/", "third-party/",
    ".venv/", "venv/", "env/", ".tox/", ".nox/", "__pycache__/", ".mypy_cache/",
    ".pytest_cache/", "dist/", "build/", "out/", "target/", ".next/", ".nuxt/",
    "coverage/", "htmlcov/", ".gradle/", ".idea/", ".vscode/",
    "*.min.js", "*.min.css", "*.map", "*.pb.go", "*_pb2.py", "*_pb2_grpc.py",
]
DEFAULT_MAX_FILE_BYTES = 1_000_000

_URL_RE = re.compile(r"^(https?|ssh|git)://|^[\w.-]+@[\w.-]+:")
_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


@dataclass
class Snapshot:
    root: Path                      # directory to read files from
    source: str                     # what the user passed
    source_kind: str                # "remote" | "local-git" | "local-dir"
    commit: str | None              # exact commit analysed (None for non-git dirs)
    ref_requested: str | None
    branch: str | None
    remote_url: str | None
    is_shallow: bool
    dirty_files: list[str]          # tracked files modified in the working tree (in-place only)
    submodules: list[dict]
    commit_meta: dict
    files: list[dict] = field(default_factory=list)      # analysable files
    skipped: list[dict] = field(default_factory=list)    # excluded/unreadable files with reason
    snapshot_id: str = ""            # content hash over (path, blob hash) pairs


def is_remote(source: str) -> bool:
    return bool(_URL_RE.match(source)) and not Path(source).exists()


def _redact(url: str | None) -> str | None:
    if not url:
        return url
    return re.sub(r"//[^/@]+@", "//", url)  # drop user:token@ credentials


def ingest(source: str, workdir: Path, ref: str | None = None, shallow: bool = False,
           submodules: bool = False, excludes: list[str] | None = None,
           max_file_bytes: int = DEFAULT_MAX_FILE_BYTES) -> Snapshot:
    workdir.mkdir(parents=True, exist_ok=True)
    if is_remote(source):
        root = _clone_remote(source, workdir / "checkout", ref, shallow)
        kind = "remote"
    else:
        src = Path(source).resolve()
        if not src.is_dir():
            raise FileNotFoundError(f"not a directory or URL: {source}")
        if _is_git_worktree(src):
            kind = "local-git"
            if ref:
                root = _clone_local(src, workdir / "checkout", ref)
            else:
                root = Path(git(["rev-parse", "--show-toplevel"], cwd=src).strip())
        else:
            kind = "local-dir"
            root = src

    if kind == "local-dir":
        snap = Snapshot(root=root, source=source, source_kind=kind, commit=None,
                        ref_requested=ref, branch=None, remote_url=None, is_shallow=False,
                        dirty_files=[], submodules=[], commit_meta={})
        candidates = _walk_dir(root)
    else:
        commit = git(["rev-parse", "HEAD"], cwd=root).strip()
        branch = git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=root, check=False).strip()
        remote = git(["config", "--get", "remote.origin.url"], cwd=root, check=False).strip()
        if kind == "remote":
            remote = source
        elif ref:  # local clone: origin points at the user's path; record the real remote
            remote = git(["config", "--get", "remote.origin.url"], cwd=Path(source).resolve(),
                         check=False).strip() or str(Path(source).resolve())
        shallow_flag = git(["rev-parse", "--is-shallow-repository"], cwd=root).strip() == "true"
        dirty = []
        if kind == "local-git" and not ref:
            out = git(["status", "--porcelain=v1", "-z", "--untracked-files=no"], cwd=root)
            dirty = sorted(e[3:] for e in out.split("\0") if e)
        meta_raw = git(["show", "-s", "--format=%H%x00%an%x00%aI%x00%cI%x00%s", "HEAD"], cwd=root)
        h, author, adate, cdate, subject = (meta_raw.rstrip("\n").split("\0") + [""] * 5)[:5]
        snap = Snapshot(
            root=root, source=_redact(source), source_kind=kind, commit=commit,
            ref_requested=ref, branch=None if branch == "HEAD" else branch,
            remote_url=_redact(remote) or None, is_shallow=shallow_flag, dirty_files=dirty,
            submodules=_submodules(root, fetch=submodules),
            commit_meta={"author": author, "author_date": adate, "commit_date": cdate,
                         "subject": subject},
        )
        candidates = _git_files(root)

    _select_files(snap, candidates, excludes if excludes is not None else DEFAULT_EXCLUDES,
                  max_file_bytes)
    return snap


def _is_git_worktree(path: Path) -> bool:
    try:
        return git(["rev-parse", "--is-inside-work-tree"], cwd=path).strip() == "true"
    except GitError:
        return False


def _clone_remote(url: str, dest: Path, ref: str | None, shallow: bool) -> Path:
    if dest.exists() and (dest / ".git").exists():
        git(["fetch", "--quiet", "origin"] + ([ref] if ref and _SHA_RE.match(ref) else []),
            cwd=dest, check=False)
    else:
        args = ["clone", "--quiet", "--no-checkout"]
        if shallow:
            args += ["--depth", "1"]
            if ref and not _SHA_RE.match(ref):
                args += ["--branch", ref]
        else:
            args += ["--filter=blob:none"]
        git([*args, "-c", "core.autocrlf=false", url, str(dest)])
    if ref:
        if shallow and _SHA_RE.match(ref):
            git(["fetch", "--quiet", "--depth", "1", "origin", ref], cwd=dest)
            git(["checkout", "--quiet", "--detach", "FETCH_HEAD"], cwd=dest)
        else:
            git(["checkout", "--quiet", "--detach", ref], cwd=dest)
    else:
        git(["checkout", "--quiet"], cwd=dest)
    return dest


def _clone_local(src: Path, dest: Path, ref: str) -> Path:
    if not (dest / ".git").exists():
        git(["clone", "--quiet", "--no-checkout", "--no-hardlinks", "-c", "core.autocrlf=false", str(src), str(dest)])
    else:
        git(["fetch", "--quiet", str(src), "+refs/*:refs/remotes/src/*"], cwd=dest, check=False)
    git(["checkout", "--quiet", "--detach", ref], cwd=dest)
    return dest


def _submodules(root: Path, fetch: bool) -> list[dict]:
    gm = root / ".gitmodules"
    if not gm.is_file():
        return []
    cp = configparser.ConfigParser()
    try:
        cp.read_string(gm.read_text("utf-8", "replace"))
    except configparser.Error as exc:
        return [{"error": f"unparseable .gitmodules: {exc}"}]
    pins = {}
    for line in git(["ls-tree", "-r", "HEAD"], cwd=root).splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == "commit":
            pins[path] = parts[2]
    if fetch:
        git(["submodule", "update", "--init", "--recursive", "--depth", "1"], cwd=root,
            check=False, timeout=1800)
    out = []
    for sec in cp.sections():
        path = cp.get(sec, "path", fallback=None)
        if not path:
            continue
        out.append({
            "path": path,
            "url": _redact(cp.get(sec, "url", fallback=None)),
            "pinned_commit": pins.get(path),
            "fetched": fetch and (root / path / ".git").exists(),
            "analysed": False,  # submodule sources are never mixed into the parent analysis
        })
    return sorted(out, key=lambda s: s["path"])


def _git_files(root: Path) -> list[tuple[str, str | None]]:
    """Tracked files at HEAD with their blob ids; symlinks and gitlinks are dropped."""
    out = git(["ls-files", "-s", "-z"], cwd=root)
    files = []
    for entry in out.split("\0"):
        if not entry:
            continue
        meta, _, path = entry.partition("\t")
        mode, blob, _stage = meta.split()
        if mode in ("120000", "160000"):
            continue
        files.append((path, blob))
    return sorted(set(files))


def _walk_dir(root: Path) -> list[tuple[str, str | None]]:
    """Non-git directory: walk, honouring every .gitignore found on the way."""
    files: list[tuple[str, str | None]] = []
    specs: list[tuple[str, pathspec.PathSpec]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        gi = Path(dirpath) / ".gitignore"
        if gi.is_file():
            specs.append((rel_dir, pathspec.PathSpec.from_lines(
                "gitignore", gi.read_text("utf-8", "replace").splitlines())))

        def ignored(rel: str, is_dir: bool) -> bool:
            for base, spec in specs:
                if base and not rel.startswith(base + "/"):
                    continue
                sub = rel[len(base) + 1:] if base else rel
                if spec.match_file(sub + ("/" if is_dir else "")):
                    return True
            return False

        keep = []
        for d in sorted(dirnames):
            rel = f"{rel_dir}/{d}" if rel_dir else d
            if d == ".git" or ignored(rel, True) or (Path(dirpath) / d).is_symlink():
                continue
            keep.append(d)
        dirnames[:] = keep
        for f in sorted(filenames):
            rel = f"{rel_dir}/{f}" if rel_dir else f
            if not ignored(rel, False) and not (Path(dirpath) / f).is_symlink():
                files.append((rel, None))
    return sorted(files)


def _select_files(snap: Snapshot, candidates, excludes, max_bytes) -> None:
    spec = pathspec.PathSpec.from_lines("gitignore", excludes)
    sub_prefixes = tuple(s["path"].rstrip("/") + "/" for s in snap.submodules if s.get("path"))
    pairs = []
    for rel, blob in candidates:
        if sub_prefixes and rel.startswith(sub_prefixes):
            snap.skipped.append({"path": rel, "reason": "submodule"})
            continue
        if spec.match_file(rel):
            snap.skipped.append({"path": rel, "reason": "excluded"})
            continue
        p = snap.root / rel
        try:
            size = p.stat().st_size
        except OSError:
            snap.skipped.append({"path": rel, "reason": "missing-in-worktree"})
            continue
        if size > max_bytes:
            snap.skipped.append({"path": rel, "reason": "too-large", "bytes": size})
            continue
        with open(p, "rb") as fh:
            data = fh.read()
        if blob is None or rel in snap.dirty_files:
            blob = "sha256:" + sha256_bytes(data)  # not a git blob id: content of the working tree
        head = data[:8192]
        if b"\0" in head:
            snap.skipped.append({"path": rel, "reason": "binary", "bytes": size})
            continue
        snap.files.append({"path": rel, "bytes": size, "blob": blob})
        pairs.append(f"{rel}\t{blob or ''}")
    snap.snapshot_id = sha256_bytes("\n".join(sorted(pairs)).encode())

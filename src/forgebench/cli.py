"""ForgeBench command line.

  forgebench intel analyze <repo-url-or-path> [--ref SHA|branch] [--out DIR] [...]
  forgebench intel validate <out-dir>
  forgebench intel query <out-dir> {symbol,callers,callees,endpoints,tests-for} [TEXT]
  forgebench discover run <intel-out> --repo <checkout> [--out DIR] [--limit N]
  forgebench discover validate <features.json or dir>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _load(out: Path, name: str) -> dict:
    return json.loads((out / "artifacts" / f"{name}.json").read_text("utf-8"))["data"]


def cmd_analyze(a) -> int:
    from .intel.ingest import DEFAULT_EXCLUDES
    from .intel.pipeline import analyze
    excludes = ([] if a.no_default_excludes else list(DEFAULT_EXCLUDES)) + (a.exclude or [])
    analyze(a.source, Path(a.out), ref=a.ref, shallow=a.shallow, submodules=a.submodules, excludes=excludes,
            max_file_bytes=a.max_file_bytes, cache_dir=Path(a.cache_dir) if a.cache_dir else None,
            workdir=Path(a.workdir) if a.workdir else None,
            log=(lambda *x: None) if a.quiet else (lambda m: print(m, file=sys.stderr)))
    if a.validate:
        return cmd_validate(argparse.Namespace(out=a.out))
    return 0


def cmd_validate(a) -> int:
    from .intel.validate import validate_dir
    errs = validate_dir(Path(a.out))
    if errs:
        for e in errs:
            print("INVALID:", e)
        return 1
    print("manifest valid:", Path(a.out) / "manifest.json")
    return 0


def cmd_query(a) -> int:
    out = Path(a.out)
    text = (a.text or "").lower()
    if a.what == "symbol":
        for s in _load(out, "symbols")["symbols"]:
            if text in s["id"].lower():
                print(f"{s['kind']:<12} {s['id']}  L{s['lines'][0]}-{s['lines'][1]}")
    elif a.what in ("callers", "callees"):
        for e in _load(out, "callgraph")["edges"]:
            key = e["callee"] if a.what == "callers" else e["caller"]
            if text in key.lower():
                other = e["caller"] if a.what == "callers" else e["callee"]
                print(f"{e['confidence']:<6} {e['resolution']:<20} {other}  ({e['file']}:{','.join(map(str, e['lines'][:5]))})")
    elif a.what == "endpoints":
        for e in _load(out, "api")["endpoints"]:
            if text in (e["path"] + " " + (e.get("handler") or "")).lower():
                print(f"{','.join(e['methods']):<10} {e['path']:<50} {e.get('handler')}")
    elif a.what == "tests-for":
        for r in _load(out, "tests")["static_test_reach"]["by_test"]:
            for t in r["targets"]:
                if text in t["symbol"].lower():
                    print(f"{t['confidence']:<6} {r['test']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="forgebench")
    sub = p.add_subparsers(dest="group", required=True)
    intel = sub.add_parser("intel", help="repository intelligence engine")
    isub = intel.add_subparsers(dest="cmd", required=True)

    an = isub.add_parser("analyze", help="analyse a repository and write a manifest")
    an.add_argument("source", help="git URL or local path")
    an.add_argument("--ref", help="commit SHA, tag or branch to analyse")
    an.add_argument("--out", default="intel-out", help="output directory")
    an.add_argument("--shallow", action="store_true", help="shallow clone (no history; migrations get no dates)")
    an.add_argument("--submodules", action="store_true", help="fetch submodules (never analysed with the parent)")
    an.add_argument("--exclude", action="append", help="extra gitignore-style exclusion (repeatable)")
    an.add_argument("--no-default-excludes", action="store_true")
    an.add_argument("--max-file-bytes", type=int, default=1_000_000)
    an.add_argument("--cache-dir", help="per-file parse cache for incremental re-analysis")
    an.add_argument("--workdir", help="where remote clones / ref checkouts go (default <out>/_work)")
    an.add_argument("--validate", action="store_true", help="validate the manifest after writing it")
    an.add_argument("--quiet", action="store_true")
    an.set_defaults(fn=cmd_analyze)

    va = isub.add_parser("validate", help="validate a manifest directory")
    va.add_argument("out")
    va.set_defaults(fn=cmd_validate)

    q = isub.add_parser("query", help="look up facts in a manifest directory")
    q.add_argument("out")
    q.add_argument("what", choices=["symbol", "callers", "callees", "endpoints", "tests-for"])
    q.add_argument("text", nargs="?", default="")
    q.set_defaults(fn=cmd_query)

    disc = sub.add_parser("discover", help="repository-aware feature discovery (Phase 3)")
    dsub = disc.add_subparsers(dest="cmd", required=True)
    dr = dsub.add_parser("run", help="discover feature candidates from a Phase 2 output directory")
    dr.add_argument("intel_out", help="Phase 2 output directory (manifest.json + artifacts)")
    dr.add_argument("--repo", required=True, help="checkout of the analysed repository at the manifest commit")
    dr.add_argument("--out", default="discover-out")
    dr.add_argument("--limit", type=int, default=12, help="number of features to select")
    dr.add_argument("--allow-commit-mismatch", action="store_true",
                    help="do not require checkout HEAD == manifest commit (files are still verified one by one)")
    dr.set_defaults(fn=cmd_discover)
    dv = dsub.add_parser("validate", help="validate a features.json")
    dv.add_argument("path")
    dv.set_defaults(fn=cmd_discover_validate)

    task = sub.add_parser("task", help="feature task generation and verification (Phase 4)")
    tsub = task.add_subparsers(dest="cmd", required=True)
    tg = tsub.add_parser("generate", help="generate and validate task packages for Phase 3 feature candidates (needs Docker)")
    tg.add_argument("intel_out", help="Phase 2 output directory")
    tg.add_argument("--features", required=True, help="Phase 3 features.json")
    tg.add_argument("--repo", required=True, help="checkout of the repository (cloned, never modified)")
    tg.add_argument("--feature", action="append", required=True, help="feature id (repeatable)")
    tg.add_argument("--out", default="tasks-out")
    tg.add_argument("--work", default=".forgebench-work", help="scratch directory for clones, trees and run output")
    tg.add_argument("--workers", type=int, default=3, help="mutants run in parallel")
    tg.set_defaults(fn=cmd_task_generate)
    tv = tsub.add_parser("validate", help="check a task package's task.json against the schema and its patch checksums")
    tv.add_argument("path")
    tv.set_defaults(fn=cmd_task_validate)

    a = p.parse_args(argv)
    return a.fn(a)


def cmd_task_generate(a) -> int:
    from .tasks.engine import generate
    status = 0
    for fid in a.feature:
        doc = generate(Path(a.intel_out), Path(a.features), Path(a.repo), fid, Path(a.out), Path(a.work), workers=a.workers)
        print(f"{doc['task_id']}: {doc['verdict']}" + (f" (failed: {', '.join(doc['failed_checks'])})" if doc.get("failed_checks") else ""))
        status |= 0 if doc["verdict"] == "accepted" else 2
    return status


def cmd_task_validate(a) -> int:
    from .tasks.package import check_package
    errs = check_package(Path(a.path))
    for e in errs:
        print("INVALID:", e)
    if not errs:
        print("task package valid:", a.path)
    return 1 if errs else 0


def cmd_discover(a) -> int:
    from .discover.engine import run
    res = run(Path(a.intel_out), Path(a.repo), Path(a.out), limit=a.limit, strict_commit=not a.allow_commit_mismatch)
    s = res["summary"]
    print(f"{s['candidates_generated']} candidates: " + ", ".join(f"{k} {v}" for k, v in s["by_status"].items()))
    print("wrote", Path(a.out) / "features.json", Path(a.out) / "report.md")
    return 0


def cmd_discover_validate(a) -> int:
    from .discover.engine import validate_features
    p = Path(a.path)
    errs = validate_features(json.loads((p / "features.json" if p.is_dir() else p).read_text("utf-8")))
    for e in errs:
        print("INVALID:", e)
    if not errs:
        print("features valid:", p)
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())

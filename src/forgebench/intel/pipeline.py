"""End-to-end analysis: ingest -> parse -> detect -> analyse -> write artifacts + manifest."""

from __future__ import annotations

import importlib.metadata as md
import shutil
import time
from collections import Counter
from pathlib import Path, PurePosixPath

from . import ENGINE_NAME, ENGINE_VERSION, MANIFEST_SCHEMA, MANIFEST_SCHEMA_VERSION
from .adapters import ADAPTERS, DETECTED_ONLY, adapter_for
from .apis import discover_apis
from .architecture import analyse_architecture
from .callgraph import CallGraphBuilder
from .database import discover_database
from .deps import build_dependencies
from .detect import LOCKFILES, detect
from .index import RepoIndex, parse_files
from .ingest import DEFAULT_EXCLUDES, DEFAULT_MAX_FILE_BYTES, ingest
from .report import render_report
from .testing import discover_tests
from .util import dumps, sha256_bytes, write_json

ARTIFACT_SCHEMA_VERSION = "1.0.0"
LIMITATIONS = [
    "All call-graph edges are inferred from syntax (evidence_type 'static-syntactic'); none is compiler- or type-checker-confirmed.",
    "Python and JavaScript receivers of unknown type are resolved only by unique name (confidence 'low') or left unresolved.",
    "Java overload selection by argument types is not performed; overloads resolve to the first declaration with confidence 'medium'.",
    "TypeScript path aliases are read from tsconfig/jsconfig 'paths' and 'baseUrl' only; project references and 'extends' chains are not followed.",
    "Dynamic imports with non-literal specifiers, reflection, dependency injection wiring and metaprogramming are not resolved.",
    "Conditional registration (e.g. a router mounted only inside an 'if settings.ENV == ...' block) is reported as unconditional; the condition is not recorded.",
    "Framework detection for APIs and ORMs is rule-based for the frameworks listed in the documentation; other frameworks are not detected.",
    "Layer, role and subsystem assignments are heuristic (basis 'inferred') and are meant for interpretation, not as verified architecture.",
    "pnpm-lock.yaml and Gradle lockfiles are detected but locked versions are not parsed.",
    "Test commands are inferred from configuration and never executed during discovery.",
    "Submodule contents are never mixed into the parent analysis; they are listed with their pinned commit.",
]


def _ver(pkg: str) -> str | None:
    try:
        return md.version(pkg)
    except md.PackageNotFoundError:
        return None


def analyze(source: str, out_dir: Path, ref: str | None = None, shallow: bool = False,
            submodules: bool = False, excludes: list[str] | None = None,
            max_file_bytes: int = DEFAULT_MAX_FILE_BYTES, cache_dir: Path | None = None,
            workdir: Path | None = None, log=print) -> dict:
    t0 = time.perf_counter()
    timings: dict[str, float] = {}

    def lap(name, start):
        timings[name] = round(time.perf_counter() - start, 3)

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    workdir = (workdir or out_dir / "_work").resolve()
    ex = excludes if excludes is not None else DEFAULT_EXCLUDES

    s = time.perf_counter()
    snap = ingest(source, workdir, ref=ref, shallow=shallow, submodules=submodules, excludes=ex,
                  max_file_bytes=max_file_bytes)
    lap("ingest", s)
    log(f"[ingest] {snap.source_kind} commit={snap.commit} files={len(snap.files)} skipped={len(snap.skipped)}")

    s = time.perf_counter()
    facts, pstats = parse_files(snap.root, snap.files, cache_dir)
    lap("parse", s)
    log(f"[parse] parsed={pstats['parsed']} cache_hits={pstats['cache_hits']} "
        f"with_errors={pstats['files_with_parse_errors']} failed={len(pstats['failed'])}")

    s = time.perf_counter()
    big_locks = [x["path"] for x in snap.skipped if x["reason"] == "too-large" and PurePosixPath(x["path"]).name in LOCKFILES]
    tech = detect(snap.root, snap.files, big_locks)
    all_paths = sorted([f["path"] for f in snap.files] + [x["path"] for x in snap.skipped if x["reason"] == "excluded"])
    tech["_all_paths"] = [f["path"] for f in snap.files]
    lap("detect", s)

    s = time.perf_counter()
    ix = RepoIndex(facts, tech, snap.root)
    cgb = CallGraphBuilder(ix)
    callgraph = cgb.build()
    lap("index+callgraph", s)
    s = time.perf_counter()
    deps = build_dependencies(ix, tech)
    apis = discover_apis(ix, cgb)
    db = discover_database(ix, cgb, snap.root if snap.commit else None, bool(snap.commit) and not snap.is_shallow)
    tests = discover_tests(ix, callgraph, all_paths)
    arch = analyse_architecture(ix, deps, apis, db, tests)
    lap("analysis", s)
    tech.pop("_all_paths", None)

    # ------------------------------------------------------------------ artifacts
    header = {"commit": snap.commit, "snapshot_id": snap.snapshot_id, "schema_version": ARTIFACT_SCHEMA_VERSION}
    parsed_meta = []
    for f in snap.files:
        a = adapter_for(f["path"])
        ff = facts.get(f["path"])
        parsed_meta.append({"path": f["path"], "bytes": f["bytes"], "blob": f["blob"],
                            "language": ff["language"] if ff else None, "adapter": a.name if a else None,
                            "parsed": ff is not None, "loc": ff.get("loc") if ff else None,
                            "content_sha256": ff.get("content_sha256") if ff else None,
                            "parse_errors": len(ff["parse_errors"]) if ff else None,
                            "module": ff["module"] if ff else None, "package": ff.get("package") if ff else None})
    symbols = []
    for path, ff in sorted(facts.items()):
        for sym in ff["symbols"]:
            symbols.append({**sym, "file": path, "language": ff["language"]})
    references = []
    for path, ff in sorted(facts.items()):
        binds = ix.file_bindings.get(path, {})
        for r in ff["refs"]:
            tgt = None
            if r["target"] == "local":
                t = ix.top.get(path, {}).get(r["name"])
                tgt = t[0] if t else None
            elif r["target"] == "import":
                b = binds.get(r["name"], {})
                tgt = b.get("symbol") or (f"{b['file']}#<module>" if b.get("kind") == "module" and b.get("file") else None) \
                    or (f"external:{b.get('package')}" if b.get("kind") == "external" else None)
            elif r["target"] == "type" and ff["language"] == "java":
                tgt = ix.java_class_in_scope(path, r["name"])
            references.append({"file": path, "line": r["line"], "name": r["name"], "from": r.get("caller") or f"{path}#<module>",
                               "target": tgt, "kind": r["target"]})
    exports = [{"file": p, **e} for p, ff in sorted(facts.items()) for e in ff["exports"]]
    diagnostics = {
        "parse_errors": [{"file": p, "errors": ff["parse_errors"]} for p, ff in sorted(facts.items()) if ff["parse_errors"]],
        "adapter_failures": pstats["failed"],
        "manifest_warnings": tech.pop("warnings", []),
        "skipped_files": sorted(snap.skipped, key=lambda x: x["path"]),
        "skipped_by_reason": dict(sorted(Counter(x["reason"] for x in snap.skipped).items())),
        "unsupported_languages": [l for l in tech["languages"] if l["support"] != "full"],
    }
    artifacts_data = {
        "files": {"files": parsed_meta},
        "tech": tech,
        "symbols": {"symbols": symbols, "exports": exports},
        "references": {"imports": ix.imports, "references": references},
        "dependencies": deps,
        "callgraph": callgraph,
        "architecture": arch,
        "api": apis,
        "database": db,
        "tests": tests,
        "diagnostics": diagnostics,
    }
    art_dir = out_dir / "artifacts"
    if art_dir.exists():
        shutil.rmtree(art_dir)
    art_entries = []
    for name, data in artifacts_data.items():
        doc = {"schema": f"forgebench.repo-intel.{name}", **header, "data": data}
        rel = f"artifacts/{name}.json"
        digest = write_json(out_dir / rel, doc)
        art_entries.append({"name": name, "path": rel, "sha256": digest, "bytes": (out_dir / rel).stat().st_size,
                            "schema": f"forgebench.repo-intel.{name}", "schema_version": ARTIFACT_SCHEMA_VERSION,
                            "records": _records(name, data)})

    lang_support = [{"name": l["name"], "files": l["files"], "bytes": l["bytes"], "share": l["share"],
                     "support": l["support"], "adapter": l["adapter"]} for l in tech["languages"]]
    manifest = {
        "schema": MANIFEST_SCHEMA, "schema_version": MANIFEST_SCHEMA_VERSION,
        "engine": {"name": ENGINE_NAME, "version": ENGINE_VERSION,
                   "adapters": [{"name": a.name, "version": a.version, "extensions": list(a.extensions),
                                 "grammar": {p: _ver(p) for p in a.grammar_package.split("+")}} for a in ADAPTERS],
                   "runtime": {"tree-sitter": _ver("tree-sitter")}},
        "repository": {
            "source": snap.source, "source_kind": snap.source_kind, "remote_url": snap.remote_url,
            "commit": snap.commit, "ref_requested": snap.ref_requested, "branch": snap.branch,
            "commit_meta": snap.commit_meta, "is_shallow": snap.is_shallow,
            "working_tree_dirty": bool(snap.dirty_files), "dirty_files": snap.dirty_files,
            "snapshot_id": snap.snapshot_id, "submodules": snap.submodules,
        },
        "analysis_options": {"excludes": ex, "max_file_bytes": max_file_bytes, "submodules_fetched": submodules,
                             "shallow": shallow, "executes_repository_code": False},
        "languages": lang_support,
        "summary": {
            "files_in_snapshot": len(snap.files) + len(snap.skipped), "files_analysable": len(snap.files),
            "files_parsed": pstats["parsed"], "files_with_parse_errors": pstats["files_with_parse_errors"],
            "adapter_failures": len(pstats["failed"]), "files_skipped": len(snap.skipped),
            "symbols": len(symbols), "imports": len(ix.imports),
            "call_edges": callgraph["stats"]["internal_edges"],
            "endpoints": apis["stats"]["endpoints"], "orm_models": db["stats"]["models"],
            "test_cases": tests["stats"]["test_cases"], "frameworks": [f["name"] for f in tech["frameworks"]],
            "test_frameworks": [t["name"] for t in tech["test_frameworks"]],
            "package_managers": [p["name"] for p in tech["package_managers"]],
        },
        "artifacts": art_entries,
        "evidence_model": {"fields": ["file", "lines", "method", "confidence", "basis"],
                           "commit_binding": "every artifact header carries 'commit' and 'snapshot_id'; evidence inside refers to that commit",
                           "confidence": ["high", "medium", "low"], "basis": ["observed", "inferred"]},
        "limitations": LIMITATIONS,
    }
    mtext = dumps(manifest)
    (out_dir / "manifest.json").write_bytes(mtext.encode())
    report = render_report(manifest, artifacts_data)
    (out_dir / "report.md").write_bytes(report.encode())
    timings["total"] = round(time.perf_counter() - t0, 3)
    run = {"timings_sec": timings, "parse": {k: v for k, v in pstats.items() if k != "failed"},
           "cache_dir": str(cache_dir) if cache_dir else None, "manifest_sha256": sha256_bytes(mtext.encode())}
    (out_dir / "run.json").write_text(dumps(run), "utf-8")
    log(f"[done] {timings['total']}s -> {out_dir / 'manifest.json'}")
    return manifest


def _records(name, data):
    counts = {
        "files": lambda d: len(d["files"]), "tech": lambda d: len(d["dependencies"]),
        "symbols": lambda d: len(d["symbols"]), "references": lambda d: len(d["imports"]) + len(d["references"]),
        "dependencies": lambda d: len(d["file_graph"]["edges"]), "callgraph": lambda d: len(d["edges"]),
        "architecture": lambda d: len(d["file_layers"]), "api": lambda d: len(d["endpoints"]),
        "database": lambda d: len(d["models"]), "tests": lambda d: len(d["test_cases"]),
        "diagnostics": lambda d: len(d["parse_errors"]) + len(d["adapter_failures"]),
    }
    return counts[name](data)

"""ForgeBench command line.

  forgebench intel analyze <repo-url-or-path> [--ref SHA|branch] [--out DIR] [...]
  forgebench intel validate <out-dir>
  forgebench intel query <out-dir> {symbol,callers,callees,endpoints,tests-for} [TEXT]
  forgebench discover run <intel-out> --repo <checkout> [--out DIR] [--limit N]
  forgebench discover validate <features.json or dir>
  forgebench task generate|validate ...                          (Phase 4)
  forgebench harbor export <package-or-dir>... --repo <checkout> [--repo ...] --out DIR
  forgebench harbor validate <harbor-task-or-dir>... [--packages DIR] --jobs DIR [--negatives N]
  forgebench eval run|report|ingest|list|annotate ...                (Phase 6)
  forgebench bench report --features F --packages DIR --harbor-jobs DIR --eval-db DB --out DIR   (Phase 7)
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

    hb = sub.add_parser("harbor", help="Harbor task export and local validation")
    hsub = hb.add_subparsers(dest="cmd", required=True)
    he = hsub.add_parser("export", help="export accepted task packages as Harbor task directories")
    he.add_argument("packages", nargs="+", help="package directories, or directories containing packages (batch)")
    he.add_argument("--repo", action="append", required=True, help="checkout holding the packages' starting commit (repeatable)")
    he.add_argument("--out", required=True)
    he.add_argument("--overwrite", action="store_true")
    he.add_argument("--track1", action="store_true", help="export Click tasks for the India Harbor 0.25 contract")
    he.set_defaults(fn=cmd_harbor_export)
    hv = hsub.add_parser("validate", help="harbor lint + oracle (reward 1) + nop (reward 0) + negative checks (reward 0)")
    hv.add_argument("tasks", nargs="+", help="Harbor task directories, or directories containing them")
    hv.add_argument("--packages", help="directory of the source ForgeBench packages (enables the negative checks)")
    hv.add_argument("--jobs", required=True, help="directory for Harbor job output and validation reports")
    hv.add_argument("--negatives", type=int, default=None, help="at most N negative checks per task (0 = none; default all)")
    hv.set_defaults(fn=cmd_harbor_validate)

    ev = sub.add_parser("eval", help="agent evaluation and difficulty calibration through Harbor (Phase 6)")
    esub = ev.add_subparsers(dest="cmd", required=True)
    er = esub.add_parser("run", help="run an experiment file through Harbor and record it in the results database")
    er.add_argument("experiment", help="experiment TOML (see configs/experiments/)")
    er.add_argument("--resume", help="experiment id to resume (re-ingests finished jobs, resumes unfinished ones)")
    er.add_argument("--plan", action="store_true", help="only print the Harbor job configs that would run")
    er.add_argument("--report", help="write reports to this directory afterwards")
    er.set_defaults(fn=cmd_eval_run)
    eg = esub.add_parser("ingest", help="record an existing Harbor job directory under an experiment file's agents")
    eg.add_argument("experiment", help="experiment TOML whose agents the job used")
    eg.add_argument("job_dir")
    eg.add_argument("--id", help="experiment id to store under (default: <name>@ingest-<job name>)")
    eg.set_defaults(fn=cmd_eval_ingest)
    ep = esub.add_parser("report", help="metrics, calibration, failure analysis, feedback -> Markdown + JSON")
    ep.add_argument("db", help="results database (SQLite)")
    ep.add_argument("--experiment", action="append", help="experiment id (repeatable; default: all)")
    ep.add_argument("--out", required=True)
    ep.add_argument("--settings", help="TOML overriding [calibration] / [feedback] for this report")
    ep.set_defaults(fn=cmd_eval_report)
    el = esub.add_parser("list", help="experiments in a results database")
    el.add_argument("db")
    el.set_defaults(fn=cmd_eval_list)
    ea = esub.add_parser("annotate", help="add a manual failure label to a trial (e.g. architecture)")
    ea.add_argument("db")
    ea.add_argument("trial_id")
    ea.add_argument("category")
    ea.add_argument("--note", default="")
    ea.add_argument("--author", default="")
    ea.set_defaults(fn=cmd_eval_annotate)

    bb = sub.add_parser("bench", help="dataset and benchmark quality report (Phase 7)")
    bsub = bb.add_subparsers(dest="cmd", required=True)
    br = bsub.add_parser("report", help="funnel, validity, reference, regression, mutation, Harbor, diversity, agents")
    br.add_argument("--features", action="append", default=[], help="Phase 3 features.json (repeatable)")
    br.add_argument("--packages", action="append", default=[], help="directory of task packages (repeatable)")
    br.add_argument("--harbor-jobs", action="append", default=[], help="directory of harbor validate jobs (repeatable)")
    br.add_argument("--eval-db", action="append", default=[], help="evaluation results database (repeatable)")
    br.add_argument("--experiment", action="append", help="limit agent results to these experiment ids")
    br.add_argument("--out", required=True)
    br.set_defaults(fn=cmd_bench_report)
    bp = bsub.add_parser("repro", help="reproducibility audit: recompute every pin of accepted packages from fresh clones")
    bp.add_argument("packages", nargs="+", help="package directories, or directories containing packages")
    bp.add_argument("--repo", action="append", required=True, help="checkout holding the pinned commits (repeatable)")
    bp.add_argument("--harbor-tasks", action="append", default=[], help="directory of exported Harbor tasks")
    bp.add_argument("--harbor-jobs", action="append", default=[], help="directory of harbor validate jobs")
    bp.add_argument("--eval-db", action="append", default=[], help="evaluation results database")
    bp.add_argument("--out", required=True)
    bp.set_defaults(fn=cmd_bench_repro)

    a = p.parse_args(argv)
    return a.fn(a)


def _expand(paths, marker: str) -> list[Path]:
    out = []
    for p in map(Path, paths):
        if (p / marker).exists():
            out.append(p)
        elif p.is_dir():
            out += sorted(d for d in p.iterdir() if (d / marker).exists())
    return out


def cmd_harbor_export(a) -> int:
    from .harbor.exporter import ExportError, export
    status = 0
    pkgs = _expand(a.packages, "task.json")
    if not pkgs:
        print("no task packages found")
        return 1
    exported = 0
    for d in pkgs:
        doc = json.loads((d / "task.json").read_text("utf-8"))
        if doc.get("verdict") != "accepted":
            print(f"{d.name}: skipped ({doc.get('verdict')})")
            continue
        try:
            meta = export(d, [Path(r) for r in a.repo], Path(a.out), overwrite=a.overwrite, track1=a.track1)
            v = meta["validation"]["required_tests"]
            print(f"{d.name}: exported ({v['feature']} feature + {v['regression']} regression tests)")
            exported += 1
        except ExportError as e:
            print(f"{d.name}: FAILED {e}")
            status = 1
    if exported == 0 and status == 0:
        print("nothing exported: no accepted package among the inputs")
        return 2
    return status


def cmd_harbor_validate(a) -> int:
    from .harbor.oracle import HarborError, validate
    status = 0
    rows = []
    for t in _expand(a.tasks, "task.toml"):
        pkg = Path(a.packages) / t.name if a.packages else None
        try:
            rep = validate(t, pkg if pkg and pkg.exists() else None, Path(a.jobs), negatives=a.negatives)
        except HarborError as exc:
            print(f"{t.name}: FAILED {exc}")
            status |= 2
            continue
        rows.append(rep)
        status |= 0 if rep["valid"] else 2
    for r in rows:
        neg = [n.get("reward") for n in r["negatives"]]
        print(f"{r['task']}: {'VALID' if r['valid'] else 'INVALID'}  lint={r['checks']['lint']} "
              f"oracle={r['oracle']['reward']} nop={r['nop']['reward']} negatives={neg}")
    return status


def cmd_task_generate(a) -> int:
    from .tasks.engine import generate
    status = 0
    for fid in a.feature:
        doc = generate(Path(a.intel_out), Path(a.features), Path(a.repo), fid, Path(a.out), Path(a.work), workers=a.workers)
        print(f"{doc['task_id']}: {doc['verdict']}" + (f" (failed: {', '.join(doc['failed_checks'])})" if doc.get("failed_checks") else ""))
        status |= 0 if doc["verdict"] == "accepted" else 2
    return status


def cmd_bench_report(a) -> int:
    from .benchmark.report import collect, summarise, write
    data = collect([Path(x) for x in a.features], [Path(x) for x in a.packages], [Path(x) for x in a.harbor_jobs],
                   [Path(x) for x in a.eval_db], a.experiment)
    s = summarise(data)
    write(Path(a.out), data, s)
    f = s["funnel"]
    print(f"discovered {f['discovered']}, attempted {f['attempted']}, accepted {f['accepted']}, "
          f"Harbor-valid {f['harbor_valid']} -> {Path(a.out) / 'report.md'}")
    return 0


def cmd_bench_repro(a) -> int:
    from .benchmark.repro import audit, write
    res = audit([Path(x) for x in a.packages], [Path(x) for x in a.repo], [Path(x) for x in a.harbor_tasks],
                [Path(x) for x in a.harbor_jobs], [Path(x) for x in a.eval_db])
    write(Path(a.out), res)
    bad = [r["task_id"] for r in res if not r["passed"]]
    print(f"{len(res)} accepted packages audited, {len(res) - len(bad)} reproducible"
          + (f"; failing: {bad}" if bad else "") + f" -> {Path(a.out) / 'repro.md'}")
    return 1 if bad else 0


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


def cmd_eval_run(a) -> int:
    from .evaluation import config, orchestrator
    exp = config.load(a.experiment)
    if a.plan:
        config.check_policy(exp)
        tasks = exp.task_dirs()
        jobs = orchestrator.plan_jobs(exp, f"{exp.name}@plan", tasks, Path("<controls>"))
        print(json.dumps(jobs, indent=1))
        n = sum(len(j["config"]["tasks"]) * len(j["config"]["agents"]) * j["config"]["n_attempts"] for j in jobs)
        print(f"{len(jobs)} Harbor job(s), {n} trials")
        return 0
    exp_id = orchestrator.run_experiment(exp, resume=a.resume)
    if a.report:
        from .evaluation import reports, store
        rep = reports.build(store.connect(exp.db), [exp_id])
        for p in reports.write(rep, Path(a.report)):
            print("wrote", p)
    return 0


def cmd_eval_ingest(a) -> int:
    from .evaluation import config, orchestrator, store
    exp = config.load(a.experiment)
    job_dir = Path(a.job_dir)
    hcfg = json.loads((job_dir / "config.json").read_text("utf-8"))
    ids = {}
    for spec in exp.agents:
        for c in hcfg.get("agents") or []:
            if (c.get("import_path") or c.get("name")) == spec.label and (c.get("model_name") or None) == spec.model:
                ids[orchestrator.agent_key(c)] = spec.id
    exp_id = a.id or f"{exp.name}@ingest-{job_dir.name}"
    db = store.connect(exp.db)
    store.put_experiment(db, exp_id, exp.name, f"ingested from {job_dir}", "", exp.raw,
                         orchestrator.provenance(exp), status="ingested")
    for spec in exp.agents:
        store.put_agent(db, exp_id, spec)
    n = orchestrator.ingest_job(db, exp_id, job_dir, ids, {}, hcfg)
    store.number_attempts(db, exp_id)
    print(f"{exp_id}: {n} trials ingested into {exp.db}")
    return 0


def cmd_eval_report(a) -> int:
    import tomllib
    from .evaluation import reports, store
    settings = tomllib.loads(Path(a.settings).read_text("utf-8")) if a.settings else None
    rep = reports.build(store.connect(a.db), a.experiment, settings)
    for p in reports.write(rep, Path(a.out)):
        print("wrote", p)
    return 0


def cmd_eval_list(a) -> int:
    from .evaluation import store
    db = store.connect(a.db)
    for r in db.execute("SELECT e.experiment_id, e.status, e.started_at, COUNT(t.trial_id) n FROM experiments e "
                        "LEFT JOIN trials t ON t.experiment_id=e.experiment_id GROUP BY e.experiment_id "
                        "ORDER BY e.started_at"):
        print(f"{r['experiment_id']}  {r['status']}  {r['n']} trials")
    return 0


def cmd_eval_annotate(a) -> int:
    from .evaluation import store
    store.annotate(store.connect(a.db), a.trial_id, a.category, a.note, a.author)
    print("annotated", a.trial_id, a.category)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

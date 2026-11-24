# RepoDNA: integration recommendation

**Recommendation: optional, not in the core set. Use as a reference and an occasional
analysis aid; do not make ForgeBench depend on it.**

## Why not core

- What ForgeBench needs from it (git history and build/test detection) is narrow, and
  ForgeBench must do both more precisely itself: it needs the exact commits that introduce a
  feature and the exact commands that run the relevant tests, not repo-level statistics.
- Its call and dependency data is lexical and module-level; codegraph covers structure better.
- Its Rust crates are unpublished, so reuse means either subprocess calls to a large binary or
  vendoring (ruled out).

## Where it still helps

- During candidate-repo selection, `repodna analyze --format json` gives a quick summary
  (languages, build system, test framework, hotspots) for triage.
- Its artifact schema, evidence model and privacy presets are good patterns for ForgeBench's
  own task format.

## If used

Pin a release, call it as a subprocess with a sandboxed store location, read only the
artifact fields ForgeBench needs, and keep the Apache-2.0 NOTICE if any output that embeds
its content is redistributed.

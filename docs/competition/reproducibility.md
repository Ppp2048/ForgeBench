# Reproducibility

## What is pinned, and how it is checked

| Requirement | Mechanism | Checked by |
|---|---|---|
| Starting commit is pinned | `intel analyze --ref <sha>`. The manifest, features, package and Harbor task all record the commit, and the package also records the git tree hash. Generation clones the commit twice and requires identical trees. | gate check `start-reproducible`; audit `commit-pinned` |
| Dependencies are reproducible | The dependency image is built only from the repository's lockfiles (`uv.lock` + `pyproject.toml`, or `pom.xml` + wrapper properties) on digest-pinned base images. The image tag is a hash of the recipe text and the lockfile bytes. | audit `lockfiles`, `recipe-pinned`, `image-tag`, `image-present` |
| Generated tasks are versioned | `task.json` records: schema version, engine name and version, adapter; the sha256 of the Phase 2 manifest and of the Phase 3 features; the sha256 of `reference.patch` and `tests.patch`; image id; base-image digests. The Harbor task's `forgebench.json` repeats the package checksums and lists the sha256 of every exported file. Harbor's own `task_checksum` is stored with every evaluation trial. | `forgebench task validate`; audit `package-integrity`, `harbor-provenance` |
| Reference implementations can be reapplied | `reference.patch` and `tests.patch` are plain git diffs with LF endings that apply to a fresh clone of the commit. The test files they produce are byte-identical to the package's `tests/`. | audit `reference-reapplies` |
| Test outcomes are consistent | Feature tests run on the reference and then twice more (reruns), and must agree. The base suite is cached per commit and image. | gate check `deterministic`; audit `outcomes-consistent` |
| Harbor tasks can be rerun | Harbor validation runs the oracle (reward 1), nop (reward 0) and negative solutions (reward 0). Phase 6 reran every Phase 5 task (oracle ×2, nop ×1) in separate Harbor jobs from the validation runs, with the same rewards. | audit `harbor-reruns` (every recorded oracle and nop trial) |
| Analysis is deterministic | Phases 2–3 produce byte-identical `manifest.json` and `features.json` from the same commit (checked on petclinic and nestjs in Phase 3, and on FlashNotes in Phase 7). | [results.md](results.md#reproducibility) |

The audit is a command. It recomputes each value from a fresh clone and compares it with what was recorded:

```powershell
.venv\Scripts\forgebench.exe bench repro <packages-dir> --repo <checkout> --harbor-tasks <harbor-tasks-dir> --harbor-jobs <harbor-validate-jobs-dir> --eval-db <results.sqlite> --out <dir>
```

Measured outcome: all 9 accepted tasks pass all 10 checks ([evidence/repro-audit.md](evidence/repro-audit.md)).
A from-scratch rerun of the FlashNotes demonstration reproduced every pipeline output byte for byte
([results.md](results.md#reproducibility)).

## Reproducing everything from scratch

Requirements:
- Windows, macOS or Linux, with Docker (Linux engine) and git;
- Python 3.13 with `uv`;
- Harbor 0.27.0 in its own virtual environment (`FORGEBENCH_HARBOR` points to its `harbor` executable);
- about 15 GB of free disk space for images (set `FORGEBENCH_TMP` to a drive with space).

```powershell
uv venv --python 3.13 .venv; uv pip install -e ".[dev]" --python .venv\Scripts\python.exe
```

```powershell
.venv\Scripts\python.exe -m pytest
```

### One repository, end to end (the demonstration)

```powershell
.venv\Scripts\python.exe scripts\demo.py --repo https://github.com/0010aor/FlashNotes.git --ref 4f0b0de337a6026e6a3f69a673909f07fd4c141d --work out\demo-flashnotes
```

See [demo.md](demo.md) for what each step does and what to expect.

### The full dataset

The commands below are the ones the results came from. Replace `out` with a directory of your choice.

1. Repository intelligence at the pinned commits:

   | Repository | Commit |
   |---|---|
   | fastapi/full-stack-fastapi-template | `77e550a73bb49dd2967622c5ed11bf7a49603c93` |
   | spring-projects/spring-petclinic | `500158f732419217507c7656904b8e6aa1bcc0d6` |
   | 0010aor/FlashNotes | `4f0b0de337a6026e6a3f69a673909f07fd4c141d` |

   ```powershell
   .venv\Scripts\forgebench.exe intel analyze <url> --ref <commit> --out out\intel\<name> --validate
   ```
2. Feature discovery:
   ```powershell
   .venv\Scripts\forgebench.exe discover run out\intel\<name> --repo out\intel\<name>\_work\checkout --out out\discover\<name> --limit 12
   ```
3. Task generation for the accepted feature ids. Each id is recorded in [results.md](results.md#tasks).
   ```powershell
   .venv\Scripts\forgebench.exe task generate out\intel\<name> --features out\discover\<name>\features.json --repo out\intel\<name>\_work\checkout --feature <F-id> --out out\packages --work out\work --workers 2
   ```
4. Export and Harbor validation:
   ```powershell
   .venv\Scripts\forgebench.exe harbor export out\packages --repo out\intel\<name>\_work\checkout --out out\harbor-tasks
   ```
   ```powershell
   .venv\Scripts\forgebench.exe harbor validate out\harbor-tasks --packages out\packages --jobs out\harbor-jobs
   ```
5. Evaluation (free agents) and reports:
   ```powershell
   .venv\Scripts\forgebench.exe eval run configs\experiments\phase6-controls.toml --report out\eval-report
   ```
   ```powershell
   .venv\Scripts\forgebench.exe bench report --features out\discover\<name>\features.json --packages out\packages --harbor-jobs out\harbor-jobs --eval-db <db> --out out\bench-report
   ```

### What will differ on another machine

- **Image ids for the Maven profile** may differ, because the image is resolved by running the build once with
  the network. The image *tag* (the inputs) and the offline proof are the same. The Python images install only
  from lockfiles with `--frozen`.
- **Timings** (generation seconds, trial seconds) depend on the machine.
- **Harbor trial ids and job names** are generated per run. The task checksum and rewards are the comparable
  values.
- **Upstream availability.** If a repository is deleted or rewritten upstream, its commit cannot be cloned again.
  The manifests and packages record the commit and tree hash, so a mirror can be verified.

# Repository licensing review

Date: 2026-11-24. **[O]** = observed in the local checkouts at the pinned commits (no downloads). **[I]** = inferred.
This is an engineering review, not legal advice. Public distribution should be confirmed by someone qualified.

## 1. Repositories

| Repository | Commit | Licence | Exact source | Notice obligations |
|---|---|---|---|---|
| fastapi/full-stack-fastapi-template | `77e550a73bb4` | **MIT** | `LICENSE`: "MIT License, Copyright (c) 2019 Sebastián Ramírez" [O] | Keep the copyright and permission notice in all copies or substantial portions |
| spring-projects/spring-petclinic | `500158f73241` | **Apache-2.0** | `LICENSE.txt` (full Apache 2.0 text); no `NOTICE` file at the root [O]; source files carry Apache headers [O, spot-checked] | Give recipients a copy of the licence; keep copyright/licence headers; **modified files must carry prominent notices that they were changed** (§4(b)); include any NOTICE content (none at root) |
| lujakob/nestjs-realworld-example-app (not used in Phase 4) | `c1c2cc4e448b` | **ISC, declared only** | `package.json` has `"license": "ISC"`; **there is no LICENSE file and no copyright line** in the repository [O]. The README is copied from a different project (title "Node/Express/Mongoose Example App", Travis badge for anishkny/node-express-realworld-example-app) [O] | Unclear: ISC requires keeping "the above copyright notice", but there is none. **Unresolved.** |
| more-itertools (Phase 2 only) | n/a | n/a: no Phase 4 tasks | n/a | n/a |

## 2. What each artifact contains

| Artifact | Upstream material inside? | Notes |
|---|---|---|
| `spec.md`, `task.json`, `validation/report.md` | Names of upstream symbols, paths and endpoints only; no code [O] | ForgeBench-authored text |
| `reference.patch` | **Yes, small amounts:** 3 context lines per hunk from upstream files, plus ForgeBench-written code that modifies upstream files [O] | The patched result is a modified upstream file (Apache §4(b) marking applies to petclinic) |
| `tests.patch` / `tests/` | ForgeBench-written test code that imports upstream modules and follows upstream test conventions; context lines when a test patches an existing file [O] | Mostly original; uses upstream APIs |
| `mutants.json` | Lines of the reference (ForgeBench code) and mutated variants [O] | ForgeBench-authored |
| `validation/runs/*` (stdout, JUnit) | Upstream test names, log output, stack traces mentioning upstream code [O] | Not copied into the repo docs |
| `environment/Dockerfile` | ForgeBench-authored [O] | — |
| fastapi environment image | Third-party Python packages resolved from `uv.lock` (each under its own licence); **no app source**, which is mounted at run time [O, `profiles.py` image spec] | Image redistribution = redistribution of all those packages + Debian base (`python:3.14-slim`) |
| petclinic environment image | **The complete upstream source tree** (copied into the build context) + every Maven dependency and plugin + Eclipse Temurin JDK (GPLv2 with Classpath Exception) + Debian/Ubuntu base [O for source copy; I for the licence mix] | Image redistribution = redistribution of the upstream source and a large third-party set |
| Harbor tasks (Phase 5, planned) | The agent image **must contain the upstream repository at the starting commit**, or the agent has nothing to work on [I] | Every exported task redistributes upstream source |
| Postgres sidecar `pgvector/pgvector:pg16` | PostgreSQL licence + pgvector (PostgreSQL licence) [I] | Pulled by reference, not rebuilt |

## 3. By use

| Use | fastapi (MIT) | petclinic (Apache-2.0) | nestjs (ISC, undeclared holder) |
|---|---|---|---|
| 1. Internal experimentation (this machine, this team) | OK | OK | OK to analyse; the code was not modified or distributed [I] |
| 2. Private benchmark use (shared with named collaborators, not public) | OK if copies keep `LICENSE` [I] | OK if copies keep `LICENSE.txt` and modified files are marked [I] | Defer: the licence is unclear |
| 3. Public distribution of task packages | Allowed by MIT, with the notice in every package [I] | Allowed by Apache-2.0, with the licence text, headers kept and change notices on modified files [I] | **Not recommended** until the licence is clarified |
| 4. Publishing datasets or container images | Also needs third-party notices for everything in the image (an SBOM + licence inventory of `uv.lock` packages and the Debian base) [I] | Same, plus the JDK and Maven dependency licences [I] | No |

The open-source licence alone does **not** settle these:
- third-party dependency licences inside images;
- trademarks: "Spring" and "FastAPI" names in dataset titles;
- whether test logs and trajectories may be republished;
- the nestjs licence gap.

## 4. Recommendations

1. **Approve internal development and private benchmark use** of fastapi-template and spring-petclinic. That is the
   default recommendation, and it is supported.
2. **No public packages, datasets or images** until:
   - every exported task carries a `LICENSES/` folder (the upstream `LICENSE`, plus a `NOTICE.md` naming the upstream
     repository, commit and the files the reference modifies);
   - images have a generated SBOM and licence inventory;
   - someone qualified has reviewed the above.
3. Phase 5 should **already write** the `LICENSES/` folder and the modified-files notice into every exported task.
   It costs little and avoids retrofitting.
4. nestjs-realworld: keep it excluded from any distribution until its licence holder and terms are clarified.

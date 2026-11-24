# Base-image reproducibility

Date: 2026-11-24. **[O]** = observed, **[I]** = inferred. No image was pulled or rebuilt, and no Dockerfile was
changed.

## 1. Inventory

| Environment | Base image (tag in Dockerfile) | Digest | How the digest is known |
|---|---|---|---|
| fastapi-template | `python:3.14-slim` | `sha256:9aaa4740…` (recorded in package) | Build log, parsed by the engine [O] |
| fastapi-template | `ghcr.io/astral-sh/uv:0.9.7` (`COPY --from`) | `sha256:ba4857bf…` (recorded) | Build log [O] |
| fastapi-template sidecar | `pgvector/pgvector:pg16` | `sha256:131dcf7f…` (recorded) | Local image store [O] |
| spring-petclinic | `maven:3.9-eclipse-temurin-17` | `sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584` | **Not in the package** ("digest not recorded": the image was built before digest parsing existed). Recovered from `docker buildx history inspect oywnd1qztb20d08imjnq9pu0h` [O] |

All Dockerfile `FROM` lines use **tags only**; no `@sha256` is pinned [O]. Image sizes: fastapi env 672 MB,
petclinic env 1.33 GB [O].

## 2. Risk

A tag such as `python:3.14-slim` or `maven:3.9-eclipse-temurin-17` moves with every upstream patch release [I]. A
rebuild in a month could change Python, the JDK or Debian packages, and silently change test behaviour. Today
reproducibility depends on the local build cache. `harbor lint` flags unpinned images (`unpinned-image`) [O, Phase
1.5 notes].

## 3. Options

| Option | Reproducibility | Cost |
|---|---|---|
| A. Keep tags, record digests (today) | Auditable, not reproducible | None |
| **B. Pin `FROM name:tag@sha256:…`** (recommended) | Reproducible as long as the registry keeps the digest | Dockerfile text changes → new environment tag → base-suite cache miss → **all 8 tasks must be re-validated** (≈25 min fastapi + ≈60 min petclinic) |
| C. B + mirror the base images to a private registry | Reproducible even if upstream deletes digests | Registry + storage; only needed for publication |

**Downloads for B:** probably none, since the pinned digests are those already in the local cache [I]. This must be
confirmed when the build runs; if Docker tries to pull, that is a download needing approval.

## 4. Recommendation

1. Make pinning (option B) the **first step of Phase 5**, before exporting, because every Harbor task copies the
   environment Dockerfile and re-validation is needed anyway once.
2. The engine writes the pinned reference into the Dockerfile from the recorded digest, and fails if a digest is
   unknown (instead of reporting "not recorded").
3. Record the Maven offline-repository and `uv.lock` hashes as they are (already deterministic inputs [O]).
4. Option C only before any public release.

**Needs your approval:** re-building the two environment images with pinned `FROM` lines (no new downloads expected)
and re-running the 8 validations (≈1.5 h of local compute).

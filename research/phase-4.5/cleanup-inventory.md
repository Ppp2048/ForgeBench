# Cleanup inventory (read-only)

Date: 2026-11-24. **Nothing was deleted.** Each item needs your separate, explicit approval. Sizes are as reported by
Docker / the filesystem; shared image layers mean the space actually reclaimed is lower than the sum [I].

| # | Item | Size | Referenced by | Safe to delete? |
|---|---|---|---|---|
| 1 | `%LOCALAPPDATA%\docker-secrets-engine.stale-20261124` | 0 B (reparse point) | Nothing; renamed during the Docker move [O] | Yes |
| 2 | `%LOCALAPPDATA%\Docker\run.stale-20261124` | 0 B | Nothing [O] | Yes |
| 3 | `%LOCALAPPDATA%\Docker\run.stale-20261124b` | 0 B | Nothing [O] | Yes |
| 4 | `D:\DockerDesktop\wsl\main\ext4.vhdx` (copy) | 96 MB | Unused; Docker runs `main` from C: [O] | Yes |
| 5 | Image `forgebench-env-petclinic:66318649ec93` (`1c0d0ca69908`) | 1.33 GB | No package or container; superseded tag [O] | Yes |
| 6 | Image `forgebench-env-fastapi-template:2fb6ea6535a8` (`e5b28ca99a12`) | 672 MB | No package or container; superseded tag [O] | Yes |
| 7 | Image `forgebench-proto-py312:1` | 210 MB | `research/phase-1.5/prototype/validate_feature.py` and docs [O] | **Keep** (reproduces Phase 1.5) |
| 8 | `tool-builds/cargo-target` | 1.05 GB | Build output of a Phase 1 tool [O] | Yes (rebuildable) |
| 9 | `tool-builds/cgc-*` | ~0.3 GB | Phase 1 tool evaluation [O] | Probably yes |
| 10 | `tool-builds/phase15` | 0.30 GB | Holds the Harbor 0.27.0 venv | **Keep** (Phase 5) |
| 11 | `tool-builds/phase2`, `tool-builds/phase4` | 0.07 GB | Evidence and packages | **Keep** |
| 12 | Git branch `backup/pre-author-rewrite` (local) | — | Pre-rewrite history (old author) | Yes, once you are satisfied with the rewrite |

Also observed, not a cleanup item: `docker system df` fails with "failed to calculate image disk usage: lstat
…snapshots/1714/fs: no such file" [O]. A dangling snapshot record; harmless so far. A Docker prune would likely clear
it, but that needs approval.

Potential reclaim: about 3 GB (items 4–6, 8–9) on D: plus the `tool-builds` drive. C: is not helped by any of these.

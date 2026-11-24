# Execution environment recommendation

Date: 2026-11-24. **[O]** = observed, **[I]** = inferred. No power settings were changed.

## 1. Observed facts

- Docker Desktop (WSL2) with ~8 GB RAM and 12 CPUs for the VM [O].
- Per-task validation: fastapi ≈5 min, petclinic 14–26 min [O].
- **Modern Standby paused the VM twice** (13:27–14:13 and 15:23–16:13 IST), which produced false timeouts. The gate
  now rejects timed-out evidence, so a pause causes a re-run, not a wrong acceptance [O].
- Disk: C: 9.3 GB free (shrinking because of other software), D: 135.4 GB free. Docker data is on D: [O]. The
  C:-full incident crashed Docker earlier [O].

## 2. Options

| | Laptop (today) | CI runners (e.g. GitHub Actions) | Dedicated server / cloud VM |
|---|---|---|---|
| Cost | None | Free tier limited; petclinic images (1.3 GB) and 20-min jobs consume minutes fast [I] | Monthly cost [I] |
| Reliability | Standby and disk risks [O] | Clean, but no persistent build cache unless configured [I] | Highest |
| Throughput | 2 workers | Parallel jobs | Scales |
| Security | Local only | Upstream code runs in a shared runner; no secrets needed for Phase 5 [I] | You control it |
| Suited for | Phase 5 (8 tasks, LLM-free) | Smoke tests per commit (lint + 1 fastapi oracle) | Phase 6 agent runs, tens to hundreds of tasks |

## 3. Recommendation

**Phase 5 on the laptop**, under these rules:
1. Plugged in, lid open, keep-awake requested by the app while runs are active (it prevents idle sleep only).
2. At most 2 parallel workers; each run writes a log; timed-out runs are rejected and re-run, never accepted.
3. Check C: free space before long runs (> 5 GB); Docker data stays on D:.
4. Long runs go into the background with progress logs.

Later: add a CI smoke job when the exporter is stable; decide on a server only when Phase 6 (agents) is approved.

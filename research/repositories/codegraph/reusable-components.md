# codegraph: reusable components

Categories: **1** directly reusable · **2** reusable through an adapter ·
**3** architectural reference only · **4** not relevant.

| Capability | Evidence | Class | How ForgeBench would use it |
|---|---|---|---|
| Index a repo into a symbol + call graph | `codegraph index`, `src/index.rs` | **1** | Run the released binary as an external tool on each source repo |
| Callers / callees / refs / impact queries | `query.rs`, CLI `--json` | **2** | Thin subprocess adapter that calls `codegraph --json` and maps results into ForgeBench's own types |
| Per-edge confidence | `model.rs` `Confidence` | **2** | Filter to `exact`/`likely` when scoping a task |
| `hotspots` (fan-in, fan-out, dead-code candidates) | `query.rs:1787` | **2** | Candidate ranking signal |
| SQLite schema | `store.rs:20-112` | **3** | Reference for ForgeBench's own task/candidate store; do not read their DB directly (schema may change) |
| Read-only MCP server | `mcp.rs` | **3** | Pattern for exposing ForgeBench data to agents later |
| DOT / Mermaid export | `render.rs`, `dot` | **2** | Diagrams for task documentation; render with Graphviz |
| Accuracy benchmark harness | `bench/`, `docs/ACCURACY.md` | **3** | Pattern for validating ForgeBench's own extraction |
| Agent eval harness | `evals/agent/` | **3** | Reference for comparing agent arms; Harbor replaces it |
| Watch mode | `watch.rs` | **4** | ForgeBench works on fixed commits |
| Browser/wasm build | `crates/codegraph-web` | **4** | |

License MIT: binary use and adaptation are fine with attribution [O].

# CodeGraphContext: reusable components

**1** directly reusable · **2** through an adapter · **3** reference only · **4** not relevant.

| Capability | Evidence | Class | Use in ForgeBench |
|---|---|---|---|
| Symbol/call graph for languages codegraph lacks | `tools/languages/` | **2** | Only if ForgeBench must support Java, C#, Kotlin, Ruby or PHP repos; call `cgc` via an adapter with a sandboxed home and KuzuDB |
| HTTP endpoint extraction (`http_method`, `http_path`) | `embedded_schema.py` Function | **3** | Idea for describing web features in task instructions |
| Call-edge confidence + resolution method | `CALLS` rel table | **3** | Same idea as codegraph's confidence; codegraph's is measured |
| Property-graph schema | `core/embedded_schema.py` | **3** | Reference if ForgeBench ever needs a graph DB (not planned) |
| SCIP ingestion | `tools/scip_indexer.py` | **3** | Pattern for using compiler-grade indexes as ground truth |
| Pluggable DB backends | `core/database_*.py` | **4** | ForgeBench does not need a graph DB |
| Bundles and registry | `cgc_bundle.py`, `bundle_registry.py` | **4** | |
| Visualisation server, FastAPI, k8s | `viz/`, `api/`, `k8s/` | **4** | |
| Architectural change simulation | `simulator.py` | **4** | |

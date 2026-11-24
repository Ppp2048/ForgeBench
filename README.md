# ForgeBench

ForgeBench will generate realistic, verifiable feature-development tasks from existing
software repositories and export them to the Harbor evaluation framework.

**Status:** Phase 4 complete. Feature candidates become validated task packages:
- a spec, a reference patch and native tests;
- sandboxed fail-to-pass and pass-to-pass runs;
- mutation analysis and a quality gate.

Run it with `forgebench task generate`. See [docs/tasks/README.md](docs/tasks/README.md) and
[docs/tasks/validation.md](docs/tasks/validation.md). Harbor export has not started.

| Phase | Output |
|---|---|
| 0–1 | Environment and research on 7 external repositories: `research/` |
| 1.5 | Tool feasibility: `research/phase-1.5/` |
| 2 | Repository Intelligence Engine: `src/forgebench/intel/`, documented in `docs/intel/` |
| 3 | Feature discovery and change impact: `src/forgebench/discover/`, documented in `docs/discover/` |
| 4 | Task generation and verification: `src/forgebench/tasks/`, documented in `docs/tasks/` (needs Docker) |

## Repository Intelligence Engine

Turns a git URL or local path into a versioned, evidence-backed manifest of the repository at
one commit. The manifest covers:
- languages and dependencies;
- symbols, call graph and dependency graphs;
- architecture;
- API endpoints, ORM models and migrations;
- tests.

The engine is fully deterministic. It never executes repository code and makes no LLM calls.

```powershell
uv venv --python 3.13 .venv; uv pip install -e ".[dev]" --python .venv\Scripts\python.exe
```

```powershell
.venv\Scripts\forgebench.exe intel analyze https://github.com/spring-projects/spring-petclinic.git --out out\petclinic --validate
```

```powershell
.venv\Scripts\python.exe -m pytest
```

| Document | |
|---|---|
| [docs/intel/README.md](docs/intel/README.md) | Overview, CLI, pipeline, safety, incremental indexing, limitations |
| [docs/intel/manifest.md](docs/intel/manifest.md) | Manifest and artifact schema, evidence model |
| [docs/intel/language-support.md](docs/intel/language-support.md) | Language and framework support, call resolution and confidence |
| [docs/intel/validation.md](docs/intel/validation.md) | Validation on 4 real repositories |
| [docs/discover/README.md](docs/discover/README.md) | Phase 3 feature discovery |
| [docs/tasks/README.md](docs/tasks/README.md) | Phase 4 pipeline, sandbox, modules A–E, package format, adapters |
| [docs/tasks/validation.md](docs/tasks/validation.md) | Phase 4 results on fastapi-template and spring-petclinic |
| [docs/adr/0001-tree-sitter-primary-extractor.md](docs/adr/0001-tree-sitter-primary-extractor.md) | Why Tree-sitter adapters replaced codegraph (PAD-1) |

Supported languages: Python, TypeScript/JavaScript and Java, with full structural extraction.
About 40 other languages are detected and counted only, and are reported as such in every manifest.

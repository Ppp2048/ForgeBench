"""Repository intelligence engine.

Layers (each only depends on the ones above it):

1. ``ingest``     – obtain a pinned, read-only snapshot and the list of files to analyse.
2. ``adapters``   – per-language, deterministic Tree-sitter extraction of per-file facts.
3. ``detect``     – technology detection from manifests and config files (no execution).
4. analysers      – ``deps``, ``callgraph``, ``apis``, ``database``, ``testing``, ``architecture``
                    combine per-file facts into repository-level facts.
5. ``manifest``   – write versioned JSON artifacts and the manifest that references them.

No layer calls a language model. Interpretation (for example with architecture skills) is a
separate, later step that reads the manifest.
"""

ENGINE_NAME = "forgebench-intel"
ENGINE_VERSION = "0.1.0"
MANIFEST_SCHEMA = "forgebench.repo-intel.manifest"
MANIFEST_SCHEMA_VERSION = "1.0.0"

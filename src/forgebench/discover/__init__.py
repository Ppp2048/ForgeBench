"""ForgeBench feature discovery (Phase 3).

Reads a Repository Intelligence Manifest (Phase 2) plus the source checkout at the manifest's commit
and produces evidence-backed feature candidates. Everything here is deterministic and rule-based:

  intel.py       load + index the Phase 2 artifacts, verify the checkout matches the manifest
  source.py      verified source reader and source-level rule extraction (business rules, analogs)
  domain.py      domain model: entities, operations, capabilities, workflows, services, rules, integrations
  extensions.py  extension points (routers/controllers, services, repositories, models, DTOs,
                 abstractions, notification/event hooks)
  patterns.py    feature-pattern catalog -> raw candidates bound to concrete components
  impact.py      Change Impact Graph per candidate (nodes, edges, evidence, confidence)
  scoring.py     feasibility scoring (7 transparent, formula-based dimensions)
  selection.py   rejection rules and diversity control
  engine.py      orchestration and deterministic output
  report.py      Markdown feature report

No model-generated text or confidence is used. Scores are formulas over observed facts and every
input is recorded next to the score.
"""

DISCOVERY_ENGINE = "forgebench-discover"
DISCOVERY_VERSION = "0.1.0"
CANDIDATES_SCHEMA = "forgebench.feature-candidates"
CANDIDATES_SCHEMA_VERSION = "1.0.0"

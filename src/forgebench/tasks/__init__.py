"""ForgeBench task generation and verification (Phase 4).

Turns a discovered feature candidate (Phase 3) into a validated, self-contained task package:

  workspace.py   clean, verified clones at the exact starting commit; patch apply / checksum
  sandbox.py     Docker execution: dependency images (network only while building), test runs with
                 --network none or an --internal network shared only with service containers
  profiles.py    per-stack environment profiles (dependency image, service, test commands, result parsing)
  junit.py       JUnit XML parsing
  spec.py        Module A: task specification
  adapters/      Modules B + C: reference implementation and native tests per (framework, pattern)
  mutation.py    deliberate defects on the reference patch's lines (non-equivalent, valid mutants only)
  validate.py    Module D: the validation pipeline
  gate.py        Module E: quality gate
  package.py     task package writer, schema and checksums
  engine.py      orchestration

Generated code (reference patches, tests, mutants) and repository code are only ever executed inside
containers; the host only runs git and docker.
"""

TASK_ENGINE = "forgebench-tasks"
TASK_ENGINE_VERSION = "0.1.0"
TASK_SCHEMA = "forgebench.task"
TASK_SCHEMA_VERSION = "1.0.0"

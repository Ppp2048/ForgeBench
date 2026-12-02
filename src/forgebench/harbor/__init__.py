"""Harbor integration (Phase 5): validated ForgeBench task packages -> executable Harbor tasks.

  exporter.py     Harbor adapter + task exporter: instruction, environment, solution, verifier, metadata
  environment.py  environment generator: agent and verifier Dockerfiles, compose services, build contexts
  templates/      verifier entry point (test.sh), graders (evaluate.py / Evaluate.java), solve.sh
  oracle.py       validation pipeline: harbor lint, oracle (reward 1), nop (reward 0), negative checks
                  (each killed semantic defect used as the solution -> reward 0)

Target: harbor 0.27.0 (task schema_version 1.4, HARBOR_API_VERSION 2026-10-30). Local use only: nothing here
publishes, uploads or calls a model. See research/phase-4.5/ for the decisions this follows.
"""

HARBOR_VERSION = "0.27.0"
TRACK1_HARBOR_VERSION = "0.25.0"
HARBOR_API_VERSION = "2026-10-30"
HARBOR_TASK_SCHEMA_VERSION = "1.4"
EXPORTER_VERSION = "0.1.0"

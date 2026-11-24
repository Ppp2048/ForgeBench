"""Agent evaluation and difficulty calibration (Phase 6).

Harbor runs every trial (jobs, attempts, concurrency, retries, environments, verification, pass@k). This package
adds what Harbor does not keep: a results database across experiments, ForgeBench task metadata (language,
category, required tests), metrics by slice, difficulty calibration with confidence intervals, failure analysis
from the ForgeBench verifier output, reports, and a feedback loop on task quality.

  config.py          experiment definition (TOML): tasks, agents, attempts, calibration bands, feedback thresholds
  orchestrator.py    experiment -> Harbor job configs -> `harbor run -c` -> ingest; provenance recording
  store.py           SQLite results database (experiments, tasks, agents, trials, failing tests, annotations)
  failures.py        trial outcome + failure category (agent vs infrastructure, from Harbor's own error policy)
  metrics.py         success rates by slice, regression-failure rate, time, tokens, repeated-trial variance
  calibration.py     Wilson intervals, difficulty bands, minimum sample size
  feedback.py        too easy / too hard / non-distinguishing / ambiguous / flaky / needs stronger tests
  reports.py         leaderboard, agent comparison, difficulty, language, category, failure and feedback reports
  control_agents.py  free, deterministic Harbor agents for testing the pipeline (no model; run inside Harbor)

This module must stay import-free: Harbor imports `forgebench.evaluation.control_agents` from its own venv.
"""

EVALUATION_VERSION = "0.1.0"
DB_SCHEMA_VERSION = 1

# ForgeBench: competition documentation

ForgeBench turns an existing software repository into realistic, verifiable feature-development tasks and
exports them as Harbor tasks. It runs without model calls: every stage is rule-based and checked.

| Document | What it covers |
|---|---|
| [technical-report.md](technical-report.md) | Final technical report: problem, approach, results, limitations, in one place |
| [architecture.md](architecture.md) | System architecture: stages, data contracts, extension points, code map |
| [methodology.md](methodology.md) | Technical, repository-intelligence, task-generation and validation methodology |
| [results.md](results.md) | Measured evaluation results, each with its source artefact |
| [limitations.md](limitations.md) | Known limitations and the scope the results should be read at |
| [reproducibility.md](reproducibility.md) | What is pinned, the reproducibility audit, how to rerun everything |
| [demo.md](demo.md) | The repeatable demonstration: an unfamiliar repository in, an evaluated Harbor task out |

Earlier phase documents remain the detailed references:
[intel](../intel/README.md), [discover](../discover/README.md), [tasks](../tasks/README.md),
[harbor](../harbor/README.md), [evaluation](../evaluation/README.md).

**Measured vs illustrative.** Numbers in [results.md](results.md) and the technical report are measured: each one
names the command and artefact it came from. Examples in the methodology documents that are not tied to an artefact
are marked as illustrative.

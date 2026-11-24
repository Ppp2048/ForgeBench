# Leaderboard

Rates count trials with a valid reward; infrastructure failures are listed separately. Intervals: Wilson, 95%.

| # | agent | role | success (k/n; CI) | infra | pass@1 | pass@2 | tasks solved | regression rate | agent s (median) | trial s (median) | input tokens | output tokens | cost USD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `oracle` | baseline | 100% (2/2; 34–100) | 0 | 1.00 | 1.00 | 1/1 | 0.00 | 2.8 | 184.0 | – | – | – |
| 2 | `mutant-killed` | control | 0% (0/2; 0–66) | 0 | 0.00 | 0.00 | 0/1 | 0.00 | 2.4 | 184.6 | – | – | – |
| 3 | `nop` | baseline | 0% (0/1; 0–79) | 0 | 0.00 | – | 0/1 | 0.00 | 0.0 | 169.9 | – | – | – |
| 4 | `partial-half` | control | 0% (0/1; 0–79) | 0 | 0.00 | – | 0/1 | 0.00 | 0.0 | 170.0 | – | – | – |

Roles: `baseline` (oracle/nop, known outcome), `control` (scripted pipeline checks, not real agents), `candidate` (agents under evaluation).

## Repeated-trial variance

| agent | tasks with repeats | inconsistent tasks | mean Bernoulli variance | score per attempt round | SD of round score |
|---|---|---|---|---|---|
| `oracle` | 1 | 0 | 0.0 | [1.0, 1.0] | 0.0 |
| `mutant-killed` | 1 | 0 | 0.0 | [0.0, 0.0] | 0.0 |
| `nop` | 0 | – | – | – | – |
| `partial-half` | 0 | – | – | – | – |

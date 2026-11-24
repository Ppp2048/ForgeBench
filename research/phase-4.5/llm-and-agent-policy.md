# LLM and agent usage policy

Date: 2026-11-24. **[O]** = observed, **[I]** = inferred. No paid API call was made, and no key was read,
requested or printed.

## 1. Current state

Phases 2–4 are fully deterministic: no LLM calls, no API keys, no network at run time except the image builds the
user approved. [O]

## 2. What each LLM-dependent capability needs

| Capability | What runs | Credentials | Cost | External services |
|---|---|---|---|---|
| `harbor check <task>` (rubric review) | A full coding agent in Docker; defaults `--agent claude-code`, `--model claude-sonnet-4-6` (`harbor check --help`) [O] | For claude-code: `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` or `CLAUDE_CODE_OAUTH_TOKEN`; other agents and models need their own provider keys (`docs/agents/agent-auth-resolution.md`) [O] | One agent session per task, billed per token. Not estimated here: it depends on repository size and rubric, so measure it on 1–2 tasks before any batch [I] | The model provider's API; the agent image is pulled or built (downloads) |
| Real coding agents on tasks (`harbor run -a <agent>`) | `claude-code`, `codex`, `openhands`, `mini-swe-agent` and about 40 others are built in [O] | `codex`: `OPENAI_API_KEY` / `CODEX_API_KEY`; `openhands`: `LLM_API_KEY`; `mini-swe-agent`: `MSWEA_API_KEY`; claude-code as above [O] | Per trial: tokens × attempts × tasks. The largest cost line of any later phase [I] | Model APIs; agent install inside the environment (network, downloads) |
| `harbor analyze` (trajectory analysis) | LLM over agent trajectories [O, command list] | A model key | Per analysed trial | Model API |
| Oracle and no-op runs (`-a oracle`, `-a nop`) | `solution/solve.sh`, or nothing | **None** [O, Phase 1.5 runs] | Local CPU only | None (beyond building the task images) |

## 3. Security risks

- **Automatic key collection.** Harbor collects recognized provider variables from the host environment for
  recognized agents [O]. A key that happens to be set in the shell could be passed into an agent container without anyone
  asking for it.
- Agent containers with `network_mode = "public"` can reach the internet. A prompt-injected agent could exfiltrate
  any key it has [I].
- Trial logs (`trial.log`, agent trajectories) can contain the environment and prompt text, so they must not be
  published unreviewed [I].

## 4. Recommended staged policy

| Stage | Scope | LLM? | Gate to enter |
|---|---|---|---|
| **Phase 5** | Export, lint, oracle, nop, ForgeBench negative checks | **No** | Already approved by the Phase 5 brief, if you confirm this policy |
| Phase 6a (separate approval) | `harbor check` on 2–3 tasks to measure rubric value and real token cost | Yes, capped | Your approval of provider, model, key handling and a spend cap |
| Phase 6b (separate approval) | One reference agent on a small task set (for example 8 tasks × 1 attempt) | Yes, capped | 6a results; your approval of budget and agent |
| Later | Larger agent evaluations | Yes | Execution-environment decision (server or CI) |

Rules for every stage:
1. Never request, print, store or commit API keys. Keys are supplied only by you, through your own shell or secret
   store, and only for the approved stage.
2. Run Phase 5 Harbor commands with provider variables removed from the child-process environment (an explicit
   allowlist environment), so that nothing is collected by accident.
3. No paid API call without your explicit approval of the stage and its cap.
4. Agent and trial logs stay local until reviewed.

## 5. Default recommendation evaluated

"Keep Phase 5 LLM-free; use deterministic validation and oracle/no-op checks; defer real agents and LLM review to a
separately approved phase" is **supported**. Every Phase 5 acceptance check (lint, oracle, nop, negative and
regression checks) runs without credentials [O].

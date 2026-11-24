# codegraph: strengths and limitations

## Strengths

- **Measured accuracy.** Precision and recall of call and ref edges against SCIP/compiler
  ground truth on 16 repos (`docs/ACCURACY.md`, `bench/results/accuracy.json`) [D]. No other
  tool in this set publishes graph accuracy.
- **Per-edge confidence** (`exact`/`likely`/`name_only`) lets a consumer drop guesses [O].
- **Fast and incremental.** 0.06 s for a tiny repo [O]; Linux kernel cold index 91.8 s,
  re-index after one edit 3.5–3.7 s [D, `docs/SCALE.md`].
- **Zero-service storage.** One SQLite file; no database server, no Docker [O].
- **Clean machine interfaces:** `--json` on every command, read-only MCP tools [O].
- **Security-conscious:** bounded reads, symlink/UNC refusal, secret-file skipping,
  initializer redaction (CHANGELOG) [D].
- **Impact analysis** (`impact`: what transitively depends on a file or symbol) [O].

## Limitations

- **Languages:** 7 language families only. No Java, C#, Kotlin, Ruby, PHP, Swift [O, `lang.rs`].
- **No test awareness.** It does not mark which symbols are tests or map tests to the code
  they cover [O: no such table or query]. ForgeBench needs this.
- **No git history.** Indexes the working tree only; no commit, blame or diff data [O].
- **Static only.** Dynamic dispatch, reflection and Python duck typing fall to
  `likely`/`name_only` (17% resolved on the Python example in Phase 0) [O].
- **Library API not stable.** v0.1.x, Rust-only, no bindings [I].
- **Single maintainer**, one month of history: bus-factor risk [O/I].
- `path`, `hotspots`, `dot` are not exposed over MCP [O].

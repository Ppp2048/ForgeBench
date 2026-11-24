# CodeGraphContext: integration recommendation

**Recommendation: do not adopt now. Keep as the fallback for languages codegraph does not
cover.**

## Why not

- It duplicates codegraph's core capability (symbol + call graph) with higher setup cost,
  slower runs, no published accuracy and a self-reported backlog of graph inconsistencies.
- Its strengths (graph DB, Cypher, visualisation, bundles, many MCP tools) are not things
  ForgeBench needs.
- On Windows it needs Python ≤3.13, KuzuDB and redirected home/cache folders to run cleanly.

## When to revisit

If ForgeBench's source repositories include Java, C#, Kotlin, Ruby or PHP. Then wrap `cgc`
behind the same adapter interface used for codegraph, run it with
`CGC_RUNTIME_DB_TYPE=kuzudb`, a per-run `HOME`/`USERPROFILE`, and a pre-filled
`TREE_SITTER_LANGUAGE_PACK_CACHE_DIR`, and validate a sample of its edges before trusting them.

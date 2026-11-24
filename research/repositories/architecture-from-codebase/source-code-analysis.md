# architecture-from-codebase: source code analysis

[O] observed · [I] inferred.

## Files

| File | Lines | Role |
|---|---|---|
| `skills/architecture-from-codebase/SKILL.md` | 102 | Process, section menu, honesty rules, assembly and validation |
| `references/design-system.md` | 88 | Visual style; a helper building GitHub source links (`https://github.com/OWNER/REPO/{kind}/main/{repo_path}`, line 85) |
| `references/diagram-recipes.md` | 90 | Diagram recipes and fixes |
| `scripts/seqgen.py` | 135 | `Seq` class rendering sequence diagrams to SVG; imports only `html`, `os`, `textwrap` |
| `examples/images/*.png` | – | Sample output images |

## Parsing, indexing, graph, search, schemas, MCP, CLI, SDK

None. The only code is the SVG sequence-diagram generator [O].

## Hidden contracts

- Source links assume a GitHub remote and the `main` branch (`design-system.md:85`) [O].
  Repos with other hosts or default branches get broken links unless the agent adapts them.
- QA step expects a way to rasterise SVG to PNG and view it [O, SKILL.md step 3].

## Tests

None [O].

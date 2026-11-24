# architecture-from-codebase: architecture

[O] observed · [I] inferred.

## Component architecture

```
 user request ─► agent loads SKILL.md
                    │
                    ▼
   The loop (SKILL.md:18-26)
   1 Orient ─► 2 Investigate (targeted grep batches) ─► 3 Draft + diagram ─► 4 Assemble ─► 5 Present + iterate
                                                              │                 │
                                     scripts/seqgen.py (Seq)  │                 │ Python string edits into one .html,
                                     references/diagram-      │                 │ renumber, rebuild TOC, validate
                                     recipes.md, design-      ▼                 ▼
                                     system.md          inline SVG ───────► architecture.html (offline, no CDN)
```

## Sequence: building one section [O, SKILL.md "The loop"]

1. Agent greps for load-bearing types and reads slices, not whole files.
2. Writes the section prose, tagging claims observed or inferred.
3. Generates an SVG; rasterises it to PNG and views it to QA the drawing.
4. Inserts the section into the HTML with a script and validates.

## Storage and execution

No storage beyond the output HTML (and temporary SVG files; `seqgen.py:134` writes
`svgs/demo.svg` when run as a demo) [O]. Executes entirely in the agent, plus optional Python
for SVG generation [O].

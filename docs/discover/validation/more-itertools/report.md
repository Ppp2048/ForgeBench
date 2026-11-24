# Feature discovery report

Commit `e3f79f4fde5f7c107f70a20730b17240a05ba99b` · snapshot `a7d530294fb26921` · manifest sha256 `787e742177395331` · engine forgebench-discover 0.1.0 (rule-based (no LLM))

Scores are deterministic formulas over repository facts. They rank candidates; they are not probabilities and contain no model-generated confidence.

## Domain

- Entities: —
- Operations: 0 (0 not mapped to an entity)
- Services/data access: 0; business rules: 0; notifications: 2; event markers: 0
- Schema change mechanism: none found
- Extension points: notification 2

## Summary

- Candidates generated: 0 — selected 0, reserve 0, suppressed 0, rejected 0
- Selected by category: 
- Rejections by rule: none

## Selected features

None. No feature pattern found its preconditions in this repository.

## Limitations

- Candidates come from a fixed catalog of feature patterns; the engine does not invent features outside it.
- Component bindings rely on Phase 2 static facts (call graph, roles, ORM models); dynamic dispatch and runtime registration are invisible, so impact graphs can miss affected code.
- Indirect impact is limited to two call hops and 25 references per modified class.
- Feasibility scores are formulas over counts; they rank candidates and are not calibrated probabilities.
- Related test files are found by static reach, request paths in tests and file names; a test that exercises the code another way is not found.
- Prose (user problem, behaviour, acceptance criteria) is filled from pattern templates with names from the code.

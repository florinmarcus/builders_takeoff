# 0203. A height crosses a ceiling line only where it is said to be a fold

Date: 2026-12-30. Status: **proposed** (the manager's yes for step 2). Brief: [W1.424](../requirements/briefs/W1.424.md). Design: [heights](../architecture/design/bim-model-ceiling.md#heights).

## Context

A cut ceiling has pieces with no height. Few heights are printed, and many follow from others: a flat and a pitch give the low wall. A step looks on plan just like a fold.

## Decision

1. A line is a **fold** or **upright** only when said so by id. Not said: nothing crosses it, and it is asked.
2. Each piece is one flat plane. A height or a pitch is printed or read, never scaled.
3. Each number names the print it comes from. Each print is taken out in turn, wherever it is used, so it never confirms itself. The others say the same (25 mm): checked. Another: every piece that rests on one of them waits. Nothing: kept, and told as "not checked".
4. A piece with no height waits with its question; the others keep theirs.
5. **A hall open to the floor above** (closes the question in P474): the wall beside the opening counts on its own storey up to the floor level of the storey above, and from there with that storey.

## Not chosen

- **Fold unless told.** A boxed part with no printed height would take that of the flat beside it and be called sure.
- **The likelier of two numbers that disagree.** Nothing says which is wrong.
- **The hall's wall to its own ceiling height, all round.** The depth of the floor between would be lost.

## Consequences

- Whoever reads the lines must also say what each one is. Nothing does yet (P1063).
- More pieces wait than an estimator would leave open.

# 0054. Measured lines are written by code; the writer gives words

Date: 2026-12-12. Status: **proposed; first rung failed (E40), opt-in only** (W1.34, Florin's decision 12 Dec, through the coordinator: enforce the key
from house to line before more house work). Builds on ADR 0052 (one key from draft to score) and the measures
design ([measures](../architecture/design/measures.md)).

## Context

E39 split the firm's missed money by cause: about 12 points are work the house measured that no line of ours carries
(roof 6, walls 3, windows 1). The draft writer wrote lines freely: it could cite a measure, rebuild it from house
ids, write a number of its own, or leave a measure out. F-011 v7 had 35 of 481 lines keyed; the old route's drafts
none. Nothing in code said a quantity had to come from the house with its key.

## Decision

```mermaid
flowchart LR
    house[("house.json<br/>vocabulary ids")] --> meas["measures (map v5)"]
    meas --> code["code lines<br/>one per measure, whole building<br/>quantity, cells, key, line_id"]
    code --> writer["writer (draft v11)<br/>words, extra items,<br/>other work from house ids"]
    writer --> merge["merge (code)"]
    merge --> check["key check<br/>quantity without key: fail<br/>measure unused: fail"]
    merge --> cov[("coverage.json<br/>per NRM 1 card:<br/>measured, or why not")]
```

1. **Code writes every measured line.** One line per measure of the quantity map, for the whole building, its cells
   the storeys measured. The writer may only give its words (description, refs) and extra items over the same area
   (skim, paint: the quantity is copied by code, the layer from the fixed list). It never writes or changes a number.
2. **Other work from house ids only.** A writer's line for work no measure covers takes `qty` as house ids joined
   by + or -; code computes it and keys it as house cells (`q:<id>`, kind `house`, faces `none`). A number, a * or
   /, an unknown id, or an id already inside a measure: no quantity, and the line says why. Prelims, provisional
   sums and engineer's design stay lines without a quantity.
3. **One key, fixed values.** `extract/keys.py` holds the kinds, faces, storeys, layers and units as constants; a
   test keeps faces and layers equal to the map's lists; `problems(line)` names any other value.
4. **Checks in code, in every draft.** `draft.json` `key_check`: lines with a quantity and their keyed share (target
   100%), lines without a sound key, measures no line uses; the run prints it. `coverage.json` beside `takeoff.csv`:
   per NRM 1 card, measured by a map measure, or why not (map measure but the house gave nothing; house ids only;
   no quantity; no line), and house quantities on mapped faces the vocabulary has no name for (sloped ceilings).
5. **Scoring unchanged.** House-cell lines carry no map cell, so the scorers read them as lines without a key
   (ADR 0052 rule 3). No `evals/` change.

## Consequences

- The same house gives the same measured lines on every draft; only words and the other work vary.
- A count the writer used to make from the schedules ("3 doors") now needs a house count id, or it has no quantity.
- Work the map does not measure (roof, drains, windows) is keyed only as house cells: the coverage list names it as
  the next vocabulary's work (roof by type, sloped ceilings), not this decision's.
- Draft v9 and v10 stay as they were; v11 is chosen with `--prompt draft.v11.md`.

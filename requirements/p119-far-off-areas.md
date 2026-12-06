# P119: walk the far-off areas, job by job

Started 2026-12-06 (house v4 drafts, run `notes-v4`, against the ideal sets). One job at a time; each case goes in
one box and is decided on the drawings alone. No fix is coded without Florin's yes; one change at a time, judged
with `evals.compare` (ADR 0033). Parking lot row: [P119](parking-lot.md).

```mermaid
flowchart TD
    done0["Done before 2026-12-06:<br/>F-002, F-007, F-008 timber frame walls"] --> f8["F-008: external walls,<br/>partitions, linings, ceilings"]
    f8 --> f9["F-009"] --> f11["F-011"] --> f12["F-012"] --> f13["F-013"]
    f8 & f9 & f11 & f12 & f13 --> box{"Each case<br/>one box"}
    box --> m["Our method wrong:<br/>name the fix, Florin's yes,<br/>then compare"]
    box --> s["Scope: is it in the firm's line?<br/>expert question"]
    box --> i["Input not exact:<br/>a range"]
    box --> n["Firm work not on<br/>the drawings: mark it"]
    box --> sc["Scoring problem:<br/>fix the eval, not the draft"]
    classDef done fill:#d4edda,stroke:#2e7d32
    class done0,f8 done
```

Green: done. Each job's cases are in the log below.

## Where we stand

| | What we know | Source |
|---|---|---|
| Fact | 2026-12-05: 59 m2 pairs more than 50% off the firm; about 30 measured only in part, 16 measured differently, 10 scoring problems, 2 not on the drawings | parking lot P119 |
| Fact | F-008: our sums run far over the firm's because one wall or lining is written as several lines, one per layer (frame, each board, skim, insulation, ties, carrier board, battens); the firm writes one line per wall type | F-008 walk |
| Fact | F-008: our wall lines are gross where NRM 1 measures external walls net of openings; with the house's own net areas our brick is 226 m2 against the firm's 237 | F-008 walk |
| Fact | `evals.totals` at the "size" level merges any two lines within 5% of each other as layers of one area, even different walls: F-008 firm brick 385 and render 378 count once | F-008 walk |
| Hope | One line per wall or lining type, with its layers in the description, brings our sums near the firm's and cuts our unpaired lines | fix A, not tried |

## Cases by box

| Job | Case | Box | Plain words |
|---|---|---|---|
| F-008 | Layers written as separate lines (2.5, 2.7, 3.1, 3.3) | our method | Fix A: one line per wall, partition or lining type, layers in its description, quantity once |
| F-008 | External walls gross (brick 365 against net 226; block inner leaf 131 against net 83) | our method | Fix B: NRM 1 deducts openings from external walls; use the house's net areas |
| F-008 | Render 199 m2 against the firm's 316 net | input not exact | The house measured part of the girth only ("partial girth"); a vector girth (P121 outline) or P120 |
| F-008 | Block inner leaf: firm 24 m2, our net 83 | scope | Which walls are block on the firm's line: expert question |
| F-008 | Green planted wall 35 m2 net: not in our house | our method | Missed; on the elevations. Check why the house left it out |
| F-008 | Firm 3.1 "insulate and board timber frame walls" 1,345 m2 holds the separating wall boards; ours sit in 2.7 | scoring problem | Same work, other NRM group; the judge pairs within a group only |
| F-008 | Block single skin 140 internal walls 40 m2: not in ours | our method | Missed; check the GF plan |
| F-008 | Ceilings: firm 816 m2; ours 727 in flats, corridors a provisional sum | input not exact | Corridor ceilings not measured; the area is on the plans |
| F-008 | `evals.totals` size level merges different walls within 5% | scoring problem | Fix C: merge as layers only lines of one wall type (same words), not any two near numbers |

## Rules that hold throughout

- Decide on the drawings alone who is right. Firm work not on the drawings is marked, not counted as our miss.
- Never fit the firm's line style (AGENTS.md, measuring and scoring 1): fix A follows NRM 1's element measure, not
  the firm's habit.
- Firm text stays on the laptop; only boxes and numbers here.

## Log

| Date | Job | Result |
|---|---|---|
| 2026-12-05 | F-002, F-007, F-008 TF walls | Walked before this file (parking lot P119). |
| 2026-12-06 | F-008 | External walls, partitions, linings, ceilings walked with `evals.totals --detail` and the judge pairs. 9 cases: 4 our method (layers as lines, gross walls, green wall missed, block partitions missed), 2 input not exact (render girth partial, corridor ceilings), 1 scope (block inner leaf), 2 scoring problems (NRM group split, size merge). Fixes A, B and C wait for Florin. |

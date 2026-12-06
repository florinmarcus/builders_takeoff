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
    sc --> c["Fix C done:<br/>size level merges<br/>equal numbers only"]
    classDef done fill:#d4edda,stroke:#2e7d32
    class done0,f8,c done
```

Green: done. Each job's cases are in the log below.

## Where we stand

| | What we know | Source |
|---|---|---|
| Fact | 2026-12-05: 59 m2 pairs more than 50% off the firm; about 30 measured only in part, 16 measured differently, 10 scoring problems, 2 not on the drawings | parking lot P119 |
| Fact | F-008: our sums run far over the firm's because one wall or lining is written as several lines, one per layer (frame, each board, skim, insulation, ties, carrier board, battens); the firm writes one line per wall type | F-008 walk |
| Fact | F-008: our wall lines are gross where NRM 1 measures external walls net of openings; with the house's own net areas our brick is 226 m2 against the firm's 237 | F-008 walk |
| Fact | `evals.totals` at the "size" level merged any two lines within 5% as layers of one area, even different walls (F-008 firm brick 385 and render 378); fixed (C): equal numbers only, 0.5% for rounding. Work set size level: within tolerance 6% to 5%, closeness 39% both | fix C |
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
| F-008 | `evals.totals` size level merges different walls within 5% | scoring problem | Fix C, done: layers of one area carry the same number (one measure), so only equal quantities (0.5% rounding) merge |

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
| 2026-12-06 | fix C | Manager's yes (Florin: discuss with the manager). `evals/totals.py` LAYER 5% to 0.5%: only equal quantities merge as layers, as layers of one area come from one measure; matching words was the other way, more code, no gain on our drafts (their layers reuse one house id). Size level on notes-v4 before / after, within tolerance, within 25%, closeness: F-007 5/26/59 to 5/32/61; F-008 16/16/45 to 11/16/46 (one bucket matched only by the false merge); F-009 0/9/36 to 0/9/37; F-011 9/25/38 to 9/20/37; F-013 3/8/28 to 2/6/27; F-002, F-005, F-012 unchanged. Work set mean 6/16/39 to 5/16/39. No ledger rows (totals not logged with a label). |

# P119: walk the far-off areas, job by job

Started 2026-12-06 (house v4 drafts, run `notes-v4`, against the ideal sets). One job at a time; each case goes in
one box and is decided on the drawings alone. No fix is coded without Florin's yes; one change at a time, judged
with `evals.compare` (ADR 0033, two drafts a side and the measured noise, ADR 0036). Parking lot row: [P119](parking-lot.md).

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
    m --> fixes["Proposed: D measure where the house says partial<br/>(ruler P118 or a question; vectors no gain, P121 7b),<br/>E too small to measure (2-3 lines);<br/>A and B dropped (fit the firm's style)"]
    classDef done fill:#d4edda,stroke:#2e7d32
    class done0,f8,f9,f11,f12,f13,c done
```

Green: done. Each job's cases are in the log below.

## Where we stand

| | What we know | Source |
|---|---|---|
| Fact | 2026-12-05: 59 m2 pairs more than 50% off the firm; about 30 measured only in part, 16 measured differently, 10 scoring problems, 2 not on the drawings | parking lot P119 |
| Fact | F-008: our sums run far over the firm's because one wall or lining is written as several lines, one per layer (frame, each board, skim, insulation, ties, carrier board, battens); the firm writes one line per wall type | F-008 walk |
| Fact | NRM 1 2.5.1 (rule C1) measures external walls with no deduction for windows or external doors; finishes (C4) by the area they cover. Our gross walls follow NRM 1; the firm's net areas (F-008 brick 237, our net 226) are its habit, so fix B is dropped | NRM 1 2.5.1, checked 2026-12-06 |
| Fact | `evals.totals` at the "size" level merged any two lines within 5% as layers of one area, even different walls (F-008 firm brick 385 and render 378); fixed (C): equal numbers only, 0.5% for rounding. Work set size level: within tolerance 6% to 5%, closeness 39% both | fix C |
| Fact | The firm writes layers as lines too on F-011, F-012 and F-013 (battens, membranes, extra-over lines), not on F-008: one line per type is one person's habit, so fix A is dropped; the size level (fix C) counts equal layers once on both sides | walk of all 5 jobs |
| Fact | The biggest real loss is partial measuring: the house measures only rooms or walls with printed dimensions. F-009 internal walls 19 m measured (firm 701 m2 of walls, ours 92); F-011 FF and F-012 FF partitions; F-008 render girth; F-009 and F-012 linings and paint dry rooms only | walk |
| Fact | F-013's firm take-off measures members by length (rafters 1,811 m, timber 5,180 m, cables 3,214 m); NRM 1 measures those elements by area or number: firm style, not our miss | walk |
| Fact | Fix E touches 2 or 3 lines across the 8 work jobs (code count): too small to measure through the draft's noise (about 9% of firm lines flip with no change, ADR 0036). On hold | sizing E and D |
| Hope | Fix D (measure what the house left partial) moves quantities most. Vectors are out: P121 step 7b fed vector lengths to the draft and gained nothing (coverage and quantities unchanged, F-008 2.7 sums worse); P121 keeps vectors as a checker only. So D can use only the ruler (P118, not built) or a question to the estimator | not tried; P121 7b |

## Cases by box

| Job | Case | Box | Plain words |
|---|---|---|---|
| F-008 | Layers written as separate lines (2.5, 2.7, 3.1, 3.3) | firm style | Fix A dropped: one line per wall type would fit one person's habit. The firm writes layers as lines on F-011 to F-013 (AGENTS.md, measuring and scoring 1). Scoring counts equal layers once (fix C) |
| F-008, F-011, F-012 | The draft writes the frame, each board and the skim of a layered wall as separate lines, so long walls swell the sums (handed over by P121) | firm style | Not a fix: the firm does the same on F-011 to F-013. Scoring counts equal layers once (fix C) |
| F-008 | External walls gross (brick 365 against net 226; block inner leaf 131 against net 83) | scoring problem | NRM 1 2.5.1 C1: no deduction for openings, so gross is right; the firm writes net. Fix B dropped |
| F-008 | Render 199 m2 against the firm's 316 net | input not exact | The house measured part of the girth only ("partial girth"); fix D: the ruler (P118) or a question. The P121 outline girth is a checker only |
| F-008 | Block inner leaf: firm 24 m2, our net 83 | scope | Which walls are block on the firm's line: expert question |
| F-008 | Green planted wall 35 m2 net: not in our house | our method | Missed; on the elevations. Check why the house left it out |
| F-008 | One firm line in 3.1 (1,345 m2, insulation and boards on the timber frame walls) holds the separating wall boards; ours sit in 2.7 | scoring problem | Same work, other NRM group; the judge pairs within a group only |
| F-008 | Block single skin 140 internal walls 40 m2: not in ours | our method | Missed; check the GF plan |
| F-008 | Ceilings: firm 816 m2; ours 727 in flats, corridors a provisional sum | input not exact | Corridor ceilings not measured; the area is on the plans |
| F-008 | `evals.totals` size level merges different walls within 5% | scoring problem | Fix C, done: layers of one area carry the same number (one measure), so only equal quantities (0.5% rounding) merge |
| F-009 | Internal walls: firm 701 m2, ours 92 (19 m measured, FF only) | input not exact | Rooms without two printed dimensions; no CAD layers (P121 out of reach): ruler (P118) or a question per room. Fix D |
| F-009 | Linings 1,209 against 1,991; paint dry rooms measured only | input not exact | Same cause: rooms measured only where dimensioned. Fix D |
| F-009 | Floor screed: firm 1,127 m2, ours one item ("type not printed") | our method | Fix E: keep the measured area and ask the spec as a question. On hold: it touches 2 or 3 lines across the work set, below the draft's noise (ADR 0036) |
| F-009 | Upper floor: firm precast hollowcore, ours timber joists marked guess | firm work not on the drawings | Build-up not printed; our guess is marked. Mark it |
| F-009 | Ceilings: firm 724 m2 in 3.3.2 (suspended), ours 962 m2 in 3.3.1 (plasterboard) | scope | Suspended or fixed to joists: not on the drawings; expert question |
| F-009 | Cornices 628 m: not in ours | our method | Missed; check whether the drawings or specs name cornices |
| F-009 | Roof: pitched 484 / flat 177 against ours 367 / 255 (sum 661 against 623); roof insulation 661 against 254 | input not exact, scope | Where the flat crown ends differs; our flat roof insulation sits in the warm-roof line |
| F-011 | Internal walls 2.7: firm 488 m2 (with extra-over lines), ours 160; FF left as a balance to the printed area | input not exact | Fix D: the ruler (P118) or a question. Vector lengths (P121 run: FF 49 m) are a checker only, not fed to the draft (P121 7b, no gain) |
| F-011 | Flat roof gutters 49 m: not in ours | our method | Missed |
| F-011 | Stairs, balustrades, thresholds: firm in m, ours nr or item | scoring problem | Same work, other unit; the sums bucket by unit. Note, no fix |
| F-011 | Earthwork support, blinding as lines in 1.1.1 | our method | NRM 1 counts them in the foundation rate; same as fixings (ideal set rule 3), ours not cleaned |
| F-012 | Linings 691 against the firm's 983 board: boards fixed to stud walls (one firm line, 226 m2) not in ours; paint 517 against 850 | input not exact | FF partitions measured in part (58 m2 against 133); dry rooms only. Fix D |
| F-012 | Pitched roof 195 m2 against 262 | input not exact | Slope area under-measured; check the roof plan |
| F-013 | Members by length (2.3, 2.8, 3.1 timber; 5.x cables and pipes) | firm work, other method | Firm style (BoQ by member); not NRM 1 element measure. Mark, do not fit |
| F-013 | Foundations m3, timber frame, joists | our method | Known misses (P109 row) |

## Rules that hold throughout

- Decide on the drawings alone who is right. Firm work not on the drawings is marked, not counted as our miss.
- Never fit the firm's line style (AGENTS.md, measuring and scoring 1): fixes A and B are dropped for that reason;
  scoring counts equal layers once (fix C).
- A fix is run only when a code count shows it touches more lines than the draft's noise (ADR 0036).
- Firm text stays on the laptop; only boxes and numbers here.

## Log

| Date | Job | Result |
|---|---|---|
| 2026-12-05 | F-002, F-007, F-008 TF walls | Walked before this file (parking lot P119). |
| 2026-12-06 | F-008 | External walls, partitions, linings, ceilings walked with `evals.totals --detail` and the judge pairs. 9 cases: 4 our method (layers as lines, gross walls, green wall missed, block partitions missed), 2 input not exact (render girth partial, corridor ceilings), 1 scope (block inner leaf), 2 scoring problems (NRM group split, size merge). Fixes A, B and C wait for Florin. |
| 2026-12-06 | fix C | Manager's yes (Florin: discuss with the manager). `evals/totals.py` LAYER 5% to 0.5%: only equal quantities merge as layers, as layers of one area come from one measure; matching words was the other way, more code, no gain on our drafts (their layers reuse one house id). Size level on notes-v4 before / after, within tolerance, within 25%, closeness: F-007 5/26/59 to 5/32/61; F-008 16/16/45 to 11/16/46 (one bucket matched only by the false merge); F-009 0/9/36 to 0/9/37; F-011 9/25/38 to 9/20/37; F-013 3/8/28 to 2/6/27; F-002, F-005, F-012 unchanged. Work set mean 6/16/39 to 5/16/39. No ledger rows (totals not logged with a label). |
| 2026-12-06 | F-009 to F-013 | Walked with `evals.totals --detail` (after fix C) and judge pairs. Themes: (1) partial measuring is the biggest real loss (F-009 internal walls 92 against 701 m2; F-011 and F-012 FF partitions; linings and paint in dry or dimensioned rooms only); (2) the firm writes layers as lines on F-011, F-012, F-013 but not F-008, so fix A would fit one person's style: dropped; (3) unknown spec turns a measured area into an item (F-009 screed): fix E; (4) same work in another unit or NRM group (stairs, thresholds in m; ceilings 3.3.2 against 3.3.1): scoring notes; (5) F-013's firm measures members by length: firm style. Proposed fixes, one at a time with compare: B (net walls, later dropped), D (measure what the house left partial: vectors where layered, ruler P118 where not), E (keep the area, ask the spec). |
| 2026-12-06 | fix B | Manager's go after the P120 compare. Checked NRM 1 2.5.1 before coding: rule C1 measures external walls on the centre line with no deduction for windows or external doors (our rule card 2.5.1 says the same). Our gross wall lines are right; the walk's "NRM 1 deducts openings" was wrong. Fix B dropped, not coded, no run. Open point: C4 measures wall finishes (render) by the area they cover, which may be net; a small separate question, not part of B. Next: D or E. |
| 2026-12-06 | sizing E and D | Florin: E on hold, D waits; the draft's noise is measured first. Counted with code, no model, notes-v4 drafts and v4 houses. E: 9 no-quantity lines in m2 elements cite a house area; only 2 or 3 are E (area known, build-up or spec not printed: F-007 1.1.3 123.7 m2, F-008 1.1.3 151.5 m2, maybe F-013 2.3.1 60.6 m2); the rest are counts, missing volumes or unprinted areas. A word match gave 115 but was mostly wrong pairs. F-009 floors are measured in this draft (8 lines, 961 m2), so the screed case is not E now. E is too small to show over the noise. D: firm m2 over ours at the size level in elements measured in part: F-009 2.7.1 701/92, 3.1.1 2,357/1,209, 3.2.1 1,807/962; F-011 2.7.1 488/160, 3.2.1 1,316/815; F-012 2.7.1 456/243, 3.1.1 1,873/691, 8.2.1 350/21; about 5,150 m2 in 8 elements on 3 jobs. Upper bound: part may be firm layers of different sizes, not our partial measuring. D: vectors are out (P121 7b, no gain); D means the ruler (P118) or a question. |
| 2026-12-06 | review finding | The push review found firm line wording quoted in three case rows (F-008 3.1, F-009 3.3.2, F-012 boards). Rule 1 and ADR 0034 allow ids, codes, units and quantities only. Rewritten in our words; the earlier text stays in git history (commit 4dcf9b5 is on GitHub in claude/gates-p117), Florin told. |

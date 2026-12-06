# P121: measure from the drawings' own CAD lines

Plan agreed with Florin, 2026-12-06. One step at a time; each ends in a fact and a decision. After P121: P120, then
P119 ([parking lot](parking-lot.md)).

```mermaid
flowchart TD
    s1["1 Why F-008 linings<br/>run 28% over the firm"] --> s2["2 Probe F-011, F-012<br/>board layers by name"]
    s2 --> g{"3 Gate: do they<br/>agree like F-008?"}
    g -- no --> park["Park P121<br/>go to P120"]
    g -- "yes, if drawn in full" --> c["3a-3c Completeness check<br/>A: vector vs house gap<br/>B: model looks at overlay,<br/>missing rooms become questions"]
    c --> s4["4 Recount reach:<br/>wall layers, lines vs hatch"]
    s4 --> s5["5 Layer meaning:<br/>one model read per job"]
    s5 --> s6["6 Every layered job<br/>both ways: calibration rows<br/>(girth, footprint, inner walls)"]
    s6 --> s7a["7a Agreement, no model:<br/>Bland-Altman per item kind"]
    s7a --> s7["7b Feed the draft:<br/>no gain, dropped;<br/>vectors stay a checker"]
    s7 --> done["P121 done<br/>then P120, P119"]
    classDef done fill:#d4edda,stroke:#2e7d32
    class s1,s2,g,c,s4,s5,s6,s7a,s7 done
```

Green: done. Each step's result is in the log below.

## Where we stand

| | What we know | Source |
|---|---|---|
| Fact | 61% of 1,542 drawing pages (16 jobs) carry CAD lines with layers | survey 2026-12-05 |
| Fact | F-008 partitions agree three ways: vector 517 m2, house 534, firm 539 | `extract/vectors.py`, step 1 |
| Fact | F-008 linings: vector 1,528 m2 (1,419 without riser Fireline), house 841, firm 1,345; partitions 517, 534, 539 | step 1 |
| Fact | Board layers measure well where drawn in full: F-008, F-012 (linings -2% against the firm); F-011's board layer is partial | step 2 |
| Fact | 4 of 8 work jobs in reach (F-005, F-008, F-011, F-012); F-005 by wall outlines only, no board layer; F-002, F-007, F-009, F-013 lines without layers | step 4 |
| Fact | A model looking at the overlay picture tells a full layer from a partial one (F-011 partial; F-008 full but for 2 spaces marked 'maybe stair or void'; F-012 full in v1, in v2 only stud partitions flagged 'maybe outside this layer'); one look is not steady on borderline walls | steps 3b, 3c |
| Fact | A model reading the layer list and a picture of each layer names the board and wall layers as the hand pick did on 4 sheets (F-005, F-008, F-011, F-012); one extra: F-011's WALL-FINISH (9 m of window reveal returns) called board | step 5 |
| Fact | Outer wall girth from wall and opening lines agrees with the house within 1% where both are sound (F-005 FF, F-011 FF), +5% on F-012 GF; on F-011 GF it found a house error (+18 m for a pocket not on the plan). Fails two ways: a wall layer that also draws roofs below (F-012 FF), and gaps wider than 2.5 m with nothing on an opening layer (F-005 GF, F-011 SF; code flags these) | step 6 |
| Fact | AI house against vector, outer girth: bias +4%, 95% limits -18% to +26% (n 4, one a house error); stud partition run: bias -1%, limits -33% to +31% (n 3); other kinds 1 or 2 rows, too few to say | step 7a, `evals/agreement.py` |
| Fact | Fed into the draft, vector lengths do not move the score: coverage the same (no line changed), quantities within tolerance the same; final sums per element worse on F-008 (2.7: 2,332 to 2,909 m2 against the firm's 578), because the draft already lists frames, boards and skim as separate lines, and longer walls swell that | step 7b |
| Against | Vectors do not add lines, so the headline (coverage 85%, target 95%) barely moves; P120 and P119 may move it more | ADR 0030 scores |

## Steps

| # | Step | Done when | Decides | State |
|---|---|---|---|---|
| 1 | Why F-008 linings run 28% over the firm: which layers, which walls, openings, heights | each part of the gap named, or marked unknown | whether the lining method holds | done: holds |
| 2 | Probe F-011 and F-012: board and partition layers picked by name (a probe, not an eval), both ways against house and firm | calibration rows for both jobs | input to the gate | done |
| 3 | Gate | partitions and linings on F-011 and F-012 within the spread seen on F-008, or the gap explained | go on, or park P121 and go to P120 | done: go (Florin) |
| 3a-3c | Completeness check: A, vector against house over 20% flags; B, a model looks at the board layer over the walls and names missing rooms by grid cell; each missing room becomes a question | full and partial told apart on F-008, F-011, F-012 | whether a layer is trusted room by room | done |
| 4 | Recount reach on the 8 work jobs: wall layers too, real lines apart from hatch, sheets under 2,000 lines included | jobs and item kinds a vector can measure | how much of the work set this covers | done: 4 of 8 |
| 5 | Layer meaning: one model read per job (layer names plus a small picture of each), cached; code keeps scale, pairs, sums | same meaning as the hand pick on F-008, F-011, F-012 | fixed rule needed or not | done: no fixed rule needed |
| 6 | Every layered job both ways; one calibration row per item (columns in P121), on the laptop | rows for every layered job | data for step 7 | done: 34 rows |
| 7a | Agreement: Bland-Altman per item kind, AI house against vectors, no model | a table per item kind | how far to trust the AI reading where there are no layers | done |
| 7b | Score: feed sound vector quantities to the draft (F-008 linings and partitions, F-012 linings, F-011 girths); quantities-within-tolerance guard; keep only if `evals.compare` says better (ADR 0033); ledger and scores page | scores in the ledger and on the scores page | keep or drop the vector route | done: no gain, not fed; checker only |

## Rules that hold throughout

- Calibration rows and firm text stay on the laptop (rule 1). Firm quantities as numbers only, no text (ADR 0034).
- No scale printed, or two scales on one sheet: a question, not a guess (rule 4).
- Gaps are for finding causes, never a blanket correction factor.

## Log

| Date | Step | Result |
|---|---|---|
| 2026-12-06 | 0 | `extract/vectors.py`, F-008 all floors measured (commit 8f06fa1) |
| 2026-12-06 | 1 | F-008 linings gap named. Vector 1,728 m2 against the firm's 1,345: (a) 200 m2 were walls with two boards a face, drawn as 3 lines and counted 1.5 times; fixed, each face now counts once: 1,528. (b) 109 m2 Fireline round the risers: the firm's list has no riser item, so it is either outside the firm's lining line or missing from it: 1,419 without. (c) heights: per block, not per wall; range 1,348 to 1,490 without Fireline, so the firm's 1,345 sits at the low end. (d) windows and doors break the plan lines, so their full height is left out; the firm's lining line has no window deduction of its own. Partitions after the fix: 517 m2 (firm 539, house 534). Decision: the lining method holds; the Fireline scope is a question for the expert. |
| 2026-12-06 | 1b | Guard added: a face joined across a wider-than-board step is reported as doubt, not counted quietly. F-008: 0 m doubt. |
| 2026-12-06 | 2 | F-012 (refurb and extension, layer P_DRYLINING, drawn on every face shown): linings 741 m2 by vector at the house's ceiling heights, house 691, firm 757 (-2%). GF run agrees with the house (180 m against 185); FF the house is 29% longer (146 against 113). F-011 (layer PLASTERBOARD): drawn in some rooms only, so the layer cannot be measured as the whole; its wall layers (WALL-INTERNAL, WALL-INT-BLOCK, WALLS-EXTERNAL) look complete. The sheet legend's swatches sit on the same layers (small, but must be left out). |
| 2026-12-06 | 3 | Gate: board layers work where drawn in full (F-008, F-012: within the F-008 spread); F-011 fails for a known reason: a layer can be drawn in part. New need before step 4: a completeness check (board faces against wall faces from the wall layers) and leaving out the legend. Florin decides go or park. |
| 2026-12-06 | 3a | Florin: go, add a completeness check. First try, by code: share of wall-layer line with a board line alongside. It does not separate full from partial: F-008 33-37%, F-012 12-34%, F-011 21-37%. Why, from the drawings: wall layers also hold other lines (F-012's external wall layer holds the flat roof outlines), both faces of every wall and every leaf; and F-012's P_DRYLINING is one item only (board on dabs on masonry; stud walls are boarded under another firm line), so low cover there is right, not partial. Kept out of the code. |
| 2026-12-06 | 3b | Florin: build A + B. A (`vectors.gap`): vector and house more than 20% apart flags the item. B (`extract/layercheck.py`, prompt layercheck.v1): code draws the board layer red over the wall layers grey; a model looks at that picture only. The laptop's claude CLI was out of credit (it now says so instead of a silent unsure), so the three looks ran as fresh subagents with the same prompt, blind to what we expected. F-011 GF: partial, and it named the rooms seen by eye. F-012 FF: full, and it saw that the stud walls are simply not on that layer. F-008 FF: partial, for one room only: a space east of the corridor walled in grey, very likely the masonry core (the firm has a separate dot and dab core walls line); B cannot know that. Result: B tells full from partial on all three; it is strict on one-room gaps. |
| 2026-12-06 | 3c | Florin: partial is room by room. Overlay gets a labelled grid; prompt layercheck.v2 names each missing space by cells, with a 'maybe' (core, shaft, store, garage); code turns each into a question with the wall line run in those cells. Blind looks again: F-011 GF, 7 spaces, all the unlined rooms seen by eye, the garage marked 'maybe'. F-008 FF, 2 spaces, both 'maybe stair or void'. F-012 FF, 5 spaces, 4 of them stud partitions marked 'maybe outside this layer' (v1 said full: one look each is not steady). Rough edges: the wall run counts every line in the named cells, so neighbouring rooms and every leaf add in and two questions can share a cell; it is the size of the question, not a quantity. |
| 2026-12-06 | 4 | Reach on the 8 work jobs, take-off sheets only (plans, sections, elevations the scrapbook marks yes or maybe), every line count. F-008: 14 of 14 layered, board layer on 8, wall lines on 13. F-012: 11 of 11, board on 11. F-011: 41 of 70 layered; GA plans carry a partial board layer and complete wall layers. F-005 (refurb): 238 of 292 layered, no board layer, wall outlines on 150 (WALL_STRUCTURAL new, WALL_EXS_STRUCTURAL existing; both faces drawn, gaps at openings; 1:100). F-002, F-007, F-013: lines but no layers on every take-off sheet. F-009: one layered elevation. So 4 of 8 jobs are in reach (F-005, F-008, F-011, F-012), 3 with a board layer; the other 4 have lines with no meaning attached, out of reach without telling lines apart by shape. Name matching in this survey is noisy (a fence, a border, a title block matched 'board' or 'block'): step 5 is needed. Item kinds in reach: wall lengths and faces (partitions, linings) from plans, heights from section text; doors, windows and sanitaryware layers exist on F-008 (counts), not tried. |
| 2026-12-06 | 5 | `extract/layermeaning.py`, prompt layermeaning.v1: code lists each layer (lines, paper length, typical line, share in close pairs) and draws each alone in a numbered tile, all in one frame trimmed to where 98% of the lines are (the first try took in the title block and the plan came out small); a model gives each layer one of 15 kinds; cached by file hash and prompt; an error is not cached. Blind reads (fresh subagents; the laptop CLI is out of credit) on F-008 FF, F-011 GF, F-012 GF, F-005 P206. Board layers: same as the hand pick on all 4 (F-005 none), plus one wrong: F-011 WALL-FINISH, 9 m of short returns at window and door reveals. Wall layers: every hand-picked wall layer found, with sensible extras (existing building outline, studs, buttress, fireplace nibs); F-005 new walls and existing walls told apart. Decision: no fixed name rule needed; a board layer's run is checked against its picture before use (the overlay of check B). |
| 2026-12-06 | 6 | 12 storey plans of the 4 jobs in reach. Layer kinds by blind model reads (9 new sheets). New `extract/outline.py`: wall and opening lines on a 100 mm grid, gaps up to 2.5 m closed, outside flooded in, the building's edge walked and straightened: outer girth (gross) and footprint. Girth against the house: F-005 FF 65.8 m against 66.0, F-011 FF 61.4 against 61.8, F-012 GF 83.2 against 78.9 (+5%; door swings drawn outside add small bumps). F-011 GF 81.8 against 100.7: the house added both sides of a front pocket that is not on the plan; by hand from the plan, 82.5. Fails: F-012 FF 81.6 against 57.6, its external wall layer also draws the ground-floor flat roofs, so the outline takes them in (code cannot see this; a look at the overlay can); F-005 GF and F-011 SF, gaps wider than 2.5 m with nothing on an opening layer let the outside in; code flags a jagged shape (girth squared over footprint above 35; real plans 17 to 31). Internal wall run (faces / 2) where a layer is read as internal walls: F-011 GF +8%, F-012 GF +23%, FF +4% against the house; F-005 and F-008 have no layer read as internal walls (F-005 draws inner and outer walls on one layer; F-008's are stud and board layers, measured in step 1). 24 new rows, 34 in all, on the laptop. |
| 2026-12-06 | 7a | `evals/agreement.py`: per item kind, bias and 95% limits of (house - vector) over their mean, from the laptop's calibration file; rows marked not usable or jagged are left out and counted; a house error stays in, as it is what this measures. Outer girth: n 4, bias +4%, limits -18% to +26% (wide because of F-011 GF's house error). Stud partition run: n 3, bias -1%, limits -33% to +31%. Internal wall run: bias -34%, limits -129% to +60%: the house and the vector do not count the same walls (F-012 SF house has the cross walls only), so this kind compares unlike things. Linings: 1 or 2 rows a kind. Draft v5 and judge v2 need the laptop's claude CLI, out of credit until Dec 9: step 7b waits. |
| 2026-12-06 | 7b | The laptop CLI works again (new login). Same notes-v4 drafts, quantities recomputed in code with vector lengths in the house (no redraft, so no draft noise): F-008 separating wall lengths from the Soundbloc layer (76.5 to 160.1 m, both faces; the house missed the party walls between flats) and partition lengths (213 to 206 m), dependent areas scaled with the house's heights; F-011 GF girth 100.7 to 81.8 m. F-012 not fed: its board layer and the house's lining run measure different walls. 7 lines moved. Judge v2: every verdict reused; `evals.compare`: lost 0, won 0, quantities within tolerance the same (F-008 33%, F-011 42%). Why: the firm puts all timber-frame wall boarding in one 1,345 m2 line, which the judge pairs with one of our lines only. Final sums (`evals.totals`, F-008): 2.7 ours 2,332 to 2,909 m2, firm 578; 3.1 ours 3,665 to 4,049, firm 1,643: worse, as the draft already counts frames, boards and skim as separate lines. Decision by ADR 0033: not fed to the draft. Vectors stay a checker (step 6, 7a); the draft's overcount of layered lines is a P119 case. Ledger label "P121 vector lengths in house 2026-12-06". |

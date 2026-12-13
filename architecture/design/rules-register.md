# Rules register

Every threshold and gate the route uses, with the evidence behind it. Read this before changing a rule; update the
row in the same commit as the change. One row per rule. "Sure" says how firmly the evidence holds:
**proven** (frozen test on unseen cases, passed), **seen** (chosen after looking at the data, not yet tested
fresh), **guess** (no data yet).

A rule is changed one at a time, tested on its own, and the row records the before and after
(Florin, 10 Dec 2026).

## Room sizes (step 5b, `extract/roomsize.py`; ADR 0044; brief W1.33 items 4 to 11)

Truth for room sizes comes from two CAD jobs (C-001, C-002: the architect's room-tag areas). Their names and files
stay on the laptop (`~/bt-cad`).

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Reader model | Opus | C-001, same 69 rooms, big rooms within 10%: Opus 36/38, Sonnet 30/37, Haiku 27/38 (W1.33 item 7) | seen (one building) | a reader that beats Opus on the same frozen rooms |
| Bar for "a size we can use" | 90% of kept rooms within 10% of the true area | set before the C-001 test (W1.33 item 4) | guess (not tied to take-off cost) | Florin, 10 Dec: a room left as a question counts as 0 m2 in the take-off, so the bar may be "better than leaving it out"; to be tested as its own step |
| Small rooms: size bands | 8 m2 and over: used. 4-8 m2 bathroom, en-suite, WC, shower, toilet, cloak: used, confidence "rough, about 15%". Other 4-8 m2: size used as "presumed, check" plus one question. Under 4 m2: question (`SMALL_M2`, `WET`, `MIN_AREA_M2` in roomsize.py) | Opus size bands (8+ 96% within 10%, 4-8 73% within 10% / 88% within 15%, under 4 poor); blind re-read of the 33 rooms 4-8 m2: 85% within 15%, wet rooms 23/23, odd hospital rooms 5/10 and not repeatable (sections below). Florin, 10 Dec: measure all, flag the uncertain | seen (re-read, not a holdout) | a third CAD job with unseen small rooms; F-002 by eye; under 4 m2 is step 1b |
| Open-plan names are questions | living, lounge, dining, kitchen, hall, landing, corridor, lobby, reception, open, circ, breakfast, family | C-002: walled big rooms 19/19 within 10%, open-plan 11/20, misses up to 2x (kitchen read with the living area) (item 8) | proven (rule B, 24/25 on unseen C-002 rooms, item 9) | a floor-total bound (floor total less the walled rooms) |
| Another room's name inside the outline | question | C-002 merges (item 8); part of rule B | proven (with rule B) | - |
| Own name must be inside the outline | else question | name check; never fired wrongly on C-001 (item 4) | seen | - |
| Crop side | 14 m | a 9 m room fits with its walls | guess | C-001: a 66.9 m2 room too big for the crop (item 5); bigger rooms need a bigger crop |
| Corner snap | 0.05 m to a drawn line | code choice | guess | - |
| Scale must check | bar regression or stated paper size within 2% | never measure on an unchecked scale (rule 4) | proven by construction | - |
| Which labels are rooms | room words list (`ROOM`), "drawing" and "day" removed | "DRAWING No." was read as a room | seen | F-002 (10 Dec): notes such as "garage door to be ...", "skylight over bathroom", "kitchen countertop" pass as rooms and become false questions; "CLOSET" is missed |
| Which sheets are floor plans | scrapbook kind plan, take-off yes/maybe, title not services/structure/roof/site/existing/ceiling (`NOT_GA`) | F-005: 129 "plan" sheets included services sheets | seen | F-002 (10 Dec): the same plan on 4 sheets, every room counted 4 times |

### Where the questions come from (10 Dec, 860 room labels on 6 work jobs)

Measured 174 (20%); under 8 m2 229; no outline 228; open-plan name 161; another name inside 63; own name not
inside 5. F-002 by eye: of 14 questions on one sheet, 2 are real (living, kitchen/dining); 6 are notes, not
rooms; 6 are small rooms read right.

### Step 1 check: error by room size, Opus only (10 Dec, no spend, seen data)

All Opus readings with a CAD truth (C-001 69 rooms, C-002 60 + 49), open-plan names and name-check failures left
out, banded by true area:

| True area | Rooms | Within 10% | Within 15% | Median error |
|---|---|---|---|---|
| under 3 m2 | 14 | 57% | 64% | 8.7% |
| 3 to 4 m2 | 7 | 14% | 43% | 15.5% |
| 4 to 8 m2 | 33 | 73% | 88% | about 5% |
| 8 m2 and over | 82 | 96% | 98% | 3.1% |

Under today's bar (90% within 10%) the 8 m2 cut is right: 4 to 8 m2 rooms reach 73%. Their misses are small
bathrooms and changing rooms, 10 to 18% off (about 0.5 m2), one change room 49%. Under 4 m2 is poor on any bar.
So a lower cut (4 m2) only holds if the bar becomes about "within 15%": step 1 depends on step 4. Seen data: a
new cut must still pass a frozen test on unseen rooms (C-002 has about 36 rooms never read).

### Step 1 blind re-read: small rooms 4-8 m2 (10 Dec, frozen and hashed, run once)

Fresh Opus readers, no earlier answers, same crops and prompt, the same 33 rooms (laptop `~/bt-cad/small`).
Bar: 85% within 15%. **Result: 28 of 33 (85%), passes on the line**; within 10% 25 (76%), median 5.4%.
- By building: C-002 (residential) 23 of 23; C-001 (hospital, colour-filled, odd-shaped rooms) 5 of 10.
- The 5 misses are big, not 0.5 m2: 16% to 51% (a 7.0 m2 utility read 10.6). The same rooms read well before
  (the tech room 0.9% then, 43% now): on small odd rooms the reader is not repeatable.
- 23 of the 33 are one repeated bathroom type: the C-002 pass is about 2 distinct rooms.
Reading: plain walled small rooms (bathrooms, en-suites, WCs) size well; small odd rooms (utilities, changing,
tech) do not, and nothing in the reading flags which is which. Not yet built into the route.

### Step 1 applied to the tuning jobs (10 Dec, stored readings recounted, no spend)

Of the 229 labels under 8 m2 on 6 jobs: 52 wet rooms now used (rough, 297 m2), 53 odd rooms presumed (311 m2), 124 under 4 m2 stay questions. Rooms with a size: 174 to 279 of 860 labels (20% to 32%); area 3,050 to 3,658 m2 (+20%). Counts include repeated sheets (F-002 shows each plan 4 times).

Score (10 Dec, house + draft v5 twice a side, 6 jobs, judge v2): **no clear change.** Firm lines won 7, lost 6
(F-011 +5, F-012 -3, others 0 or -1, none significant). Matched-work closeness about 70% both sides (F-008 71 to
65, F-009 71 to 74, others within 4 points). Quantities within tolerance move both ways within run noise. Kept:
harmless, and small rooms are now sized with the doubtful ones asked. Small rooms are not a score lever. Note: the
house marks presumed sizes and asks, but the draft line does not carry the word "presumed" (gap, to fix with the
draft prompt). Ledger: "small rooms 2026-12-10".

### Step 3 check: why 228 labels got no outline (10 Dec, stored readings, no spend)

Sorted by label text: 117 are notes or spec text (office addresses, "moisture resistant plasterboard to bathrooms",
revision notes). The other 111 carry a room word, but crops seen by eye (F-012 P333 R20, P334 R03; F-007 P002 R35,
R42) are not rooms either: labels in a dimension strip under the plan ("BEDROOM ... DRESSING ... EN-SUITE") and rows
of a door schedule ("Master Bedroom", "Snug"). The reader rightly gave no outline. So the crop is not the limit:
no crop-size change. The 860 labels hold far fewer rooms than counted; the real unsized rooms are mostly the
open-plan questions (161) and outlines that took in a neighbour (63). Step 2 (drop notes before reading) is a
clean-up that saves reading cost, not a score lever.

### Order of changes agreed (Florin, 10 Dec)

One at a time, each tested on all the tuning jobs and recorded here before the next:
1. Small-room cut: lower it by the error-by-size data (not drop it).
2. Notes mistaken for rooms: drop them, not ask.
3. Crop too small for big rooms.
4. The bar itself.

## Counting once in the scorer (`evals/count_once.py`, ADR 0052)

Every rule in this table applies only with the `once` flag (off by default; `--once` on `evals.qty_compare`,
`evals.compare`, `evals.totals`). Without it each scorer keeps its old rule, so no existing score changes.
In practice every rung since 12 Dec is scored with `once` on (E36 kept it); flipping the default waits for the
coordinator's yes (ADR 0052).

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Keyed lines: one faces and storey once | per coat the distinct sources add; the storey is the largest coat | the firm writes one area once per layer (house-accuracy review, 12 Dec: F-011 53 layer repeats) | seen | a coat rule that lifts the wrong-job control (E33 did, inside judge groups) |
| Firm visible coats are one coat | paint, tile, finish added together | F-011 wall finishes are split by room and type (W1 to W5) | seen (one job) | a job whose paint and finish lines cover the same rooms |
| Matched-group and size de-duplication (`compare.group_closeness`, `totals` size) | default (old): firm lines of equal quantity (to 0.01) once in a matched group, ours added; size level, equal quantities within 0.5% once. With `once` (new, off by default): `count_once` on both sides, firm lines tagged | E33: the old rules see only equal numbers, so a firm area split by storey or room reads 0.25 to 0.5 against our one line; E34: with tags, unknown storey must add or the wrong job gains | seen | E34 settled: the coordinator turns `once` on for all scorers together |
| Firm line of unknown storey | a part that adds (storey "unknown"), never the whole building; only our own storey "all" line may stand for the storeys | E34: as the whole building it let one wrong-house line match pooled F-011 wall groups (wrong 55 to 91); as a part, wrong 63, right drafts kept | seen (6 jobs, 5 controls) | a job whose untagged-storey lines repeat the whole house |
| Un-keyed equal areas | m2 within 0.5% count once; runs, counts, volumes, weights never | E25 (m2 only); E33: extending it to m merged DPC and cavity trays along one run | seen | - |
| Wall once, not per leaf | inner and outer leaf lines each summed, the larger | E25 | seen | - |
| Firm storey from text | the last storey named, with floor, level or storey after the ordinal; attic, loft, roof space = sf | "first fix" was read as a storey; heading paths name the previous heading first | guess | tags shown to Florin |

## Key set, cheap tests and judge (W1.34; [method](method.md))

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Short circuit bar (test 2) | named exact >= 90% on each of the 6 work jobs before houses run | Florin, 13 Dec 07:16; ceiling: a house cannot measure an entry the key set lacks (rungs 2 and 4 lost on key set misses) | guess | the first job that passes, scored by a full rung |
| Named exact (test 2) | a firm line counts only if its NRM group is yielded by the job's sheet kinds and its node words are on such a sheet | the first drawing-sourced tag was circular, 100% by definition (13 Dec 08:53) | seen | the drawings-only tag replacing it |
| Same-unit gate | a dictionary merge must keep test 2's same-unit score at or above the pre-merge exact score on every job | dictionary 2.4 failed on F-011 (-8, windows nr vs m2), rolled back (E62); passed on all 6 after the openings rule (E65) | seen (6 jobs) | - |
| NRM unit wins | a node carries NRM 1's unit; the firm's other unit goes to `also` or the unit gap | Florin, 13 Dec 09:22; 57 of 185 test 1 misses were unit twins | seen | - |
| Full rung only when flat | a full rung runs only when one-fix loops no longer move test 1 or test 2 | rungs 1 to 4 ran before the key set was ready: worse or level (night 12-13 Dec) | seen | - |
| Wrong-job control bar | a judge that scores another job's draft above 10% is a view, not a headline | node judge 14% (E48), 10.0% after the generic-node rule (E49) | seen | - |
| Generic node never proves a match | a match on a generic ("unspecified") node counts as no match | 16 of 58 wrong-job matches came from one generic wall-finish node (E49) | seen | - |
| Storey join | firm line with no storey may join our storey lines; a view only | +2 lines over rungs 2 and 3, not significant (E50, E51); ADR 0059 proposed | seen | Florin accepts ADR 0059 |


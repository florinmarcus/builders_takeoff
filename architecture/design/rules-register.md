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
| Small rooms are questions | traced area under 8 m2 | C-001 (Sonnet): small rooms 10-42% off, big 17/18 within 10%, cut chosen after seeing (item 4). C-002 (Opus): all sizes 41/58 within 10%, big 30/39, so small about 11/19, open-plan merges mixed in (item 8) | seen | error by size band (under 4, 4-6, 6-8, 8+) on the CAD rooms read by Opus, walled rooms only; lower the cut to where the error crosses the bar. F-002 WC (3.5 m2) checked by eye: right |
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

### Order of changes agreed (Florin, 10 Dec)

One at a time, each tested on all the tuning jobs and recorded here before the next:
1. Small-room cut: lower it by the error-by-size data (not drop it).
2. Notes mistaken for rooms: drop them, not ask.
3. Crop too small for big rooms.
4. The bar itself.

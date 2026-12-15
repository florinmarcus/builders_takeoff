# Rules register

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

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

## Double counts in the inventory (`extract/keyset.py` conflicts; rung-2 deep dive F-008, E50)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Same material, same place | two listed m2 entries, different elements, one material family named by type and id, same stacked face, building and storey | the deep dive's F-008 frame (2.1.5 in 2.5.1) and ceilings (3.3.1 under 3.3.2); a looser first rule (descriptions, nr items, all faces) gave 200+ false pairs | seen, one deep dive | a second deep dive's double counts |
| Keep | the whole build-up over a part; of two wholes, the composite naming all the other's materials and more | a rendered frame holds its frame; batten and joist, or sleeper and foundation walls, are separate items | guess | - |
| Faces | walls, linings, ceilings, floors, roofs only | foundations and openings hold items side by side | seen | - |
| Two layers (E52) | two part layers, different elements, one naming only the other's materials; keep the lower NRM group | rung-3 deep dive: F-008 wall board 2,874 m2 under 2.7.1 and 3.1.1, the same 69 house quantities | seen, one deep dive | F-012: its house measured the wall finishes (918 m2) and left the partition board a question, so the rule there would drop the measured one |
| Stairs apart | 2.4 left out of the two-layer rule | F-012: a stair soffit board paired with the room's acoustic ceiling board | seen | - |
| House check | same storey, room and value for half the smaller entry's m2 quantities; different elements, same family | finds only F-008 e73 and e78 over 8 runs; one build-up's layers share areas by right | seen | - |

## Rung 5 inventory rules (`extract/keyset_rules.py`; coordinator for Florin, rung-5 deep dive, E53)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Legend match | word weights log(nodes / nodes with the word); node name words x3; head noun in the name first; item cut at a dash, bracket or preposition | F-007, F-011, F-012 legends read by eye: "socket in enclosure" is a socket, "radiator" not a valve | seen, 3 legends | a legend item placed on the wrong node at review |
| Legend floor | under 12: no entry; 12 to 17: type to confirm; 17 and over: confirmed | below 12 the matches read wrong (a feature light on an air-con unit, an audio-visual hub on a cable) | guess | the house worker's counts per legend entry |
| Door kind | from location, type and comment columns only; a room-only row keeps the kind the inventory holds | handing reads "outward opening": every F-008 store door became an opening; F-011 attic doors the model read as cupboards | seen | - |
| One mark, one entry | a door mark as printed (spaces and case aside) in two listed 2.8 entries fails | F-011 v2: 9 marks in two entries; the normalised tag reads D0-03 and D1-03 alike | seen | - |
| Sanitary split | only from a lumped entry; two or more kinds split, else the lump stays | F-012: one kind (bath) beside listed basins and WCs; its lump may hold more | guess | - |
| Finish keywords | specific first (microcement, resin, stone, vinyl) then general (tile, timber); stairs stay | F-011 finish schedules | seen, one job | a second job's finish schedule |

## Fill loop: sheet kinds, test 1, test 2 (`extract/sheetmap.py`, `extract/fillcheck.py`, `evals/drawing_tags.py`; E54, E55)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Sheet kind | transcript kind, then title words (electrical, drainage, foundation, roof, site, location) | transcripts lump every plan as "plan"; 6 work jobs | seen | a sheet a title misreads |
| Not ours | location plans, ground reports, surveys, CDM, planning, ecology, issue sheets, building control, concept issues | F-011 and F-012: 98 ground-report pages flagged as drawings; reports hold no measured work | seen | a report that holds measured work |
| Spec files must be read | file named spec, work sections, scope of works, employer's requirements | F-012 CAWS work sections (61 pages) and scope of works unread; F-011 spec and mechanical spec unread | seen | - |
| Shown | firm line's NRM group is one the job's sheet kinds must yield | the E51 tag depends on the inventory: an inventory target on it is met by definition | seen | - |
| Named | shown, and the node's own words (dictionary id and type, generic words dropped) are on a sheet that yields its group, or on an inventory schedule's pages whose kind shows the group (P140, 13 Dec: `sheet_words` with the inventory and rows); an unspecified node needs only shown | F-002: its sheets name no finish layer, so its finish lines are the estimator's, not the inventory's | guess (P140 part: proven by construction, tech golden L2; F-012 named 61 to 71, F-011 334 to 335, others unchanged) | a named line the sheets do not show by eye |
| Legend lumps (E56) | a lump is a catch-all or an entry whose items went to 2+ item entries; one item entry beside a services node defers to it | F-011: "5 amp single socket" matched by words, the inventory held it as a lamp socket (right) | seen | - |
| Entry source (E59) | all the node's own words (dictionary id and type) on one sheet whose kind yields its group, or on a spec item | rule 4; F-007: 26 listed entries cited no sheet | seen | a node whose words the sheets print differently |
| Wall parts (fix 4, E60) | part words on a section, elevation, detail, notes or plan line | F-011, F-012: padstones, copings, trays named on sections, not listed | seen | a part named only in a general note that does not apply |
| Unit twins (E61) | same element, type, layer, id stem; kept unit: rule card, else m for linear parts, nr for discrete parts, else not item | NRM 1 sets one unit per item; the build split items by the unit each line was written in (272 nodes) | seen | a twin pair that is two items |
| Same unit (E61) | firm line unit equals the node's unit | coordinator: covered in another unit cannot score a quantity | seen | - |
| Named items (E63) | item words on a plan, section, detail or notes sheet, or a spec item | F-007, F-008, F-011, F-012: loft quilt, boxing, partitions, access panels named, not listed | seen | an item named for another job phase |
| Finish row not ours (E64) | setting out, refer to, see schedule, datum, north, grid line | F-011 finishes schedule: setting-out points and code keys sat on 3.2 other | seen | - |
| Sheet not ours (E64) | copyright notice, invoice, planting palette | F-011: four sheets read as not read | seen | a palette that holds quantities |
| Openings (E65) | count from schedule rows, else tags drawn on an elevation or plan; area width x height from the schedule; an unstated entry holding the rows gives them to the one typed entry of its element | F-011: 39 window rows on an unstated entry, the spec's timber windows on another with none | seen | two typed entries in one element |
| Legend head noun (E66) | skip light, lighting, fitting, unit, point, system, outlet, fixture, mounted, installed, specialist, control as the head noun | F-007, F-012: "LED batten light" read as a light, matched nothing; the batten is the item | seen | a legend where the generic word is the item |
| Legend routes (E66) | "flow and return", "circuit", a closing "supply": a route, not an item | F-011 pipe colour key, F-007 circuit line | seen | - |
| Title kind (E71, was title skip E67) | a sheet titled as a drainage survey report, existing plans or elevations, or a planning proposal image is its own kind: survey sources or checks 8.6, existing sources 0.2 and 7.1 and checks the rest, planning image checks materials | Florin: no sheet is ignored | seen | - |
| Ground report pages (E72) | a summary, recommendations, conclusions or "comments on" heading in a page's first 600 characters, or foundations with depth, groundwater or contamination on it | F-012: 3 of 29 pages (the comments on foundation design) | seen | a report with no such heading |
| Room moved (E73) | a room's area moving more than 10% between existing and proposed plans, or a room gone or new, shows an alteration | rule; F-002 had its alteration entries already | seen | rooms renamed, not altered |
| Storey finishes (W1.46) | each storey a proposed floor plan shows with rooms (title gives the storey, transcript `rooms`), and each storey an entry names, needs a floor (3.2), wall (3.1) and ceiling (3.3) finish entry or question on it or on `all`; miss `storey <s>: no <floor|wall|ceiling> finish` | cloud baseline 14 Dec: F-007 inventory had no floor finish (3.2) entry at all, F-002 finishes on the ground floor only (none on 1st, 2nd); 16 firm lines; storeys from entries only missed storeys no entry named; tech golden T-L3B ground floor finishes only, first floor entries on `all` | proven by construction (tech golden T-L3B, unit tests); not yet run on the 6 work jobs | a storey with rooms that has no finish work (a plant room, a shell), or a plan title with no storey word |
| Services shown (W1.46) | a 5.x group's words (5.4 cold water, 5.5 heat source, 5.6 heating, 5.7 ventilation, 5.8 electrical, 5.9 gas, 5.12 alarms and data, 5.14 builder's work printed) on a proposed drawing's title, labels, notes or schedule rows need an entry or a question in that group; a line with no, not, none, omitted, by others, existing or retained is skipped; the transcriber's prose is not read; 5.14 only where printed, never from other services (T-L2: an electrical legend with no builder's work drawn named a false 5.14 miss) | cloud baseline 14 Dec: F-008 passed test 1 with 0 misses, the firm measured 12 lines in 5.6, 5.7, 5.8, 5.14 with no inventory entry (no symbol sheets picked); F-009 5.6 too | guess (unit tests; no miss on T-L2, T-L3, T-L3B); not yet run on the 6 work jobs | a services word printed for another job phase or a general note that names a service not in the work |
| Legend kind noun (W1.59 C1) | a legend item's head naming light, socket or switch (`KIND_NOUNS`) matches only nodes of that family (lighting., power.) or whose words carry the kind; none agree: the old match | F-007 deep dive 15 Dec: "wall mounted external light fitting with PIR" on `aircon.external_unit_nr` (16.8, on "external"); tech golden W1.59 C1 | proven by construction (tech golden W1.59; 80 legend texts in the tests: one multi-item string moved) | a light or socket whose node sits in another family |
| Legend kind on a held node (W1.59 C1) | test 1: a legend item whose node a legend entry holds for other items, and not this one, is a miss (`... held by eN for another kind, not stated shared`); the inventory states the share by joining the item to that entry's legend (`legend_entries`), with a locator question, so the house counts both kinds in it | F-007: two socket kinds (above worktop, low level) on `power.twin_socket_nr`, test 1 passed as "node already listed"; 2 firm lines | proven by construction (tech golden W1.59) | an entry with no legend list: its kind is not known, still "node already listed" |
| Sheet implies a run (W1.59 C7) | a foundation plan sheet needs an entry or question on a 1.1.1 run node in m (`RUN_NODES`: strip, concrete, general, cavity wall, earthwork support); miss `foundation plan present: no 1.1.1 run entry (m)` | F-007 deep dive: a foundation plan, no run entry, though the run is measurable without a depth | proven by construction (tech golden W1.59) | a foundation plan of pads or piles only |
| Lean-to abuts a wall (W1.59 C7) | a proposed roof plan, section, elevation, plan or detail printing "lean-to" (not negated) needs an entry or question on `roof_cover.flashing_m`; miss `lean-to roof part abuts a wall: no abutment flashing entry (2.3.2 m)` | F-007 deep dive: glazed lean-to (2.3.5 m2) listed, no abutment flashing (2.3.2 m) | proven by construction (tech golden W1.59) | a free-standing lean-to (no wall) |
| Floor split by room kind (W1.59 C13; rebuild rule `floorsplit`) | no floor finish named in the building (only `floor_finish.unspecified_finish` or `general_item`, no schedule rows): each storey a plan draws with wet rooms (bath, en-suite, shower, WC, cloak, toilet) and dry rooms gets two entries, marks `<s> wet rooms` and `<s> dry rooms`, rooms listed, type to confirm; circulation is dry (the dictionary has no circulation floor node) | F-007 deep dive: one floor line over all storeys; the firm splits the wet-room floor; 1 firm line | proven by construction (tech golden W1.59) | a dictionary node for circulation or wet-room floors |
| Inventory before house (W1.44) | the house (`python -m extract.house8`) refuses an inventory with any test 1 miss, or with no test 1 result, exit 4, before any model call; an accept file (`--accept-test1`) naming each miss word for word with a reason lets it run, kept in `_meta.test1` | F-007 cloud baseline, 14 Dec: test 1 named 8 misses (no floor finish entry, a whole NRM group missing, 5 schedule door rows held only by a catch-all), the house ran anyway, about 5 firm lines lost that test 1 had named; tech golden T-L3B with group 2.7 taken out is refused | proven by construction (tech golden T-L3B, unit tests) | test 1 rules that miss real work, or name work the drawings lack (the box houses' accept files: floor plan yields 2.8, 3.1, 5.1 the drawing does not have) |
| Named, not usual (E80) | a line (transcript, notes, key or legend row) holding the node's head noun (last word of its id) and one qualifier (another id word, or a word before the head noun in its `what`) names it | F-007: stud partition and extract fans demoted to usual though the key named them (v15 regression) | seen | a qualifier common to many lines |
| Legend unit (E80) | a legend item matches nr nodes; any unit only when no nr node matches; a closing "outlet" picks an outlet node; automatic air vent and drain-off cock are pipework accessories | F-007 strip light on an item node (1 item for 2), TV outlet on the aerial; F-011 air vent matched a drainage vent | seen | a counted item whose only node is an item |
| Opening type (E80) | the schedule's type column; else rows alike in every cell but mark, room, level, comments and quantity are one type; with no rows, each drawn tag | F-011 7 external doors in one entry, firm one line per door. P141 (13 Dec): a mark column headed "Door Ref", "Door No." or "Window Reference" was read as a type cell, so each row was its own type, named by its row id: F-012 29 doors gave 29 types (18 by size and rating), 33 windows gave 33 (16); F-008 marks were row ids. Now the mark column may carry door, window or opening first. Runs scored so far used inventories before pertype (F-012 v2, F-008 v4): no ledger run moves; F-012 v23 changes at its next pertype rebuild | seen | a schedule with a finish or hardware column that differs per room |
| Type from sheet words (P142) | an entry on a general node moves to a typed node of the same element, unit and face when one short printed line (a label or a note on a drawing, 160 characters or fewer, not about existing work or demolition; never a spec paragraph or the reader's "what is drawn") holds every word of the typed node's id and a word of the element's face (wall, floor, roof...); each more node so named becomes an entry of its own (build-up layers); a node for any material yields to one naming its material; a node already taken is skipped. A label confirms the type (plan_label); a note is no rung (N4), so the type stays to confirm with a question quoting the note | tech golden L3 (13 Dec): one run of the box house put 6 of 9 entries on general nodes though the sheets print every type; on its own transcripts the rule types 5 (wall brick, block, cavity insulation; slab, DPM, insulation; strip foundation; single ply; flat joists), the ceiling (no finish printed) stays general. Real jobs, frozen inventories: general entries 36 to 35 (F-008 4 to 3); test 2 drawing F-008 13 to 14, the other five unchanged; spec paragraphs and long notes first typed 6 F-011 entries wrongly (drawing 321 to 305), so they are left out. Runs scored so far used inventories built before it: no ledger run moves; an inventory built or rebuilt (`typewords`) after it can | seen | a short note that names a type for another element on the same face |
| Duplicate view (E71) | same sheet kind, same title (tile marks, revision and sheet numbers removed), page words shared at least 0.85 | F-002 existing plans twice, F-011 survey and utility sheets twice | seen | two revisions that differ in one drawn change |
| Finish plan note line (E68) | a note line with no code must match a node at the sure score; a code line may be weaker (to confirm) | F-011 reflected ceiling plan notes (hatch keys, curtains) matched wrong nodes | seen | - |
| Cited view (E70) | a sheet is cited on an entry when its kind yields the entry's group and all the node's own words are printed on it | 66 sheets cited by no entry; 3 left | seen | a common node word printed everywhere |
| Finish layer (fix 1) | surface word and layer word on one sheet line; sheet kinds floor plan, section, detail, notes, schedule, roof, foundation | the biggest named miss: finish layers, 54 lines over 6 jobs | seen | a layer named for another surface on the same line |

## Wall runs and room perimeters (step 5d, `extract/wallruns.py`; deep dive v13 F-008, E49)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| A wall is a pair of parallel structure lines | 60 to 450 mm apart, overlapping at least 300 mm | stud 63 to cavity wall 440; shorter overlaps are jambs and nibs (F-008 P019 drawn and looked at) | guess, one job | a second CAD job (F-011, F-012) |
| Pairs side by side are one wall | bands within 160 mm, lengths overlapping | a twin frame drawn as 4 lines counted 3 times before (F-008 P019: 285 m to 147 m internal) | seen | - |
| External run | centre within 700 mm of the outside | the outside as the outline finds it | guess | - |
| Door ways closed for rooms | up to 1.1 m; door layers left out | swing arcs drawn as lines cut halls into scraps (F-008: FF rooms 229 to 290 m2) | seen | wide double doors in a room |
| Room | 1 m2 or more, wider than 400 mm | thinner spaces are cavities between faces | guess | - |
| Open air | a balcony or terrace word and no indoor room word inside | a kitchen holding a balcony door label was dropped | seen | - |
| Services sheets | titles with M&E, services, electrical, lighting, drainage ... not measured | F-012 "ME SF": walls partly drawn, rooms zoned | seen | - |
| One sheet per storey | GA title first, then board lines, then the longer run | F-011 has a GA set and a planning set of the same storeys | seen | - |
| Big room | over 60 m2 is a doubt | F-009: door ways over 1.1 m join rooms into 200 m2 | guess | - |
| Skirting | room perimeters less door widths (schedule size, both sides; external one side) | the firm's 741.6 m on F-008 is the check, never the target | guess | - |
| No CAD layers: walls from the plan picture (`extract/wallpic.py`) | solid black line pairs 60 to 450 mm apart; kept only when hatch crosses face to face (at least 2.5 strokes a metre and 3 one way, each across 0.6 of the gap, diagonal 20 to 70 degrees, no end over 0.15 of the gap outside a face, no stretch without a stroke over the larger of 500 mm and 0.3 of the pair: crossed or one way) or board lines run 8 to 30 mm inside both faces (half the length or more, by the stretch alongside the pair, never the midpoint; at most 250 mm thick); another long line inside = two walls, words only or nothing = not a wall | F-007 P002 (W1.34 house v14, 13 Dec): furniture, dimension and text boxes paired as walls until the band was read; the sparse 3.6 N block hatch is about 6 strokes a metre; dimension ticks and extension lines read as hatch (GF block 40.5 m against about 14.6 m drawn) and board lines judged by their midpoint missed (stud 4.5 m against about 8 m drawn) until these rules; T-L2-W plants each | guess, one job | a second flattened plan (F-011 P919 to P927 are covered by CAD runs) |
| Picture pairs to walls | a pair holding a narrower kept pair is two walls (a radiator or a towel rail between faces); a pair whose two faces lie inside narrower kept pairs is the gap between two stud walls; pairs side by side are one wall only when neither is over twice the other's thickness | F-007 FF: a 436 mm "stud" over two walls and a radiator; T-L2-W D and E | guess, one job | the ensuite divider with towel rails still reads 2.1 m of 2.8 m (F-007 FF) |
| Picture runs: plan, storey, side | runs within 1.5 m are one plan, named by the nearest "... floor plan" title (one plan on a sheet: the sheet title); no storey: not used; outside flooded with openings up to 3.5 m closed; a leaf within 450 mm alongside an external leaf is external; two masonry leaves within 450 mm of each other inside the outline are one cavity wall, `separating` (integral garage, party wall), not two partitions | F-007 GF: bifolds and the garage door let the outside in at the CAD rule's closing; the garage cavity wall (cross leaf, insulation, hatch leaf) read as 16.4 m of internal block | guess | a recessed entrance closed in by the 3.5 m rule reads as separating (F-007 GF, 1.8 m) |
| Picture runs only where a storey has no CAD runs | a storey with a CAD sheet uses it; of several picture sheets the longest internal run | F-011: finishes plans P922, P923 drew boards as walls (250 m internal against 103 m CAD) | seen | - |
| Picture kinds to the key | each named key's rows ("KEY - ...", rows within 90 mm) read by the swatch before the words: crossed or one way (3 diagonal strokes 20 to 70 degrees one way; a stroke square across is a box edge), board (3 lines alongside or more: faces and a board line; 2 are a cell's edges); each swatch line counted once. A line within 1.6 text heights under a row, starting where its words start, with no swatch lines of its own, runs that row's words on (one row); a label cell (Comments, Notes, Remarks, Revisions) is no row. A fill two or more rows share is `kinds_ambiguous`, each of its runs `ambiguous`, and the plan's `doubt` says so: the house asks, never picks a material (W1.60 C8) | F-007: brick and 3.6 N block share one-way hatch; 7.3 N and Hemelite crossed; 70 stud board. Deep dive 15 Dec (2.7, numbers only): 8 key rows read into 3 fills, a 2-line material read as 2 rows, a Comments row read as board; total walls -4.7% but block +11%, stud -23% | guess (T-L2 key-4 page) | a key drawn as a table; a wrapped line indented under its row |

## Counting once in the scorer (`evals/count_once.py`, ADR 0052)

Every rule in this table applies only with the `once` flag (off by default; `--once` on `evals.qty_compare`,
`evals.compare`, `evals.totals`, `evals.money_right`, `evals.scorecard`; the money views rebuild the groups by the
same rule, E35). Without it each scorer keeps its old rule, so no existing score changes.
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
| Firm storey from text | the last storey named, with floor, level or storey after the ordinal; attic, loft, roof space = sf; a span "A to B" is A; GF, FF, SF, TF followed by a number are finish codes, not storeys | "first fix" was read as a storey; heading paths name the previous heading first; E37: F-011 "Ground floor to First floor" walls were tagged one storey high (28 lines) and "Type FF-07" floor finishes first floor (15 lines) | guess | tags shown to Florin (`area-tags.E37-changes.txt` beside the ideal set) |
| Firm repeats | two firm lines of one faces, storey and layer within 0.5% under different headings count once; under one heading they add | principal review 12 Dec: F-011 R78 + R373 (one 154 m2 board layer filed under the roof and under the ceilings); E37: 2 such pairs on F-011, none on 7 other jobs; no score changed | guess | a job where equal rooms sit under different headings |
| Storey lines joined (`judge_flow.storey_join`, own flag `--join`, not tied to `once`) | our lines that are storeys of one total (same words before the storey, measures without storey, layer, unit, NRM 1 code) and in no group join the group holding a sibling; firm lines never move | E40: the judge paired the firm's whole-building lines with our GF line only (F-008 v10: 16 and 8 such lines); E41: v10 F-008 6/8 -> 12/11 of 50, old route 12/13, 0 joins on older drafts | seen (one job) | a wrong-job v10 draft that gains from the join; a firm line per storey left in a group with all our storeys |
| Code pull (`judge_flow.code_pull`, own flag `--pull`, count mode `+pull`, ADR 0081 proposed, replaces ADR 0076's sub-code rule) | (1) our line in no group joins the one group holding a line of ours of its item family (node stem or `FAMILY_ALIAS`: towel warmer ~ towel rail, level shower ~ shower tray) in the same NRM 1 element and a firm line in its unit; no node, `other` or `general` node: never; (2) a firm group with no line of ours takes the one line of ours in no group of its sub-code and unit (room when both name one); two groups or two candidates: nothing moves, logged; grouped lines and firm lines never move; pair judge only | F-007 free rescore (15 Dec): ADR 0076's sub-code rule made within 10% 20 -> 19 of 46, within 25% 29 -> 26 (radiators, thermostats, a programmer into the towel rails, 17 against 5; flue into boiler; duct terminals into fans; screen into shower). T-L1-10: no pull 0%, sub-code rule 33% (control 33%), family + one candidate 100% (control 0%). T-L1-09: 50% -> 100%, control 0% -> 50% (one family split) | guess (synthetic; no real rescore yet) | a laptop rescore of the work jobs with `--pull` worse on within 10%, the wrong-job control with `--pull` over its bar, or an alias joining two items |
| Storey join scope (E75) | siblings by v13 line id without storey, or by code + unit + layer + words without storey words; only into groups whose firm lines have no known storey | E75, ADR 0059 (proposed): rung 3 v13 7 / 4 joins per draft, lost 1 won 5 p 0.22; rung 2 (6 jobs) lost 4 won 2 (sum overshoots: F-012 R98, F-011); old route 0 joins on 6 jobs; wrong-job control (F-007 as F-011, F-008 as F-012): 3-4 joins per v13 draft, 0 lines gained, all runs under 10% | seen (two jobs) | a gain at p < 0.05 on both routes puts it in the headline; a wrong-job draft that gains from it drops it |

## Data dictionary and job inventory ([contract](dictionary/README.md), [short circuit](dictionary/stages/6-score.md), ADR 0057)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Short circuit before measuring | the share of firm lines whose every placed node (placed once per job against all dictionary nodes of the group) is a listed entry (type confirmed or to confirm) of the job's frozen inventory must be at least 90%; usual questions are reported apart and never count; `other` placements are off the list; no usual list counts until built from more than the work set (deep dive 2, N5, N6); reported two ways: lines with a document source (mark set by code from the scan, `sources_map`), and all lines; below it, fix the list by one prompt or dictionary change run on all 8 jobs (never a hand edit) and run no house, draft or judge for that job (evals only; the firm's take-off tests a list, never builds one) | set by Florin, 12 Dec, as a start. E42: with the v1 dictionary most firm lines land on "other" (F-011 208 of 553 on a node, about 38%). Deep dive 12 Dec: from the documents alone F-008 can reach 42% to 48% (26 of 50 firm lines have no drawing source), F-012 at most 78% from drawings (38 of 174 need spec or scope). E48 (13 Dec, 6 work jobs, dictionary v2): exact node, counted lines pooled 52.6%; with a listed to_confirm entry covering its element (coordinator's rule for Florin, N1) 77.5%; lines with a document source 89.3%; no job reaches 90%. Both shares are always reported; the gate headline is the exact node (strict, 52.6% pooled), the element rule is the upper bound (coordinator for Florin, 13 Dec) | guess until the first inventories are measured | the first inventories built from dictionary v2 on the work jobs |
| Wrong-job control bar (node judge) | a job's firm lines placed against another job's draft must cover at most 10% of them (F-011 against F-007's draft; pairs and bar in `evals/controls.json`) | E42, 12 Dec: 3% and 5% on the two controls run; deep dive 2 asked for the bar in writing. E78 (dictionary v2.2, 13 Dec): 9%, 9%, 4%, and 14% on sm-r1-g3 (rises); E79 with the generic-node rule: 9%, 9%, 4%, 10.0% (on the bar) | guess | the first controls on dictionary v2 ([open question 14](dictionary/open-questions.md)) |
| Generic node never proves a match (node judge) | a group of nodes that holds an `other` or a node whose type is `unspecified` on every axis is never quantity right, whatever its totals (`judge_node.generic`, `judge_flow.qty_right` reads the group's `generic`) | E79, 13 Dec: in the sm-r1-g3 control 16 of 58 right lines came from one unspecified wall-finish group (16 firm lines against 3 of ours); the rule took the control from 14% to 10.0% and true jobs lost 1 line on 3 of 20 job scores. Principle (coordinator): two take-offs agree there by what they leave out | sure (principle) | a dictionary where general nodes carry a type the drawings give |
| Dictionary build target (work set) | at least 95% of each work job's firm lines on a dictionary node (not `other`) when the dictionary is built; prelims, overheads and risks (groups 9 to 13), kinds `allowance` and `running`, and lines worded as options, provisional or prime cost sums, contingencies or allowances left out (`extract/dictbuild.py` `counted`) | set by the coordinator for the night run, 12 Dec. E44: v2 reaches 95.5% (F-009) to 100% per job | met on the work set it was built from; says nothing about a new job | the holdout check and the second firm |
| Holdout dictionary coverage bar | at least 85% of the counted firm lines of F-003, F-006, F-010, pooled, on a dictionary v2 node (counted as in the build target row; placed with the build's rules, no new nodes); run once; the result goes to Florin with no change made to the dictionary | set by the coordinator for Florin, 13 Dec, before the check ran (open question 11); written after E44 showed 61% of v2's nodes held by one work job. E45 (run once): 62% pooled (F-003 75.5%, F-006 98.2%, F-010 44.8%), not met | guess | the second firm's jobs |

## House v8 code questions (stage 3, `extract/house8.py`; ADR 0058)

Each raises a question, never fails a house. Evidence: the house-depth deep dive (12 Dec, laptop note), 30 groups
traced to the drawing on F-008, F-012, F-011.

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Whole-plan entry against its storey outline | under 0.9 x outline inside the external walls: question (`WHOLE_PLAN_MIN`) | F-008 screed took one storey (288 vs firm 462); F-008 timber floor took flat areas only (303 vs 530); F-011 SF floor 71 vs 169: each well under 0.9 of the outline | guess (the bar; the cause is seen) | a job with real voids over 10% of a storey (atria, double-height halls) |
| Wall faces add up to the girth | within 5% (`FACE_GIRTH_TOL`) | F-008 render girth 42 m against a rendered-building perimeter of 48 to 58 m | guess | elevations that miss a face (courtyards, party walls) |
| Facing entry against its faces | 0.6 to 1.05 of faces x storey height (`FACING_RANGE`) | net of openings is below gross; flats with many windows reach about 0.7 | guess | a glazed facade under 0.6 |
| Roof covering against roof parts of its kind | under 0.9 x parts (slope for pitched, plan for flat): question | F-008 pitched roof given flat-roof areas; F-011 crown flat outside the flat roof node | guess | - |
| Every face has a facing; a storey's facings against girth x height | a face with no entry, an unread material (`material_read: false`) or a kept wall: question; a storey's facings under 0.7 x girth x height: question (`STOREY_FACING_MIN`) | F-008 d2 dropped about 40% of the facings: remainder and south faces given no entry (deep dive v13, 13 Dec) | guess (the bar) | a storey glazed over 30% |
| Roof parts against the code roof plan | one building: roof parts' plan under 0.85 or over 1.05 x the roof plan outline (RP-, `extract/roofplan.py`): question (`ROOF_PLAN_TOL`) | F-008 pitched roof taken as a 0.53 share of the floor (209.9 plan vs 185.8 read); the roof layer outline is 400.9 m2 | guess (the band: parapet walls and gutters between the parts) | a roof plan drawn without overhangs |
| Floor finishes and ceilings against the storey outline | a storey's floor finishes (3.2 finish, tile) or ceiling boards (3.3 board, whole) under 0.75 x its inside outline: question (`FINISH_COVER_MIN`) | F-008 d2 gave flats and the industrial unit only: about 165 m2 of communal floor and ceiling over 3 storeys missed (deep dive v13) | guess (walls inside and stair wells take about 10 to 20%) | a storey mostly shell or plant |
| Partitions, linings, skirting against the code wall runs | a storey's partitions under 0.6 x internal run x height, its largest lining layer under 0.6 x lining face x height, or its skirting outside 0.8 to 1.2 x the net skirting (`extract/wallruns.py`, WR-): question (`WALL_RUN_BANDS`) | F-008 v13 rung 2: partitions, linings and skirting unmeasured or a third of the firm's (deep dive v13); house v12 measures them from the runs | guess (the bands: doors and openings, runs that count a face twice) | a storey of open plan or glass partitions |
| Board under tiles | a storey's tiled wall area above its board: question (`BOARD_LAYERS`) | F-012 wall plaster dropped wet walls (board under tiles) | seen | - |
| Type question, measured (W1.59 C6; `measurement.validate.to_measure`) | an entry kept as a question for its type only (every question on it of kind type, or other with no missing-figure word; not usual, not counted in) is measured, type to confirm; a missing figure stays a question (rule 4) | F-007 deep dive: `heating.general_m2` (5.6.1) kept as a type question ("wet or electric not stated") was never measured though the frame had the ground floor inside outline | proven by construction (tech golden W1.59 C6) | a type question whose answer changes the quantity |
| Catch-all with key rows (W1.59 C6) | a listed catch-all (`.other`) holding schedule or legend rows: a code question (kind `catch_all`) and counted in `summary()` `no_result` | F-007: `5.8.other` with 10 key rows gave no result, no question, no problem | proven by construction (tech golden W1.59 C6) | - |

| Check sheets (house v14) | an entry's cited sheets (E70) shown as `checks`; the model measures again from each that gives a size (`check: true`, never added); a storey's check more than 10% off the measured total, or with nothing measured, is a code question (`CHECK_TOL`) | Florin 13 Dec: repeat views are cross-checks; the inventory cites them (E70) | guess (the 10%) | checks that differ only by rounding or by a part of the storey |
| Guess, then ask (house v14) | a figure the documents do not give is measured at a listed assumption (`guess: true`) and asked, not only asked: gable apex and stack faces, borders and edges (the room or roof part perimeter); below-DPC heights and trench, disposal and fill volumes only from printed figures (GL to DPC, the trench-fill top below GL, trench width and depth) cited in the guess's `refs`, else asked with no quantity, never a default depth (code withdraws one that cites no printed figure, `unprinted_depth_guesses`); never a member size, a count not drawn or a run never drawn | F-007 rung 5 (why-F-007-rung5, R10, R11, R14): the house asked where the firm measured, so the lines had no quantity; the draft flags each as assumed (rule 4). F-007 offline (13 Dec): the firm's below-DPC walls are about 0.48 m high against a 1.0 m default, and it has no trench volume line at all, so a default depth stood wrong | guess (the usual figures); below DPC seen, one job | the estimator's corrections on these guesses |

### House v8 hard check: no quantity off a blind sheet (P138, tech golden L2)

Unlike the questions above, this one fails the call: sent back with the error at most twice in the task's own session, then `ModelAnswerError` and that job's house stage fails (ADR 0064; before it: one retry, then `house.failed.json`).

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| A measured quantity whose sources are all blind sheets | unit m, m2 or m3, and every ref a sheet with no scale, no dimension, no chain and no figure in its rooms: a problem (`measurement.validate` `blind_sheets`). Counts (nr, item) and any quantity citing an assumption, spec, frame figure or ground beside the sheet pass | AGENTS.md rule 4. Tech golden T-L2: a number read off the garden room sketch (4.2 x 3.6, or 4200 x 3600) was kept. Before the change: 0 of about 5,000 quantities in the 16 v13 houses on the laptop (v13e d1/d2, v13f d1/d2) would fail, so no ledger run moves. A wider rule (every figure grounded, mm to m allowed) would have failed 5 to 25% of real quantities (derived and trig figures): not taken | proven by construction (L2); no real case seen | a sheet whose scale the transcript misses but which prints figures in its notes |

### House services counts against the scan (W1.55, ADR 0077; `extract/measurement/services.py`)

Four checks (W1.55: wet rooms, symbol kinds; W1.60: per node symbols, wet room sets between fittings). A doubt, not a failure: sent back in the svc call's fix turns (`run_task` `soft`), and one still there after the 2
fixes becomes a count question by code (`house8.services_questions`, `by: code-services`). Never refuses the house,
never adds a count (rule 4).

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Every wet room has its services counts | a room the room list names (room sizes `RS-` rooms and labels not sized; else the symbol counts' rooms, `external` left out) matching `WET_ROOM` (bath, shower, WC, toilet, lavatory, en suite, wet room, utility, kitchen) is named by a 5.1 or 5.6 count in nr (its room, or its basis) or by a question; two rooms of one name need two counts; checked only when the house counts (nr) in 5.1 or 5.6 | F-007 deep dive, 15 Dec: 4 wet rooms counted where the room list shows 5; firm 5.1.1, 5.1.2, 5.6.1 at 5 nr against our 4 (3 lines at 10 to 25%) | seen, one job (the words are a guess) | a kitchen or utility with no sanitary or heating drawn (asked, never counted); room names the words miss |
| A node's count against every legend kind mapped to it (W1.60 C1c) | per node: the counts of all its entries with legend items, on the `SYM-` sheets they cite, no fewer than the scan's symbols of every legend kind those entries map to there (`node_symbols_short`); fewer is a doubt naming both numbers ("symbols 10, house 4") | deep dive 15 Dec (5.8, numbers only): worktop doubles 11 + low level doubles 1 on the twin socket node; the symbols scan counted both, the house answered 1 | seen, one job | a scan that overcounts (a symbol read twice): the doubt asks, it never raises a count |
| Wet rooms agree between fitting nodes (W1.60 C3) | per building: a room (storey, room) a WC pan (`wc_nr`, `wc_wall_hung_nr`) or shower (`shower_tray_nr`, `level_shower_nr`, `wet_room_former_nr`) count names and no basin count names is a doubt on the basin entry, checked only where the house counts basins by room; a question on a basin entry (or on none) naming the room settles it (`room_sets_differ`) | deep dive 15 Dec (5.1, numbers only): 5 wet rooms; WC pans 5, a level shower in the GF WC, basins 4 from an FF tag tally: the GF WC had a pan and a shower and no basin | seen, one job | a WC drawn with no basin (cloakroom with a basin in the hall): asked, never counted |
| A legend entry's count against the symbols scan | an entry with legend items whose counts cite `SYM-<ref>`: total no more than the scan's totals of its own legend kinds on the cited sheets (matched by meaning, short name or printed symbol, word for word once normalised); its basis names no other legend kind of those sheets (`OTHER_KIND_MIN` 4 letters); an entry whose legend matches no kind is left alone | F-007 deep dive, 15 Dec: 5.8.3 switches 37 against the firm's 29 (other switch kinds counted in), 8 against 4, an `other` 2 against 1 | seen, one job | a scan that undercounts (E15: 9 of 20 exact at 150 dpi, 14 of 20 at 300): the doubt then asks, it never lowers a count |

## Model calls in small pieces (P144; `extract/keyset.py` v2, `extract/house8.py` v15; E90)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Calls at once | a stage's calls all start together in threads; the limit for the run and the rate-limit wait are `extract/slots.py`'s (`BT_CALL_SLOTS`, 30, 60, 120, 240 s), not this split's own | E90: L3 runs 2 jobs x 10 calls at once with no rate-limit answer; F-011 has about 40 inventory calls. One limit for every process (coordinator review of P144, 13 Dec) | guess | rate-limit answers seen in a run's log |
| Inventory pages per call | every drawing page, whole, in one call per group part; a job past 250,000 characters of pages in the fewest shares that fit (`PAGE_BUDGET`) | E90: one page a call (16 groups) dropped test 2 named exact on 3 of 3 jobs (types and strip-out need the other pages) | seen, 3 jobs | a job whose shares lose cross-page items |
| Inventory parts by NRM group | four calls: 0 and 1; 2.1 to 2.6; 2.7 to 4; the rest, each told only its groups of the dictionary (`GROUP_PARTS`) | E90: one inventory call is output-bound (L3: one call 98 s for 20 entries); a quarter of the groups writes about a quarter of the answer | seen | an item two parts both place (a double count `conflicts` does not catch) |
| One-building guess | the page calls start with `B1` and `site`; the buildings call finding more buildings runs them again, told them (`GUESS`) | E90: the buildings call (25 s) need not wait in front of the rest on a one-building job | proven by construction (tests) | none |
| General twin dropped | a general entry with no rows goes when a listed typed entry of its element, unit, faces and layer shares a building, after `typewords` | E90 L3 first pair: plan sheets gave `ext_wall.general_m2` and `ext_window.unstated_m2` beside the typed entries the section and schedule gave; a roof insulation layer (`roof_cover.insulation_unstated`) was dropped as a twin of the covering until layer joined the rule | seen, one drawing | a real job where a general entry stood for a second, untyped thing |

## Draft v13 checks (stage 4, `extract/keyed.py`; ADR 0057)

Code, not the model. Evidence: the v13 deep dive on F-008 (13 Dec, laptop note).

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Assumed basis flagged (rule 4) | a line whose house quantity rests on an assumption anywhere in its chain (quantity and cited frame figures): a cited assumption id, an inline marker such as `(a1)` cited or not, or text saying assumed, typical or taken as, carries the `assumed` flag and the assumption in words; type status `assumed`, never `confirmed`. Otherwise the key check fails | F-008 d2: 47 of 91 measured lines rested on an assumption, none flagged, 40 said confirmed (trench 600 x 1000, strip 300). Rung 2: F-012 frame rows wrote "(a1)" uncited; the check saw 0 unflagged (house 1: 20 lines flagged, 45 after) | seen | none: rule 4 |
| Lost group refuses the house | an NRM group with 3 or more listed measured entries and no house answer, neither a quantity nor a question: the house is refused (`extract/measurement` `validate_house`, `LOST_GROUP_MIN`), kept as `house.failed.json`, no `house.json` (W1.36, ADR 0068 step 1; it was the draft's exit 3 before any writer call). A group answered all with questions is not lost: the house is written, the draft names the group in `key_check.groups_asked` | F-008 house 1: no quantity in 1.1 (21 entries), 2.1, 2.7, 3.1. House 2: only 5.3, 8.3, 8.6 unmeasured, 1 or 2 entries each, all asked. Rung 6 (E91, 13 Dec): 4 of 8 houses refused for groups answered all with questions, "not dimensioned" (F-007 d1 2.7, d2 8.7, F-012 d1 and d2 8.2); questions are answers (rule 4), so 14 Dec the guard counts only entries with no answer | guess | a broken call that answers a whole group with the same empty question; then compare the questions with the drawings in the deep dive. No override: a lost group also leaves entries with no result, which the house refuses anyway (`--allow-lost` gone, W1.36) |

## Inventory, cheap tests and judge (W1.34; [method](method.md))

The short-circuit bar, the wrong-job control bar and the generic-node rule are in the inventory and node judge
table above. These rows add the rest of the 13 Dec method.

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Named exact (test 2) | a firm line counts only if its NRM group is yielded by the job's sheet kinds and its node words are on such a sheet | the first drawing-sourced tag was circular, 100% by definition (13 Dec 08:53) | seen | the drawings-only tag replacing it |
| Same-unit gate | a dictionary merge must keep test 2's same-unit score at or above the pre-merge exact score on every job | dictionary 2.4 failed on F-011 (-8, windows nr vs m2), rolled back (E62); passed on all 6 after the openings rule (E65) | seen (6 jobs) | - |
| NRM unit wins | a node carries NRM 1's unit; the firm's other unit goes to `also` or the unit gap | Florin, 13 Dec 09:22; 57 of 185 test 1 misses were unit twins | seen | - |
| Full rung only when flat | a full rung runs only when one-fix loops no longer move test 1 or test 2 | rungs 1 to 4 ran before the inventory was ready: worse or level (night 12-13 Dec) | seen | - |
| Headline: drawings-only (ADR 0060, `evals/drawn.py`; ADR 0073, `evals/drawn_set.py`) | quantity and money right over the drawings-only golden set only (firm lines of class drawn or implied, ADR 0079: drawn = a page names or draws it, implied = a page shows something that plainly needs it, not shown = no sign on any page; the rest removed, logged with the class, approved by Florin); no full score (ADR 0073, Florin 15 Dec); every scorer refuses another golden folder; tag by a model reading only the job's scan (`drawn_tag.v2`), 3 votes, no majority is implied; a find check (second prompt, wider pages) turns any not-shown it finds into implied; a new tag prompt passes the synthetic bench first (`evals.drawn_bench`) | Florin, 13 Dec 12:14; classes Florin 15 Dec. E81: F-007 deep dive's not-drawn list 12 of 13 agree; the check moved 17 of 196 not-drawn lines; 30 of 83 measured not-drawn lines are right in some draft (some are tag misses, P146). Bench 15 Dec (34 synthetic lines): v1 removed 3 of 11 implied lines, v2 none, both removed 9 of 9 not shown | seen (6 jobs, one firm) | a hand check of the not-drawn lines that drafts find (P146); the second firm |
| Score bands (ADR 0074, `judge_flow.band_of`) | per firm line, |ours / firm - 1| of its group totals in his unit: <=10%, 10-25%, 25-50%, >50%; an edge (exactly 10, 25, 50%) in the lower band (1e-9 slack); ours in the group but not in his unit: unit mismatch; nothing of ours, no group or a generic node: not found. Cumulative within 10, 25, 50%; within 25% is the old quantity right | Florin, 15 Dec: one 25% number is not enough, quantities are never exact; report by band with numbers, no word labels. Within 25% reproduces the old `qty_right` exactly (`tests/test_bands.py`) | sure (Florin) | - |
| Target and verdict band (ADR 0075, `ledger.TARGET`, `qty_compare.VERDICT_BAND`) | 85% of drawings-only firm lines and 85% of his money within 10%, means across the work jobs; aim 100%. The compare verdict is McNemar within 10%; within 25% and 50% printed beside it | Florin, 15 Dec: "within 10%, we should be 100%. To be fair." Replaces 60% (12 Dec) | sure (Florin) | Florin |
| Storey join | firm line with no storey may join our storey lines; a view only | +2 lines over rungs 2 and 3, not significant (E50, E51); ADR 0059 proposed | seen | Florin accepts ADR 0059 |

## Parking lot priorities (`tools/gates.py` `parking_problem`, `tools/parking.py`; ADR 0069)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Priority per open row | `ship`, `next` or `later`; dropped rows move to the Dropped section | 135 open rows, none ranked, rows never picked up (Florin, 14 Dec) | seen | - |
| Ship cap | at most 10 `ship` rows (`SHIP_CAP`); one in means one done or moved down | Florin's ask, 14 Dec 2026 | guess (no data on how many a session clears) | Florin raises or lowers it |
| Transition | a commit's lot is judged only if it or its first parent's has the Priority column (`parking_judged`) | ca06b7b (claude/ddd-measurement, older than W1.37) added an old-format row; its merge was refused for ever (W1.40) | seen | - |
| Stale sweep | `later` rows unchanged in git for 4 weeks are drop candidates, weekly | Florin's ask, 14 Dec 2026 | guess | sweeps that keep most candidates: a longer window |

## Push and CI range (`tools/gates.py` `not_on_main`, `main_merge`; [loop](loop.md), ADR 0011)

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Main has passed (W1.43) | the push gate and CI judge only commits not on `origin/main` (off `main`); a branch's merge of `main` passes when each gate file it changes equals that file in a parent on `origin/main` | 14 Dec 2026: 808c399 and 762e979, on `main` through gated PRs #11 and #12, refused every branch that merged `main` (gate file off a gates branch) | seen | a way to write `main` other than the gated PR merge |

## Push review (`tools/review.py`; [loop](loop.md))

| Rule | Value | Why (evidence) | Sure | What would change it |
|---|---|---|---|---|
| Only review (W1.48, ADR 0072) | the push gate's review is the only Claude review; no GitHub review job | 14 Dec: the GitHub review's token (another account) ran out of weekly credit, so its check failed and every merge was refused; it repeated the push gate's rubrics and model | proven | a review no session can touch is needed again (P17 forgery seen) |
| Merge record (W1.48, ADR 0072) | a PR merges only when its head holds `reviews/<review tree>.json` with verdict `ship` (or `skipped`: no model run, only the work plan or parking lot changed) for that tree; `unreviewed` refused | the merge gate lost the `review` check; CI's `gates.py ci` lets `unreviewed` through on gates branches; `skipped` as CI takes it | proven | - |
| Max turns (W1.39) | 16 turns per reviewer call (was 6); the prompt says so and asks for the verdict by turn 14; each record part logs `turns` | 14 Dec: W1.36 got "unavailable" (`error_max_turns`) on 4 of 6 push tries. 20 sonnet calls on 10 of this branch's past commit ranges (1 to 28 files, cap lifted): turns 3 to 10, median 5.5, 7 of 20 over 6. 16 is 1.6 times the most seen; each call took 3 to 15 s, so the 240 s time limit stays the cap | seen (20 calls, one day) | a record part with `turns` above 12, or an `error_max_turns` at 16 |

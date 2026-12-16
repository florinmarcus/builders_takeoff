# Extract: the house route (ADR 0028, ADR 0030)

> Where am I: [map](../README.md) → [method](method.md) → **this page**.

Reads every page of a job once, builds one model of the building, and drafts the take-off from it, measured to
NRM 1. Runs on the laptop with `claude -p`; quantities are computed in code, never by the model. Parking lot P108,
P109.

```mermaid
flowchart LR
    pdf[("job PDFs<br/>laptop")] --> pages["1 pages<br/>PyMuPDF: list,<br/>renders, text layer"]
    pages --> scrap["2 scrapbook<br/>one entry per page:<br/>kind, title, take-off?"]
    scrap --> tr["3 transcribe<br/>drawing pages marked<br/>take-off yes or maybe"]
    scrap --> specs["4 specs<br/>written documents<br/>to work items"]
    tr --> sym["5 symbols<br/>services sheets:<br/>counts from the legend"]
    tr --> rs["5b room sizes<br/>plan sheets: Claude traces<br/>walled rooms, code measures"]
    tr --> fp["5c outlines<br/>plan sheets with CAD layers:<br/>footprint and girth by code"]
    tr --> wr["5d wall runs<br/>plan CAD lines: internal walls,<br/>linings, room perimeters, skirting"]
    tr & specs & sym & rs & fp & wr --> house["6 house<br/>storeys, build-ups,<br/>elements, quantities<br/>(latest revision only;<br/>facts + printed notes)"]
    cards[("NRM 1 rule cards")] --> draft
    house & specs --> draft["7 draft v5<br/>4 writers by NRM 1 group<br/>qty = expression over q:id"]
    vocab[("house vocabulary +<br/>quantity map (W1.34)")] -.-> house & draft
    draft --> rev["8 review<br/>adds lines for unused<br/>quantities and specs"]
    rev --> csv[("takeoff.csv<br/>section = NRM 1 code")]
    house -.-> q[("questions for<br/>the designer")]
```

## Steps

| Step | Module | Writes (in OUT) | Notes |
|---|---|---|---|
| 1 pages | `extract/pages.py` | `pages.json`, renders, `words.json` | ADR 0029 (PyMuPDF; install with `uv sync --group extract`); renders 4 pages at once in processes (`RENDER_WORKERS`; threads gain nothing, PyMuPDF holds the GIL) |
| 2 scrapbook | `extract/scrapbook.py` | `scrapbook.json` | `takeoff`: yes, maybe or no per page; 4 batches sent at once (`BATCH_WORKERS`, `--workers`) |
| 3 transcribe | `extract/transcribe.py` | `transcripts/<ref>.md` | one call per drawing page, Read tool on the renders; 12 sessions at once (`TRANSCRIBE_JOBS`, route.py); an empty answer is asked once more; a page that times out is written with `error: true` and logged, the job goes on |
| 4 specs | `extract/specs.py` | `specs.json` | work items with kind (work, provisional sum, by others ...) ; then (W1.45, E58) every other page of a spec document (a file named spec, work sections, scope of works, employer's requirements, preliminaries) the scrapbook marked "no": `extract/keyset_specs.py --digest-only`, same prompt, items appended to `specs.json` with an `added` record (test 1 counts those pages as read). Run by `route.py` under the same step name, and before the inventory by the rung recipe (`research/rung6/step.py`) and the tech golden L3 runner; no such page (or all already added): no step, no model call, `specs.json` unchanged. Tech golden: `tests/test_tech_golden_l2_specs.py` |
| 5 symbols | `extract/symbols.py`; sheets picked by `extract/symbol_sheets.py` (W1.91) | `symbols/<ref>.json`; `symbol_sheets.json` (picked sheets, why, storeys; problems) | M&E counts per room from the sheet's legend, on tiles at 300 dpi (`pages/<ref>/sym300/`, E15). Sheets: every transcribed drawing whose title or summary names services in any common form, or whose transcript holds a services key; no limit; a storey with rooms and no services sheet naming it is a problem in route.log and on the live page, never silent |
| 5b room sizes | `extract/roomsize.py` | `roomsizes/<ref>.json`, crops | ADR 0044, W1.34: plan sheets whose scale bar agrees with the stated scale; room labels from the text layer; open-plan names (living, kitchen, hall, landing ...) are questions; one Opus call per 10 crops (1 m grid, printed numbers hidden) traces each outline; code snaps corners to the sheet's lines, measures area and perimeter, and keeps a size only if its own name is inside, no other room's is, and it is 8 m2 or more; 4 to 8 m2 wet rooms are kept as rough (about 15%), other 4 to 8 m2 rooms are kept as presumed with a question, under 4 m2 is a question (rules register). The house uses a size only where nothing is printed (basis `scaled`, cite RS-<ref>). Code also sums each sheet (RS-<ref>-SUM: sized area and perimeter, of which presumed, room labels, rooms not sized) so the house measures a storey whole and asks about the rooms not sized. Tested first on two CAD jobs (W1.33 brief, items 5 to 9) |
| 5c outlines | `extract/footprint.py` | `footprints/<ref>.json` | W1.34: the same floor plans as 5b, when they carry CAD layers; the layer reader (`layermeaning.py`, one cached call a sheet) names the wall and opening layers; `outline.py` measures the outer face: footprint (m2, gross) and girth (m, gross). No layers, no scale or a jagged shape is a question. The house uses them to measure each storey whole (cite OL-<ref>, basis `vector`) |
| 5d wall runs | `extract/wallruns.py` | `wallruns/<ref>.json`, `wallruns.json` | W1.34, E49, no model: the same plans as 5b; layers grouped by fixed words (structure, board, opening; insulation, hatch, furniture ... skipped); walls as parallel line pairs (centre line, thickness class, internal or external), pairs side by side one wall; lining face run from the board layers (each face once); rooms by flood between walls, boards and windows with door ways closed, perimeter per room; skirting = perimeters less door widths from the schedule rows (`schedules.py`). Services copies (M&E titles) are not measured; one sheet per storey (GA first); a sheet with no CAD layers, no scale or no structure layer is a question; a room over 60 m2 is a doubt; `--look DIR` draws runs and rooms per sheet. `for_house` gives WR-<ref> (basis `vector`, scaled: confirm). A sheet with no CAD layers goes to `extract/wallpic.py` (house v14): wall faces paired on the plan picture, kept by what is drawn between them (crossed or one-way hatch, board lines), a pair over two walls left out, runs grouped per plan title, internal, external or separating (a cavity wall inside the outline), each kind with the plan key's rows (a row's words run on to a next line joined; a Comments cell no row; a fill two rows share flagged `ambiguous`, the plan's doubt: the house asks, W1.60); tech golden L2 case T-L2-W (`tests/tech_golden/l2/`) plants each trap; one WR-<ref>:<storey> per plan (basis `picture`), used only for a storey with no CAD runs. The house cites that key whole (W1.101: grounding takes a whole ground key before it splits a ref at ':'; a bare WR-<ref> becomes the quantity's storey key, `house8.storey_wall_refs`; else the send-back names the valid keys). The house reads `wallruns.json` (WR-) |
| 6 house | `extract/house.py` | `house.json` | 3 parallel calls (envelope and structure, interiors, services and external), each with every sheet's facts trimmed in code of what the house does not use (tile positions, empty fields, revision tables, notes and specs repeated across sheets; P120); `--split`: 4 calls, each with only its sheets (kind from the scrapbook, trade from the title), measured worse on the work set, not the default; code evaluates expressions; keeps the latest revision per drawing number; each sheet's facts carry its printed notes and labels (house v4: a change note such as "side extension" or "to be removed and infilled" is work); an assumption's value grounds the figures it holds |
| 5' inventory | `extract/keyset.py` | `keyset/<prompt>-<dictionary>/keyset.json` (frozen) | ADR 0057 stage 2 ([2-keyset](dictionary/stages/2-keyset.md)): prompt `keyset.v2.md` by default (split calls, ADR 0063); `keyset.v1.md` one call; `keyset.v3.md` (W1.47, opt-in by `--prompt extract/prompts/keyset.v3.md` until a rung says it is better): v2 plus finishes on every storey with rooms and internal walls by hatch per storey; `keyset.v4.md` (W1.49, opt-in the same way): v3 plus one entry per finish type and layer (screed, floor finish, skirting m, wall finish, tiling, ceiling finish) and one per services type (5.1, 5.5, 5.6, 5.8; nr), the unspecified finish node only when no page names a finish, as a type question. Each prompt writes its own folder. A rebuild resolves double counts (twins) before its check, as `build` does (W1.69) |
| 6' house v8 | `extract/house8.py` | `house8/<inventory run>-house.v8/house.json`, `changelog.json`; refused: `test1.refused.json` | ADR 0057 stage 3, ADR 0058: **first, inventory before house (W1.44): test 1 (`extract.fillcheck.gate`) on the inventory before any model call; a miss not named in `--accept-test1 ACCEPT.json` (`{reason, misses}`, each miss word for word), or no test 1 result (no `pages.json`), refuses the inventory: exit 4, `test1.refused.json`, an older `house.json` removed; accepted misses kept in `_meta.test1`, a clean inventory's house unchanged byte for byte. Only the CLI gates: `build()` is the library the tests call, and `--resettle` rechecks a house already built;** reads a frozen `keyset.json` (hash checked) and measures only its listed entries; a frame (v15: 3 calls at once, plan / faces / roof, joined by code; v14: one call) then 4 entry calls at once (v15; v14: 3), every NRM group routed to one named call (`route_of`: 9 and 13 items go with svc; an unknown group raises); every model call through `extract/llm.py` and `extract/slots.py` (ADR 0063); code checks (each call's answer: `extract/measurement` `validate_results`, grounding, blind sheets; a failed answer fixed in its own session, at most 2, then the stage fails: ADR 0064; W1.55, ADR 0077: the services counts against the scan, wet rooms and symbol kinds, `extract/measurement/services.py`; W1.60: per node the symbols of every legend kind mapped to it, and wet rooms agree between WC, shower and basin counts; are doubts: fix turns, then a count question by code, never a failure; W1.92, ADR 0087: every legend item an entry holds is named by a SYM- count or a question, a doubt in the fix turns and, still left, a house problem that refuses the house; W1.102: a room the house counts a sanitary room set in (an en-suite) gets a count, naming the room, of each fitting the set plainly holds and the key set lists (WC pan, basin, basin tap, shower or bath; implied, ADR 0079), a question alone does not settle it; W1.100, K35: a legend item whose words carry the whole name of another listed entry's node (`services.held_elsewhere`: the USB socket item in the twin socket entry, a USB socket entry listed) (W1.111, K47: only a node name of 2+ words, in the item's element family, carrying more of the item's words than the own node: a strip light is never the strip foundation's) is never asked for there and is not its kind; a count there naming it is a doubt, then a house problem (every entry of the key set is passed to the svc call's check); W1.93, `extract/measurement/walls.py`, NRM 1 2.7.1: a storey's internal wall metres (area / storey height) under 0.8 x the wall runs' internal run of every thickness class, or an external wall area citing a WR- run, sends the call back once naming each class left out (class, metres, storey); wall runs over 25% under (room perimeters - inside girth) / 2 is a code question naming the storey; W1.108, K45, `extract/measurement/coverage.py`: downpipes citing fewer RWP tags than the fullest sheet shows, a masonry door schedule row no lintel entry cites, a lowest floor dig at an assumed depth while the sheets print the floor build-up, each sent back once naming the tags, rows or printed layers, then a code question `house8.coverage_questions`, never a number; W1.116, K50 (check F): an external works run or area (fence, boundary wall, paving, tarmac, kerb; m, m2) asked or assumed while a proposed site plan view prints a Dimensions line or chain naming its item, sent back once quoting them with their dimension ids (`house.dimension_lines` reads the transcript's Dimensions section; `trim` keeps it out of the prompt), then a code question kind `dimension`; printed figures only, never scaled off the drawing, never a number by code; W1.134, K61 (check G): a valley or abutment a roof plan sheet specifies (spec items) that no roof edge quantity cites and no flashing quantity names ("asked" does not count), sent back once naming the items, then a code question kind `roof_edge`; W1.113, K48: per storey the internal door sets (`int_door.*_none`, `*_fdNN`) equal the door schedule's internal rows within 0, for all doors, each fire rating and pairs (`coverage.door_rows_differ`), and per SYM- sheet a legend kind's counts equal its symbols there, a sheet no count cites short by all of them (`services.node_symbols_by_sheet`): sent back once, then a code question; a legend entry's rows give no expect_count (`validate.schedule_count`: no 'the schedule N' count question, none shown to the model); W1.120, K52 (P210): `house8.load_keyset` fills, in memory, the legend items of an entry holding its services legend as rows (schedule kind me_legend, `rows.json` beside the key set; `services.legend_from_rows`: one item per kind, a kind printed in each sheet's legend once, the row's tag its symbol unless one character or a word of its text), so every symbols check reads F-012 as it reads F-007; the symbols checks compare counts in nr only, a basis counts another legend kind only with a number within two words of its name, an item none of the cited sheets draws is not asked for, a sheet key's digit words name it run together ('1G2W'), and a node's counts take in the counts of another entry its basis names by id ('in e338'); W1.107, K44, `extract/measurement/finishes.py`: per storey each wall finish coat layer (W1.123, K55: board, finish, plaster, paint each on its own; was the base family summed) under 0.8 (W1.123; was 0.6) x the code lining faces x height (A), the ceiling board family or ceiling paint outside 0.9 to 1.15 x the printed room areas of the storey's plan sheet (x the pitched roof's slope / plan on the top storey) or paint more than 5% off board (B), W1.139 (K62): a printed room joins its vector room (WR-) by the label's first word and the printed area its words carry, the traced area within 15% (a guess; `finishes.join_printed`), so F and R find its perimeter by the printed name; rooms of one name join each by area, which one a quantity means is never guessed; W1.128 (K58) R: a room a finish or skirting entry (m, m2) lists that no quantity names while code sized it (RS-, WR- room) or its area is printed, sent back once naming that size (`finishes.room_list_findings`), then a code question naming it; the W1.73 room-size question asks only entries measured by room (m, m2), a one-room entry with an untagged quantity covers its room, a lift or void is never asked; W1.123 (K55) G: a printed wet room (WC, en-suite, shower, bath; with an area) no moisture-resistant ceiling quantity of its storey names, when one is listed (`printed_room_areas` keeps the wet rooms, `wet`); W1.127 (K57) G walls: the same rooms in the moisture-resistant wall board (the wet area board node, or a special board extra over used as one), and its quantities in them at least 0.7 x 4 x sqrt(printed area) x the storey's lowest height (`wet_wall_findings`); a wall finish of a room code sized (RS- or WR- room) measured on an assumed size (F): the int call sent back once, then a code question (settle, kind `wall_runs` for A, `finishes` for B and F), never a refusal; the house keeps `room_areas` and `room_grounds` for settle; the communal check on the top storey under a pitched roof compares with the printed room areas, not the outline; W1.121, K53, `extract/measurement/roof.py`: a roof layer entry (2.3, m2, faces roof: insulation, VCL, underlay, battens, tiles, slate, single ply, membrane; lead and structure not) that cites frame roof parts outside 0.9 to 1.1 x their areas (pitched: slope, plan / cos pitch; flat: plan), or a VCL measured on some parts but not on a part the roof insulation cites (B): sent back once in the call that made it, then a code question (settle, kind `roof_layer`), never a number (code multiplying the parts, ADR 0089, is not approved); flashings are not checked (no abutment length); W1.122, K54: a roof plan whose roof lines do not close is measured on its external wall line (RP- `outline` wall_line, `roofplan.WALL_LINE_NOTE`: not the roof's edge, the overhang lies outside it; the old note said "add no overhang"), and the roof frame call is sent back once (soft doubts, `roof.frame_findings`) when the parts over it (a part adding its area and the parts it cites) come to under 1.02 x its area (C) or one of them is a flat part on a guessed assumption (D: a crown no figure prints), then a code question kind `roof_frame`; the gutter, fascia and eaves runs with the verges under 0.95 x the wall line's length (E): sent back in the entries call, then kind `roof_edge`; the older roof plan check (all parts 0.85 to 1.05 x RP) skips a wall-line plan; a storey height under 1.5 m (`house8.low_heights`: F-012 r2 took sf as the wall plate level less the floors below, 0.018 m) is sent back once in the plan frame call, then a code question kind `frame`; W1.114, K49, `extract/measurement/carry.py`, after the calls and before settle (`--resettle` too, idempotent): an entry asked as an overlap or double count with a measured layer of its own build-up (one NRM element, one `faces` mark, both layered m2: board, finish, skim, paint) is sent back once in the int call, then takes that sibling's quantities (the largest; refs and basis kept, its own layer; `was_asked` on the result; log in `_meta.carried`); a companion count short of its counted parents on a storey (a tray per shower valve unless a wet room former or level shower is counted in the room, a screen per tray (I13), a cold point per water fitting (I10), a waste point per fitting but the WC) is sent back once in the svc call naming the parents per storey, then a code question (kind `implied_count`); W1.120, K52: a companion listed in the building on other storeys only (F-007: the screen on gf, the 4 trays on ff) is sent back to ask, naming the storey and rooms, then the same code question; the inventory's rule `implies` adds the companion on the parents' storeys no entry holds (`keyset_implies._missing`); code never writes the count (rule 4)) and code questions; house v14+: a below-DPC or trench volume resting on a guess with no printed figure is withdrawn and asked (`house8.unprinted_depth_guesses`; W1.109: an entry left with no quantity is a question result carrying the code question's text, never a refused house); then the house's one validator, `extract/measurement` `validate_house` (every house rule, the lost group too; W1.93: internal walls still short of the wall runs, an internal run on an external wall; ADR 0068 step 1, W1.36): a house with problems is refused, kept as `house.failed.json`, no `house.json` (`house8.save`, `HouseRefused`, exit 2; `--resettle` reruns every rule, the sheet rules with the scan folder, and never promotes a refused house); `extract/query.py` joins inventory and house (the function lives in the public `takeoff.quantities`, ADR 0062). In `route.py` since W1.50. Prompt: `house.v15.md` (default, `house8.PROMPT`); `house.v16.md` (W1.62, opt-in with `--prompt`): the entries part says a roof part's `{FRn}` is its plan area and a slope quantity is written as a number; better on the prompt bench (env within 10%: 99/124 to 124/124, 2 runs; [prompt bench](prompt-bench.md)), not the default until a rung (P201) |
| 5d roof plan | `extract/roofplan.py` | `roofplans/<ref>.json` | each roof plan's outline from its CAD roof layers (RP-), code only bar a cached layer read; the house's roof parts add up to it |
| 7 draft | `extract/draft.py` | `draft.json`, `RUN/F-xxx/plain/takeoff.csv` | NRM 1 cards per writer; no firm style (ADR 0030). W1.34: when the house has the fixed vocabulary (house v6, `--prompt extract/prompts/house.v6.md`; v5 = vocabulary v1), finishes and internal walls are measured in code (`extract/measures.py`) and the writer (draft v9) cites measures; see [measures](measures.md). ADR 0052: `takeoff.csv` adds `line_id`, `measures` (cells with values), `layer` after the 4 old columns |
| 8 review | `extract/draft.py --review` | lines marked `review: true` | only adds work nothing covers |
| 7 draft v13 | `extract/draft.py --prompt extract/prompts/draft.v13.md --keyset --house` | `OUT/draft13/draft.json`, `RUN/F-xxx/plain/takeoff.csv` (+ entry, building, storey, room, type status, flags) | ADR 0057: one code line per inventory entry at its node's `line_at` from house v8; writer words, joins, questions only; no review; trusts `house.json` (only a valid house is written, W1.36), records all-question groups in `key_check.groups_asked` (the house's rule, `extract/measurement/groups.py`) ([4-draft](dictionary/stages/4-draft.md)) |
| 8 review file | `extract/review_file.py` | `OUT/review/review.v1.json` | W1.42, ADR 0070: draft v13 to the estimator's review file, plain code; passes the review file's check or is not written; no-quantity lines and quantities with no page are questions ([review file](review-file.md#from-a-house-route-draft-w142-adr-0070)). In `route.py` since W1.50 |
| probe | `extract/vectors.py` | prints json | P121: a sheet's CAD lines per layer to its printed scale; each board face counts once; no printed scale is a question; not in the route yet |
| outline | `extract/outline.py` | prints json | P121 step 6: a storey's outer wall girth (gross) and footprint from its wall and opening lines; gaps up to 2.5 m closed; courtyards not in the girth |
| meaning | `extract/layermeaning.py` | `layers.<sha12>.json`, `layers.png` | P121 step 5: each CAD layer of a sheet given one kind (board, wall, hatch, opening ...) by one model read of a list and a picture per layer; cached |
| check | `extract/layercheck.py` | `layercheck.json`, `overlay.png` | P121 check B: board layer in red over wall layers in grey, one model look: full, partial or unsure; for a layer that check A (`vectors.gap`, vector and house over 20% apart) flags |
| ruler | `extract/ruler.py` | prints json | ADR 0044, W1.34, being built test first: `scale_check` (stated scale against the printed bar, within 2%; no agreement is a question) and `wall_span` (span between the wall faces either side of a room from the sheet's wall-pen lines). Not in the route yet. Tests on real golden sheets, opt-in: `pytest -m golden` (`tests/fixtures/ruler/`, numbers only; drawings found by sha256 under `BT_DRAWINGS` or `~/bt-extract`) |
| all | `extract/route.py`, `extract/route_stops.py` | `route.log`, `progress.json`, `review/review.v1.json`; stopped: `route.stopped.json` | the scan (1 to 5c), then the house route: 5' inventory, test 1, 6' house v8, 7 draft v13, 8 review file (W1.50, [the route end to end](#the-route-end-to-end-w150)); skips steps already done, fixed page choices; `progress.json` (`extract/progress.py`) says which step runs and how many sheets are done; `--older`: the older tail (6 house, 7 draft v5, 8 review pass) for `evals.live` and the grill (P173) |

House exit codes (`python -m extract.house8`): 0 house written; 2 house refused (`house.failed.json`, W1.36);
3 a model answer still wrong after its fixes (ADR 0064); 4 inventory refused by test 1 (`test1.refused.json`, W1.44).

Test 1 (`extract/fillcheck.py`, [method](method.md#test-1-drawings-completeness-fillcheck-sheet-map-sheet-roles))
reads the scan outputs only. W1.46 added two checks: each storey a proposed floor plan shows with rooms (storey from
the plan's title, rooms from its transcript's `rooms`) needs a floor (3.2), wall (3.1) and ceiling (3.3) finish entry
or question, miss `storey <s>: no <floor|wall|ceiling> finish`; each 5.x group whose words a proposed drawing prints
(a title, a label, a note, a schedule row) needs an entry or question in that group, miss
`services <g>: '<word>' on <page>, no entry or question in group <g>`.

W1.59 (four losses from the golden deep dive, each a tech golden case in `tests/test_tech_golden_w159.py`):
test 1 names a legend kind on a node a legend entry holds for another kind, not stated shared (C1; the inventory
states the share by joining the item to that entry's legend); a foundation plan with no 1.1.1 run entry (m) and a
lean-to with no abutment flashing (2.3.2 m) (C7). The legend match keeps an item's kind noun (light, socket, switch)
on its family's nodes (C1). The rebuild rule `floorsplit` splits an unnamed floor finish per storey into wet rooms
and the rest (C13); W1.73: a screed no longer stops it, and the rule `roomfinish` gives every storey drawn with
rooms its floor, wall and ceiling finish and skirting, wet rooms and the rest, type to confirm, plus a painted
skirting's decoration (`tests/test_tech_golden_w173.py`). W1.128 (K58): a lift, shaft, void, riser, duct or aperture is no finish room (`keyset_rules.room_kind` 'none'): never in a room list. W1.80 (K24): a sheet that draws several storeys gives each storey from its view titles, each
room from the view it sits in (`fillcheck.storey_rooms`); a room in no storey view is a question naming the sheet
(`tests/test_tech_golden_w180.py`). W1.95 (K33): the rule `roomtype` (run at the end of `roomfinish`, or alone)
moves a room from the unnamed entry to the typed node a room finishes schedule row, tag, note or section line names,
and gives an unnamed upper floor the joist or deck a line names; no type printed, the unnamed entry stays
(`tests/test_tech_golden_w195.py`). W1.97 (K32): the rebuild rule `implies` adds what a listed item plainly
needs and no page names (a site wall's footing, a buried pipe's trench, a gas supply's points), from the table
`implies.v2.json` beside the dictionary (W1.130: v2 = v1 plus I17 wall tiles in wet rooms, only where a tile finish is drawn or specified (`needs`), else one question per building; I18 heating controls with a heating system; K59, `tests/test_tech_golden_w1130.py`; v1 kept as released), type to confirm with a question naming the parent, only where nothing holds
it (`extract/keyset_implies.py`, `tests/test_tech_golden_w197.py`); the companion cites its parents' sheets (type, locator, page, row and legend pages; W1.110, K46, `tests/test_tech_golden_w1110.py`). W1.105: rows I13 to I16 (a shower tray its screen, a bath's frame or
panel its bath, a wet room's boarded ceilings and walls their moisture-resistant board; K41, K42); a door schedule
row saying "french door" is a pair (K43); the inventory's twins are the dictionary's `twin_of` marks, not a list in
`keyset.py` (K40; `tests/test_tech_golden_w1105.py`). W1.125 (K56): when the companion node itself already has an entry in the building (on other storeys only, W1.120), that entry is widened to the wanted storeys (id, type and sources kept; `widened` names the row, parents, storeys and the parents' sheets; an `other` question asks to confirm it there), never a second entry the inventory check refuses as one node twice in a building (F-007 e76 screen gf + ff, `tests/test_tech_golden_w1125.py`). The house measures an entry kept as a question for its type only, type to confirm
(`measurement.validate.to_measure`); a catch-all holding key rows is a code question and counts in `summary()`
`no_result` (C6).

W1.64 (F-002 deep dive, ADR 0082, cases in `tests/test_tech_golden_w164.py`): test 1 asks for the unit an item is
measured in. Printed by unit (`PRINTED`): dpc, cavity tray, closer, coping (2.5.1 m), flashing, apron, soaker
(2.3.2 m), toothing, chase, tie into existing (7.1.1 m), screed (3.2.1 m2) need an entry or question on a node of that
element and unit, miss `printed <el> <unit>: '<word>' on <page>, ...`. Implied: a glazed roof with walls listed needs
an abutment flashing; new external walls on an altered building need a junction entry; each storey drawn with rooms a
skirting (`skirting: storey <s> drawn with rooms, ...`); a painted skirting its decoration. W1.67: the junction only
when a proposed sheet prints the joint (`junction_shown`); a text-only page the scan classed as no drawing
(`document_page`) is skipped, not "not read" (`tests/test_tech_golden_w167.py`). Draft (`keyed.room_kinds`):
an unnamed finish entry whose house quantities name wet and dry rooms is two lines and a total row.

W1.75 (causes K5a, K5c, K5e; ADR 0084): catching is not repair. **The inventory fix turn** (`extract/keyset_fix.py`,
prompt `keyset_fix.v1.md`) runs after the freeze, before the house gate, opt-in (`route.py --fix-turn`). Test 1 gives
the misses it can cite pages for as `fixable` (rule, NRM element, unit, the nodes that may hold it, pages, word):
a foundation plan's run (1.1.1 m), an abutment flashing (2.3.2 m), each printed item by unit, a joint to an existing
wall (7.1.1 m). A printed window sill, cill or window board now needs a 2.6.1 node in m (K5e; "sill height" or
"sill level" is no sill). ONE model call gets only those misses, their nodes and the cited pages' transcripts, and
answers per miss: an entry (node, unit, pages, evidence words), a question, or not on the drawings. Plain code
judges each: an entry's evidence words must be printed on the page it cites and name the item (`NAMES`, per
element), its node must be in the miss's list, a storey or building it names must exist, and one it leaves out is filled only where the job leaves one choice (one building; a flashing at roof; a foundation at ground floor with no lower ground floor; all on a one-storey job), else refused, no quantity; else refused and the miss stays. A label on the page's
text confirms the type (plan_label); a note only leaves type and place to confirm (N4). A question is a usual-item
entry (outcome question). Then the key set's own rules (`general_to_confirm`, conflicts, counts, `check_keyset`),
a refreeze as the next version (change log row `fix_turn`), test 1 again; `fix_turn.json` in the inventory folder
keeps every answer. One turn per inventory. What remains goes to the house gate as before (exit 4 or an accept file).

Double counts (`keyset.conflicts`, rules register): a wall layer that may line other walls is never counted in the
partition's board (W1.98, `on_other_walls`: a dry-lining on block walls stays listed); the `conflicts` rebuild lists
again a drop the rule no longer makes (`release_conflicts`). One item on twin nodes (`keyset.twins`): every pair the
dictionary marks `twin_of` (W1.105, `twin_pairs`; W1.108 marks the fascia on roof_cover and roof_struct), both listed in one
building: the twin becomes a question counted in the kept entry, before the house. Contract: [2-keyset.md](dictionary/stages/2-keyset.md).

```mermaid
flowchart LR
    ks[("frozen keyset.json")] --> t1{"test 1"} -- "fixable misses" --> call["ONE call<br/>keyset_fix.v1"]
    call --> code{"code: evidence on the page,<br/>names the item, node allowed"}
    code -- "entry / question" --> rf[("refrozen, version + 1")]
    code -- "refused / not on drawings" --> t1b
    rf --> t1b{"test 1 again"} --> gate["house gate (W1.44)"]
```

Cases: `tests/test_tech_golden_w175.py` (stub answers, no live call); bench: `evals/bench_keyset_fix.py`
([prompt bench](prompt-bench.md#the-fix-turn-unit-w175-evalsbench_keyset_fixpy)).

W1.81 (real F-007 inventories, causes K25, K26, cases in `tests/test_tech_golden_w181.py`): test 1 checks a key by
its shape, not by the inventory's type. A schedule typed `not_takeoff` whose rows each have a symbol and an item
column, with items that map to services nodes (`hidden_keys`; lines, routes and notes left out), is a miss
`key <s> on <page> typed not_takeoff but holds N take-off items` (NRM 5.8). The skirting check needs the skirting in m
(3.2.1): a decoration entry (m2) alone no longer holds a storey, and a plan with rooms and no storey in its title
("Proposed Plan") needs one too (`skirting: plan <ref> drawn with rooms, ...`).
W1.83 (K28): an item of such a key counts only when no listed or question entry holds it: on its own node, or
holding its row or legend line; a catch-all holds nothing. W1.84: another node of the same NRM item (x.y.z) holds
nothing (a single socket is no twin socket, 5.8.2; a pendant point no downlight, 5.8.3). An
elevation's key whose items other entries hold is no miss. K27: `legend_lumps` never counts an entry in itself.

Tests that open drawings through pymupdf (the extract group) carry the marker `extract` and are deselected by
default, like `golden` and `live`: run them on the laptop with `uv sync --group extract` and `pytest -m extract`.

## The route end to end (W1.50)

`python -m extract.route JOB_PDF_DIR --out OUT --run RUN --job F-0xx [--keyset-prompt FILE] [--accept-test1 FILE] [--fix-turn]`
runs the scan and then the house route, to the estimator's review file. Fail early (Florin): a stage that refuses
stops the run there, and its reasons become questions; nothing is accepted silently.

```mermaid
flowchart LR
    scan["scan<br/>pages ... outlines"] --> ks["inventory<br/>extract.keyset"]
    ks -- "not frozen" --> s5["stop 5<br/>its problems"]
    ks -. "--fix-turn (W1.75)" .-> fx["fix turn<br/>extract.keyset_fix"] -.-> t1
    ks --> t1{"test 1<br/>plain code"}
    t1 -- "a miss not accepted" --> s4["stop 4<br/>each miss a question"]
    t1 --> h["house v8<br/>extract.house8"]
    h -- "refused" --> s2["stop 2<br/>each problem a question"]
    h --> d["draft v13<br/>extract.draft"]
    d -- "key check fails" --> s6["stop 6"]
    d --> r["review file<br/>extract.review_file"]
    r -- "refused" --> s7["stop 7"]
    r --> f[("OUT/review/review.v1.json")]
    s5 & s4 & s2 & s6 & s7 --> q[("OUT/route.stopped.json<br/>trace.jsonl: state stopped, questions")]
```

| Stage | Runs | Writes (in OUT) | Skipped when | Stops with |
|---|---|---|---|---|
| inventory | `extract.keyset OUT --job J --prompt P` (P: `--keyset-prompt`, default `extract.keyset`'s own) | `keyset/<prompt>-<dictionary>/keyset.json` | that file is there (frozen) | 5, the inventory's `problems.json` as questions; 3 on a model answer error |
| fix turn (W1.75, `--fix-turn` only) | `extract.keyset_fix OUT --job J --keyset KS` | the inventory refrozen as the next version, `fix_turn.json` | it already ran on this inventory, or test 1 has no fixable miss | never: a failed turn (exit 3, no JSON) is logged and test 1 decides, as before |
| test 1 | `house8.test1_gate` in the route's process, no model; `--accept-test1` passed on | `house8/<run>/test1.refused.json` when refused | never (plain code, cheap; a changed accept file counts) | 4, each unaccepted miss word for word as a question |
| house v8 | `extract.house8 OUT --keyset KS [--accept-test1 F]` | `house8/<run>/house.json`; refused: `house.failed.json` | `house.json` is there | 2, each `_meta.problems` line as a question; 3 a model answer still wrong |
| draft v13 | `extract.draft OUT --run RUN --job J --prompt draft.v13.md --keyset KS --house H` | `draft13/draft.json`, `RUN/J/plain/takeoff.csv` | the draft names this house's sha256 and its key check passed | 6, what the key check found |
| review file | `extract.review_file OUT --job J` | `review/review.v1.json` | it is there and newer than the draft | 7: it failed its check, or an older one is in the way (never overwritten) |

Exit codes of `extract.route`: 0 review file written; 1 a step failed (a scan step, or a crash); 2, 3, 4 as the house
(below); 5 inventory not frozen; 6 draft key check failed; 7 review file refused. A run that ends well removes an
older `route.stopped.json`. Each stage runs as its own process, as the scan's steps do (`route._run`), so a crash in
one leaves the files of the others; the tests run each stage's `main` in the test's process instead, on recorded
answers (`tests/test_route_end_to_end.py`).

What the customer sees (live page, ADR 0071): each stage's start and end in words ("Listing the work the drawings
show", "Review file ready: N lines to check"); on a stop, one event `{"state": "stopped", "questions": [...]}` at
the stage's station, and the same questions in `OUT/route.stopped.json`. The run does not wait for answers: the
person fixes the scan or writes an accept file (each miss named, with a reason) and runs again; every stage already
done is skipped. The page does not list the questions yet (P174).

Design check (code guidelines): 1. entry point (`route.py`) and its stop record (`route_stops.py`); no stage
changes. 2. New state `route.stopped.json` (`route.stopped.v1`), written only by `route_stops.stop`; each stage's
state keeps its own validator (the inventory's freeze, test 1, `validate_house`, the draft's key check, the review
file's check), and the route trusts their exit codes and files. 3. Rules: fail early at each refusal; a draft is
current only for the house it names by hash. 4. Names: `house_route`, `scan`, `older_tail`, `draft_is_current`,
`test1_questions`, `house_questions`. 5. One job each: `route.py` orders steps, `route_stops.py` words a stop.

## Page choices are rules

So every job in a baseline is treated the same: transcribe the drawing pages the scrapbook marks take-off "yes" or
"maybe"; count symbols on every one of those that is a services sheet. Nothing is hand-picked.

Services sheets (W1.91, `extract/symbol_sheets.py`, cause K29): the title or the scrapbook summary names services in
any common form (M&E, M+E, M & E, MEP, mechanical, electrical, services, lighting, power, small power, sockets, data,
AV, Wi-Fi, heating, plumbing, ventilation, fire alarm), or the sheet's transcript holds a services key (a table
titled legend, key or symbols with 2 or more rows naming services items). There is no limit: the old limit of 6 cut
services sheets silently (F-005: 39 candidates; F-011). One check, plain code: a storey whose proposed floor plan
draws rooms (`fillcheck.storey_rooms`) and that no picked sheet names (by title, summary or view titles), while the
job has services sheets, is a problem in `OUT/symbol_sheets.json`, route.log and the live page. It does not stop
the run.

```mermaid
flowchart LR
    sb["scrapbook entry<br/>(transcribed drawing)"] --> w{"title or summary<br/>names services?"}
    w -- yes --> pick["picked"]
    w -- no --> k{"transcript holds<br/>a services key?"}
    k -- yes --> pick
    pick --> st{"every storey with rooms<br/>named by a picked sheet?"}
    st -- no --> prob["problem: symbol_sheets.json,<br/>route.log, live page"]
```

## Gaps go to the human

The house step lists what the drawings do not say (a missing dimension, an unclear build-up) as questions in
`house.json`. They are the start of the questions the estimator answers after the draft (step 2, review file);
they are not shown yet (parking lot P109).

## How it is scored

See [evals: scores and the ledger](evals.md#scores-and-the-ledger-adr-0030-p109). The take-off goes to judge v2
against the job's ideal set; each run lands in `evals/scores.csv`.

```
python -m extract.route JOB_PDF_DIR --out OUT --run RUN --job F-0xx     # the whole route for one job, to review.v1.json
python -m extract.draft OUT --run RUN --job F-0xx --review              # redraft from a built house
```

## Running model calls (W1.34)

Calls are small, stateless and side by side: the split-calls ADR (that work's); this is the run plumbing. Numbers:
experiment E83.

### The rung runner (`extract/rung.py`)

```mermaid
flowchart LR
    plan[("PLAN.json<br/>tasks: cmd, needs, lock, log")] --> r["extract.rung<br/>a task starts when its needs are done<br/>and its lock is free; a failure skips what needs it"]
    r --> h1["house d1"] --> d1["draft d1"] --> j1["judge d1"]
    r --> h2["house d2"] --> d2["draft d2"] --> j2["judge d2"]
    j1 -. "lock memo:job<br/>one flow-memo.json (P153)" .-> j2
    r --> log[("rung-log.json<br/>start, end, exit")]
    r -. "--mock: recorded call times<br/>played, nothing run" .-> dry["dry run"]
```

`python -m extract.rung PLAN.json --out DIR [--limit 24] [--mock --scale S]`. `extract.route` logs each step's
seconds to `route.log` (P152).

### One call limit, and a wait on a rate limit (`extract/slots.py`)

```mermaid
flowchart LR
    c1["extract.llm"] & c2["extract.transcribe"] & c3["evals.judge"] --> run["slots.run(cmd, prompt)"]
    run --> slot{"a free slot of N?<br/>slot files, OS lock,<br/>across processes"}
    slot -- "no" --> slot
    slot -- "yes" --> call["claude -p"] --> lim{"error answer says<br/>rate limit or overloaded?"}
    lim -- "yes" --> back["let go of the slot,<br/>wait 30, 60, 120, 240 s"] --> slot
    lim -- "no" --> ans["the answer, as it came"]
```

`BT_CALL_SLOTS=N` (the runner sets it for its children) is the limit; unset, no limit, as before.

### The answer cache (`extract.llm.cached`), and kept transcripts

```mermaid
flowchart LR
    p["model + prompt"] --> k["sha256"] --> hit{"in the cache folder?"}
    hit -- "yes" --> same["stored text, cost, seconds<br/>same bytes out"]
    hit -- "no" --> ask["claude -p"] --> keep{"empty?"} -- "no" --> store[("cache/ab/abcd....json")]
    pg["transcribe --keep-same"] --> same2{"page hash, tiles, prompt hash,<br/>model unchanged, no error?"} -- "yes" --> kept["transcript kept"]
```

Opt-in (`--cache DIR` on `extract.draft`), never an environment variable, never for a rung's two runs (ADR 0036);
the judge's votes and the dictionary runs repeat prompts on purpose.

# Drawing reader: drawings in, BIM model out (W1.151, "Build a BIM model")

**What this page is for:** the detail of the drawing reader, stages 1 to 3 of
[the life cycle of one element](bim.md#the-life-cycle-of-one-element): find candidates, label them, measure them.
Stages 4 to 6 (the BIM model validator) are on [bim model](bim-model.md). Read [the route's entry page](bim.md) first.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/reader/`. Its text files are [UTF-8 on every machine](code-guidelines.md#4a-text-files).
> The drawing reader of the BIM-model route (ADR 0094); the old route was removed by ADR 0095.

**What runs today.** Three ways to run it, one set of finders and one BIM model validator:

| Way | What it reads | Where it is described |
|---|---|---|
| `read_storey` (`bim/reader/offer.py`) | the outside walls of one storey: finders, resolver, measured, each offered with its source, 3 rounds | [firm-style sheet](#from-a-firm-style-sheet-into-the-bim-model-validator-w1161-part-b-increment-3) |
| the same with labels (`tools/expert_run.py`) | the drawing expert (the AI) labels every candidate first | [the drawing expert](#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie) |
| the rough rooms reading (`proto/w1232/`) | one floor: outside and inside walls, rooms, inside doors | [a whole job](bim-reader-job.md) |

**The first reader** (`read_walls`) reads black-filled walls on our own first test sheets and writes an IFC file itself. Only
its tests use it. This diagram shows its steps.

```mermaid
flowchart LR
    pdf["plan sheet PDF<br/>(vector)"] --> scale["1. the scale, proved<br/>bim.reader.job.scale_check"]
    pdf --> poche["2. black-filled shapes<br/>(cut walls, frames, bar)"]
    poche --> pieces["3. wall pieces<br/>min-area rectangle:<br/>midline, thickness"]
    scale --> pieces
    pieces --> join["4. join pieces of one path<br/>on one line (across openings)"]
    poche --> band["4b. band rule: a path's other<br/>shapes stretch the wall<br/>whose band holds them"]
    join --> band
    band --> bld["5. building: largest group<br/>within 1.5 m; drop < 0.5 m<br/>walls.building"]
    bld --> walls[("6. bim.reader.write.write_walls<br/>walls.json + walls.ifc")]
```

Code: `bim/reader/job/scale_check.py` (step 1; `bim/reader/scale.py` reads the printed scales; the fall of a roof or a ramp, "1:100FALLS", is none; its proof reads lengths written "10.5m" too, and looks as far as the drawing reaches, `bim/reader/job/extent.py`), `bim/reader/walls.py` (steps 2 to 5, `read_walls`), `bim/reader/write.py`
(step 6).

Reading a whole job (every floor plan, elevation, section and schedule; parts, heights, openings) is designed, not
built, but for the pieces [drawing reader, a whole job](bim-reader-job.md) lists as built, among them [windows and outside doors](reader-windows.md#outside-openings) from the plan and the schedule (W1.318). Its [level
finders](reader-heights.md#level-finders-as-built-w1230) read printed levels and vertical dimensions off one elevation
or section (W1.230); nothing uses them yet.

Code first at every level ([ADR 0094](../../decisions/0094-route-builds-a-bim-model.md), decisions 8 and 9):
code measures (geometry, scale, lengths, joins, sums, checks); the AI (Claude reading drawings) only labels: every wall candidate, and other
things when code cannot (wall or lining, door or window, legends, notes, tags, odd joins). Code proposes candidates with ids, the AI
labels them by id, code measures and checks; the AI never makes a number. The rough rooms reading departs from this, with
walls and piers the AI traces: [a known exception to principle 3, waiting for Florin](bim-reader-job.md#known-exception). A code rule that needs a third special case
goes to the AI instead.

Where the drawing reader sits in the top-down flow (job, page, drawing, BIM model):

| Level | ADR 0094 says | Built today |
|---|---|---|
| Job | code reads title blocks; the AI only for unclear or picture pages | nothing: one sheet is given |
| Page | code finds the drawing boxes and their scales | each plan's own scale among those printed, proved on its lines ([the rule](reader-scale.md#page-scale), W1.335); finding the boxes is not built: a box is given, or the page is one drawing. The scale step alone looks past a box drawn too tight, to [the drawing's own extent](reader-walls.md#drawings-extent) (W1.374) |
| Drawing | code pulls candidate shapes with ids; the AI labels them per crop | walls: four finders, the AI's labels; inside doors, windows, outside doors and room names, by the rough rooms reading |
| BIM model | code measures and adds through a checked API; every add refused with a reason when it fails | yes: every wall, room, inside door, window and outside door is offered to the BIM model validator ([bim model](bim-model.md)); no IFC file is written from it yet (P221) |

Picture pages (scans, no vectors) are read by the pixel finder
([vector pages and picture pages](#vector-pages-and-picture-pages-scans-image-pdfs-one-flow)).

Rules from ADR 0094 decision 10 (D1 to D18, Florin 17 Dec):
- **Refusals** carry the rule, the numbers, nearby ids and a hint; the drawing reader looks again, at most 3 rounds, then the
  wall is logged and marked unresolved and the run goes on (D9 to D11).
- **Traces:** one file per run, one line per step; firm drawings' traces stay in S3 (D11).
- **Sheets:** the generated sheets must look like the firm's drawings (line styles, hatching, text, dimensions),
  matched to the work-set survey (D3, D16, W1.162).
- **Stop rule:** if step 1 is not all within 10% on the generated drawings, stop and read the traces (D14).

## Vector pages and picture pages (scans, image PDFs): one flow

Florin, 22 Dec 2026: "When PDF are images, we have one implementation. When PDF are vector, other implementation,
then converge." That is this design. It is stated here, near the top, so nobody has to dig for it.

This shows the two ways into the drawing reader and the one place where they meet.

```mermaid
flowchart LR
    page["one PDF page"] --> d["Drawing: the page as every finder sees it<br/>vectors (lines, texts, scale) + pixels (its pictures)<br/>bim/reader/candidates.py"]
    d --> vf["vector finders read the lines<br/>HatchFinder, FillFinder, TwoLineFinder"]
    d --> pf["the pixel finder reads the pictures<br/>PixelFinder (W1.174)"]
    vf --> res["the resolver (core): merge, pair leaves,<br/>outer ring, rank by evidence"]
    pf --> res
    res --> ai["the drawing expert (the AI)<br/>labels every candidate (W1.172)"]
    ai --> m["code measures"] --> bim["add calls to the<br/>BIM model validator"]
```

- **No fork in the code.** Every finder runs on every page (`FINDERS` in `bim/reader/finders/__init__.py`). A page with
  no picture has blank pixels, so the pixel finder finds nothing; a picture page has few lines, so the vector finders
  find little. A page that is both (a picture with vector text on top) is read both ways.
- **They converge at the resolver.** From there on, a wall found from pixels and a wall found from lines are the same
  thing: same labels, same measuring, same adds.
- **Detail:** [picture pages: walls found from pixels](#picture-pages-walls-found-from-pixels-w1174). Which jobs hold
  picture pages: [drawing survey](drawing-survey.md) (floor plans are vector in 7 of the 8 work jobs of the first firm;
  picture pages on F-002, F-013 and F-005). Which pages a run reads: [testing.md, page kinds](testing.md#page-kinds).

What is built for the picture way in, and what is not (checked against the code and tests on 22 Dec 2026):

| Part | Built | Tested on | Not built or not tested |
|---|---|---|---|
| The page's pictures as pixels (`bim/reader/sheet_pixels.py`, `Drawing.pixels`) | yes | pictures made by code | |
| `PixelFinder` (`bim/reader/finders/pixels.py`), in `FINDERS`, runs on every page | yes | 12 tests on tiny pictures drawn by code (`tests/test_pixel_finder.py`): a wall, a corner, an opening, turned 45 degrees, clutter, and must-find-nothing cases | walls drawn in a picture as two thin lines with white between (P233) |
| Convergence: the same building printed as a picture gives the walls of the vector sheet | yes, for hatched and grey-filled walls | the Duplex ground floor printed by code to a picture, 8 cases (`tests/test_styles_duplex.py`); the hatch and fill styles printed both ways give the same walls (`tests/test_duplex_circle.py`) | the two-line style printed as a picture reads no walls: a strict expected failure in `tests/test_duplex_circle.py` (P233) |
| The reader that offers walls to the BIM model validator reads the pixels too (`bim/reader/offer.py`) | yes | generated firm-style sheets | |
| A picture page of a real job | **no**: the rooms route stops on it ([not supported](#not-supported)) | none: the real-plan run (`tools/real_run.py`, `page_kind`) reads perfect vector pages only and lists the rest as "left out" (F-002 picture; F-012 and F-013 mixed) | a real scan, a hand sketch, a photographed sheet: never run |
| Text inside a picture (scale, dimensions, levels, schedules): OCR | **no** | | the scale is read from the page's vector text only; a page with no text layer gives code no number to check |
| Elevations, sections and schedules that are pictures | **no** | | no finder for openings or levels on either way in |

Where the outside-wall prototype stands against this design:
[below](#where-the-outside-wall-prototype-w1206-to-w1220-stands-against-this-design).

<a id="not-supported"></a>
### Built, and not supported (W1.312)

What the picture way in cannot read stops the run, in the first step, before anything is measured and before any AI call: `NotSupported` in `bim/reader/not_supported.py`
([ADR 0136](../../decisions/0136-the-reader-stops-with-not-supported.md)). It says what, which file and page, why, and the parking row. It can only be raised with a name from the one list in
that file, `NOT_SUPPORTED`; a test holds that list equal to the "not supported" rows here. The last row is seen only after a floor is read, and there a person may overrule it: [the run](run.md#not-supported).

| The page | Built / not supported | Name in the code | Parking |
|---|---|---|---|
| walls drawn as lines, with words as text; colour fills, a logo, a stair or furniture may be pictures | built | | |
| the plan's walls are a picture | not supported | `walls in a picture` | P219 |
| the page is a scan or a picture | not supported | `page is a picture` | P219 |
| no words that code can read | not supported | `no readable words` | P271 |
| a floor with over a quarter as much in no room as in its rooms | not supported | `too much in no room` | P1466 |

```mermaid
flowchart TD
    box["the plan's box on the page"] --> twice["printed twice: its pictures only,<br/>and its drawn lines only"]
    twice --> marks["the marks in each: thinner than 10 paper mm,<br/>clearly darker than what is round them"]
    marks --> more{"more marks in<br/>the pictures?"}
    more -- "yes, and the page has<br/>drawn lines too" --> a["stops: the plan's<br/>walls are a picture"]
    more -- "yes, and it has<br/>no drawn line" --> b["stops: the page is<br/>a scan or a picture"]
    more -- no --> w{"any letter or digit<br/>as text on the page?"}
    w -- no --> c["stops: no words<br/>that code can read"]
    w -- yes --> go["the scale, then<br/>the finders"]
```

- **One rule says where the walls are: where the plan's marks are.** A wall is drawn the same way as the rest of its plan. A mark is a line, a hatch, a wall in solid grey. A floor colour is wide, so it is no mark,
  however much of the page it covers. The share of the page that is picture says nothing: one real plan has pictures over most of the house, all of them floor colours, a stair and a logo.
- **Clearly darker** means by a quarter of white, the pixel finder's own measure of ink (`pixel_ink`). 10 paper mm is 0.5 m at 1:50, thicker than a wall. No scale is needed: a scan prints none that code can read.
- **Who asks:** `bim/reader/floor/find.py` before the scale; `proto/w1272/house.py` for every storey before the list. A storey that is not supported means no list, with the same words, never a list that is short.
- **Limits.** Lettering counts as a mark only inside a picture. A title block in text over a plan lettered as outlines passes (P377). The first reader, its real-plan run and second sheets do not ask yet (P378);
  `page_kind` in `tools/real_run.py` goes by share and is the test tool's own. An AI asked to label cannot answer "not supported" yet (P376).

## Increment 1: the walls of one storey (16 Dec)

Input: the Duplex Level 1 sheet (stage 1 step 2a: A1, 1:100), printed by PyMuPDF in the test (Chromium is not in CI;
the sheet's style is written inline on every shape so both printers draw the same; checked: 46 vs 48 black shapes,
Chromium splits two, same 39 words).

Boundary (in the test): cut walls only, straight only; no curved walls, no dashed walls above the cut, no openings,
no rooms. Frame: metres on the sheet, origin its top-left corner, y down (sheet mm x scale / 1000); placing the plan
on a site origin is out of scope.

Reference key: each Level 1 wall IfcOpenShell cuts (17), its axis = the midline of its body seen from above (the
minimum-area rectangle of the outline), from end to end; thickness = that rectangle's short side. Not the IFC
`Axis` line: Revit puts it on the wall's core, 20 to 28 mm off the body's middle on the brick-on-block walls, and a
solid black wall on a plan does not show its core.

Pass marks (written before the code): count exact; each axis end within 20 mm; thickness within 10 mm; two runs
byte-identical (JSON and IFC).

Method (fixed before the first run):
1. The scale, proved on the page (`bim.reader.job.scale_check.drawing_scale`, [the rule](reader-scale.md#page-scale)).
2. Every black-filled path, split into its closed shapes.
3. Each shape: its minimum-area rectangle; a wall piece when the shape fills at least 80% of it and its thickness is
   60 to 600 mm.
4. One PDF path is one wall object: its pieces on one line (parallel within 1 degree, midlines within 10 mm, the same
   thickness within 10 mm) join across the openings between them, however wide; a square piece takes the line it
   sits on; pieces of one path on another line make another wall. (Changed before the drawing reader's first run, after
   reading the PDF: the first plan joined pieces across paths with a 6 m gap limit, but a corner square sits on two
   walls' lines, and the path says which wall it belongs to.) Increment 2 added: the path's other shapes, and any
   group of its pieces lying wholly inside a longer wall's band (within half its thickness and 10 mm of its line),
   stretch that wall: a mitred corner's triangle (fills half its rectangle), an 89 mm strip of wall between two tall
   windows (a piece pointing across the wall).
5. The building is the largest group of walls within 1.5 m of each other; walls away from it (the scale bar) are
   dropped, and so is a wall shorter than 0.5 m.
6. Write `walls.json` and `walls.ifc` (IfcWall with an Axis and a FootPrint; no height: a plan does not give one).
   Ids come from the wall's own numbers, so two runs give the same bytes.

Result (16 Dec, green): 17 of 17 walls read; every axis end and every thickness 0.0 mm off; two runs the same bytes;
the IFC file holds 17 IfcWall on storey "Level 1". Zero error is what the clean test should give: the sheet's poche
is IfcOpenShell's exact cut of each wall body, and the key is that body's outline seen from above, placed by our own
transform (two code paths). Tolerances are not exercised here; real sheets (stage 2) will test them.

Found on the way: the step 2a sheet filled every cut object black (windows, door frames: a 4.8 m frame read as a
wall); the sheet now fills cut walls only, as architects draw. Pieces of one wall are one PDF path on these sheets;
on real sheets walls of one type may share a path, so step 4 splits a path by line, and a risk stays: a corner
square on two lines goes to the path's own line.

## Increment 2: the walls of Level 2 (16 Dec)

Same marks. Red first: all 4 exterior walls 4.1 m short and 4 partitions 0.76 to 0.96 m off. Level 2's outside
walls meet in mitred corners (a triangle left at one end) and have 89 mm strips of wall between the tall windows;
neither was a wall piece of the right line. Fix: step 4's band rule. Green: 19 of 19 walls (17 held by Level 2 and
2 Level 1 partitions that pass through its cut), axis ends and thickness 0.0 mm off; Level 1 still 17 of 17, 0.0 mm;
two runs the same bytes on both.

## From a firm-style sheet into the BIM model validator (W1.161 part B, increment 3)

This shows the drawing reader on the firm-style sheet (1:50, hatched walls; [bim.md](bim.md)): code finds the
hatched wall shapes, makes one candidate per external wall (an id each), measures its faces, reads the dimension
chains, and offers each to the BIM model validator; a refusal sends it back to look again, at most 3 rounds.

```mermaid
flowchart LR
    pdf["sheet PDF"] --> vec["bim.reader.sheet_vectors<br/>straight lines (mm), widths,<br/>number texts, scale"]
    vec --> pieces["hatched shapes: a closed<br/>outline with 3+ lines at 45 or<br/>135 degrees inside"]
    pieces --> bands["one band per wall: pieces<br/>parallel, on the same two<br/>face lines (10 mm)"]
    bands --> ext["external: a face on the<br/>outer hull of all bands"]
    ext --> faces["faces: outer and inner face lines<br/>meet the next wall's: corners"]
    vec --> dims["dimension strings: number rows;<br/>a row of 2+ beside a row of 1<br/>farther out: chain + overall"]
    faces --> cand["candidates C1, C2 ...<br/>WallIn, basis scaled"]
    dims --> cand
    cand --> storey["open_storey: add_storey,<br/>floor level and height missing,<br/>one question (W1.207)"]
    storey --> loop["bim.reader.offer<br/>add_wall, up to 3 rounds,<br/>then unresolved + a question"]
    dims --> addd["add_dimensions"]
    loop --> close["close_storey"]
    loop & addd & close --> trace[("trace: one JSON line per step")]
```

Rules, fixed before the code (17 Dec):

| Rule | Value | Why |
|---|---|---|
| Lines | every straight line of the page, from `l`, `re` and `qu` path items, in paper mm (a curve is flattened into lines by the printer) | the PDF holds vectors |
| Scale | proved on the page (`bim.reader.job.scale_check.proved`, [the rule](reader-scale.md#page-scale)); none or unclear: the drawing stops, a question | rule 4: no guessed scale |
| The drawing stops | no scale ("no scale on the drawing"), no title ("no drawing title": never a made-up name), no hatched wall or none on the outer hull ("no external walls found"): one question for the storey, the trace written, nothing offered | rule 4; code guidelines: no silent defaults |
| Hatched shape | a closed 4-sided outline (a rectangle, corners square within 0.5 degrees) holding 3 or more lines at 45 or 135 degrees (within 2 degrees) whose ends lie inside it (within 0.1 paper mm) | walls are hatched, never filled ([drawing survey](drawing-survey.md)) |
| One wall | hatched shapes parallel (0.5 degrees) whose two long sides lie on the same two lines (within 10 mm): one wall from the first shape's start to the last's end | a wall is cut into pieces by its openings |
| External | a wall whose outer face lies on the convex hull of all walls' corners (within 10 mm) | a party wall sits inside |
| Corners | walls in order round the building; each outer face line meets the next wall's outer face line at the outer corner, each inner face line the next inner face line at the inner corner | the BIM model validator takes faces whose end midpoints are the centreline corners |
| Thickness range for a candidate | 50 to 1,000 mm (wider than the validator's 100 to 600, so the validator refuses with a reason, not the drawing reader) | refusals carry the reason |
| Dimension rows | number texts (whole numbers) on one line: horizontal by the same y, vertical (turned) by the same x, within 0.5 paper mm; a row of 2 or more beside a single number farther out, parallel, within 20 paper mm: chain and overall, in metres, basis `dimensioned` | tick-ended chains, 2 tiers |
| Printed length | the overall on a wall's outer side, less half the thickness of each wall it meets: the axis length the print gives; basis `calculated` (a printed number turned by code); none found: no printed length | check 3 compares the axis (bim-model.md, P222) |
| Look again | round 1: faces run to the corners, with the printed length. Round 2: refused for `printed-length`: the same faces, no printed length; refused for anything else: the faces as drawn (the hatched shapes' own ends, no corner extension), with the printed length. Round 3: the faces as drawn, no printed length. Still refused: unresolved, `ask("wall not resolved after 3 rounds", storey, ids)` | D9, D10: at most 3 rounds, then a question |
| Dimension string refused | the BIM model validator refuses it (check 7, or a bad number): `ask("dimension string refused", storey, ids)`, never dropped silently | a refusal becomes a question |
| Storey added (W1.207) | before the first candidate: `open_storey` adds the storey with its floor level and height `missing`, under `ask("storey height not read", storey, (storey,))`; source: the sheet's title, page 1 | a plan has no level marks; a wall on a storey not added is refused ([bim model](bim-model.md#storeys-and-wall-heights-w1207)); never a default height |
| Storey | after every candidate: `close_storey`; refused: `ask("external walls do not close", storey, ids)` | checks 1 and 5 |
| Source | drawing: the sheet's title text, page 1, how: "faces of the hatched wall shapes, scaled at 1:N; corners where face lines meet" | rule 4 |
| Trace | one JSON line per step: run, step (read, candidate, question, storey, offer, dimensions, close), candidate id, round, the input numbers, the answer (accepted id, or rule, message, numbers, hint), the outcome. Generated drawings only; firm drawings' traces stay in S3 | D11 |
| Frame | metres on the sheet, origin its top-left corner, y up (paper y down, flipped) | the BIM model validator's plan frame |

Tests, red first: `tests/test_reader_offer.py` (default suite: the look-again loop with made-up candidates:
accepted in round 1; refused 3 times then unresolved with a question; a refused close raises its question; every
step traced; and tiny PDFs drawn by code: no scale, no walls, walls that do not close, no title: each a question;
the real look-again rounds: a wrong printed dimension dropped in round 2, faces as drawn when corners do not meet,
round 3 with the faces as drawn and no printed length; a refused dimension string asks a question) and `tests/test_reader_firm_sheet.py` (marker `bim`: the Duplex Level 1 sheet read back: 4 external
candidates, all accepted in round 1, thickness 420 mm within 10 mm, storey closed, footprint 8.38 x 17.38 m within
1%, 4 dimension strings accepted, each wall's printed length used, two runs with the same trace).

Result (17 Dec, Duplex Level 1, generated sheet): 15 hatched shapes, 8 walls, 4 external; all 4 accepted in round 1;
thickness 417 mm (the sheet prints 417 at the corners); axis lengths 17.383, 8.383, 17.383, 8.383 m, each within 1% of
the printed length; 4 dimension strings accepted (overalls 8800, 8800, 17800, 17800); storey closed, footprint
145.72 m2; no questions; trace 14 lines, the same on a second run. Turning off the corner join turns 5 of the 9
tests red (walls do not close).

Code map: `bim/reader/sheet_vectors.py` (the PDF's lines, texts and scale), `bim/reader/wall_faces.py` (hatched
shapes, walls, external walls, faces, dimension strings), `bim/reader/offer.py` (the look-again loop, the trace,
`read_storey`).

## Real-plan run: the drawing reader on the 8 work-set ground floor plans (W1.168)

**The headline from now on** (Florin, 17 Dec): the drawing reader, unchanged, on each work-set job's proposed ground
floor plan. The Duplex sheet stays a unit test. Never the holdout (F-003, F-006, F-010).

This shows one re-run: the frozen counts and the job list in, one result per job out; firm files stay in S3.

```mermaid
flowchart LR
    counts[("frozen counts (git)<br/>evals/real_plans.json<br/>F-id, page, external walls")] --> run["tools/real_run.py"]
    jobs[("job list (S3)<br/>F-id: PDF key, page")] --> run
    run --> page["the chosen page<br/>as a one-page PDF<br/>(outside git)"] --> reader["bim.reader.offer.read_storey<br/>as it is"]
    reader --> res["per job: found, accepted,<br/>after look-again, refused,<br/>unresolved, questions, why"]
    res --> s3[("S3 real-run-w1.168/<br/>traces, results")]
    res --> table["numbers only:<br/>the table below"]
```

**Counting rule, fixed before any count (17 Dec):** on the proposed ground floor plan, an external wall is one
straight run of the building's outer wall between two corners of its outer outline. An opening (door, window) does
not split a run. A change of direction at any angle starts a new run; so does a step in the outer face of 100 mm or
more (a nib, a recess). Each straight facet of a bay is a run; a curved wall is one run. A wall shared with a
neighbour on the outline (a party wall) counts. An attached garage or annex on the same plan counts when its walls
are on the outer outline. Internal walls, garden walls, fences and walls drawn dashed (existing to be removed, above)
do not count. The count is by eye, once, before the run, and never changed after a run.

| Measure (per job) | Meaning |
|---|---|
| external walls on plan | the frozen count |
| found | candidates the drawing reader made (external walls it offered) |
| accepted | accepted in round 1 |
| accepted after look-again | accepted in round 2 or 3 |
| refused | candidates refused in round 1 |
| unresolved | refused 3 times, or no other way to look: a question |
| questions | questions raised, with their causes |
| why | the questions' causes, a refused close's rule, or the crash's error class |

Re-run: `python tools/real_run.py --jobs s3://.../real-run-w1.168/jobs.json --counts evals/real_plans.json --out
<dir outside git> --upload s3://.../real-run-w1.168/<date>/` (AWS CLI logged in; the tool refuses the holdout and
writes only under `takeoff/bt-cloud/real-run-`). Tested on tiny generated PDFs (`tests/test_real_run.py`).

### First run (17 Dec 2026, the drawing reader as it was; counts frozen before)

| job | on plan | found | accepted | after look-again | refused | unresolved | questions | closed | why |
|---|---|---|---|---|---|---|---|---|---|
| F-002 | 18 | 0 | 0 | 0 | 0 | 0 | 1 | no | no external walls found (0 hatched shapes: walls in solid grey) |
| F-005 | 16 | 3 | 1 | 0 | 2 | 2 | 3 | no | refused: crossing 3, bad geometry 2, thickness 1; dimensions refused; walls do not close |
| F-007 | 12 | 3 | 1 | 1 | 2 | 1 | 3 | no | leaves of a cavity wall (97-102 mm) refused for thickness; 23 of 25 dimension strings refused |
| F-008 | 14 | 4 | 0 | 0 | 4 | 4 | 2 | no | leaves 100 mm and one 701 mm, all refused for thickness |
| F-009 | 20 | 0 | 0 | 0 | 0 | 0 | 1 | no | no external walls found (walls as two heavy lines, no hatch) |
| F-011 | 8 | 2 | 1 | 1 | 1 | 0 | 2 | no | 400 mm wall accepted; a 102 mm leaf accepted after look-again; walls do not close |
| F-012 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | no | no external walls found (1 hatched shape: hatch not inside one closed outline) |
| F-013 | 20 | 0 | 0 | 0 | 0 | 0 | 1 | no | no scale (text drawn as outlines, no text layer); plan at 45 degrees |

Across the 8: 118 walls on plan, 12 found, 3 accepted in round 1 and 2 after looking again, 0 storeys closed, no
crash. The causes, in order of walls lost: wall styles the drawing reader cannot see (P226), cavity walls read
leaf by leaf (P227), dimension rows paired wrongly (P229), no text layer (P228). Traces and per-job results: S3
`takeoff/bt-cloud/real-run-w1.168/2026-12-17/`.


## Design for variation: finders and the resolver (W1.170)

**Purpose:** find walls in any drawing style without a branch per style. Built: the finders, the resolver's bands, clashes, outer
ring and walk, the labels. Not built: marker finders, leaf pairing in the resolver, the repair table ([code map](#code-map)). Up:
[bim.md, variation stage by stage](bim.md#variation-stage-by-stage) (stage 4). History:
[ADR 0099](../../decisions/0099-design-for-variation.md).

### Interface

This shows the walls stage's parts: finders give candidates; marker finders give not-a-wall marks; the resolver
reads them all with the printed spans; the drawing expert (the AI) labels every candidate from a closed set (W1.172).

```mermaid
classDiagram
    direction LR
    class Drawing {
        vectors: lines, outlines, fills (paper mm, ids)
        scale: checked; main_angle
        style: StyleProfile
        spans: PrintedSpan list
        pixels: PagePixels (W1.174)
    }
    class PagePixels {
        the page's pictures only, grey,
        rendered by code; dpi
        blank on a page with no picture
    }
    class StyleProfile {
        data per sheet
        fill colours, weight bands
        hatch angles, layer names
    }
    class WallFinder {
        <<interface>>
        id
        find(Drawing) WallCandidate list
    }
    class HatchFinder
    class FillFinder
    class TwoLineFinder
    class LayeredFinder
    class PixelFinder
    class MarkerFinder {
        door swings, furniture blocks,
        grid lines, section marks
        find(Drawing) Marker list
    }
    class WallCandidate {
        id, finder
        kind: leaf, whole, unknown
        face_a, face_b: paper mm
        primitives: vector ids used
        style: text for the trace only
    }
    class PrintedSpan {
        value: metres
        span: a line, sheet metres
    }
    class Labeller {
        <<interface>>
        label(candidate ids, crop) Label list
    }
    class Label {
        <<enumeration>>
        external
        internal
        not_a_wall
        legend_entry
    }
    class Resolver {
        resolve(candidates, markers, spans) ResolvedWall list
    }
    class ResolvedWall {
        faces (sheet metres), leaves
        evidence counts
        printed length or none
    }
    WallFinder <|.. HatchFinder
    WallFinder <|.. FillFinder
    WallFinder <|.. TwoLineFinder
    WallFinder <|.. LayeredFinder
    WallFinder <|.. PixelFinder
    Drawing --> StyleProfile
    Drawing --> PagePixels
    WallFinder ..> Drawing : reads
    WallFinder ..> WallCandidate : gives
    Resolver ..> WallCandidate : reads all
    Resolver ..> PrintedSpan
    Resolver ..> Labeller : every candidate (W1.172)
    Labeller ..> Label
    Resolver ..> ResolvedWall : gives
    ResolvedWall ..> WallIn : to_wall_in()
```

- A finder reads its thresholds from the style profile and the rules register, never from numbers built into it.
- The resolver never reads `style`; it is there for the trace. It reads `kind`, the faces and `primitives`.
- The labeller (the AI; from W1.172 the drawing expert, on every candidate, [below](#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie)) gets ids and images and answers labels from the closed set; code checks each label against
  the geometry (an "external" wall must touch the outer ring). It never returns a coordinate or a number.

### Runtime flow

This shows the resolver, pure code from all candidates to the walls it offers. Since W1.172 the drawing expert labels
every candidate ([below](#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie)); a tie
is settled by its labels, else it is a question; every loser is traced with its reason.

```mermaid
flowchart TD
    all["every finder runs"] --> m["to sheet metres<br/>(scale, main angle)"]
    m --> merge["merge: same two faces (10 mm, 0.5 deg),<br/>or built from the same lines"]
    merge --> pair["pair leaves (rules below);<br/>an unpaired leaf is offered as itself + a question"]
    pair --> grp["largest group of walls<br/>(drops the scale bar, a key plan)"]
    grp --> ring["outer ring of the union of all wall bands<br/>(never the convex hull)"]
    ring --> ext["external: bands on the ring,<br/>in the order the ring is walked"]
    ext --> clash{"candidates that overlap<br/>but disagree?"}
    clash -- "no" --> corners
    clash -- "yes" --> rank["rank by counts, in order:<br/>(a) finders agreeing, a marker against it counts -1<br/>(b) a printed span matches (1%)<br/>(c) lies on the outer ring"]
    rank --> tie{"tie?"}
    tie -- "no" --> corners["faces to the corners"]
    tie -- "yes" --> lab["the drawing expert's labels<br/>(every candidate, W1.172; code checks each)"]
    lab -- "settled" --> corners
    lab -- "not settled" --> q["a question, grouped, with the ids"]
    rank -. "every loser + its reason" .-> trace[("trace")]
    corners --> offer["to_wall_in() -> BIM model validator"]
    offer -- "refused" --> rep["repair table (data):<br/>the refusal's rule -> one repair"]
    rep -- "up to 3 rounds" --> offer
```

### Rules and tolerances (first values, set before any finder; each goes into the rules register)

| Rule | Value |
|---|---|
| merge | two candidates with the same two faces (within 10 mm and 0.5 degrees), or built from the same vector ids, are one; their evidence adds up |
| leaf | a candidate of kind `leaf`, or `unknown` 75 to 215 mm thick (UK inner leaves 100, 150, 190, 215 mm) |
| leaf pairing | two parallel leaves, a gap of 40 to 160 mm, overlapping along at least 80% of the shorter leaf; the gap empty or holding insulation only (no other candidate in it); the whole build-up 600 mm or less. Runs on the output of every finder (hatch, fill, two lines, layered) |
| unpaired leaf | offered as itself, with a question ("leaf with no partner") |
| largest group | walls within 1.5 m of each other; the largest group is the building |
| outer ring | the outline of the union of all wall bands of the group; a band is external when one face lies on it (10 mm); external walls are ordered by walking it |
| ranking | counts in a fixed order: (a) finders agreeing, a not-a-wall marker against it counts minus one; (b) a printed span matching the wall's length within 1%; (c) on the outer ring. No weights, no score. A tie is settled by the drawing expert's labels (W1.172), else it is a question |
| losers | every candidate that loses is traced, with the step and the reason |

Repair table (data, not chosen by the round number; at most 3 rounds, then unresolved and a question):

| Refused for | Repair |
|---|---|
| `thickness` | try leaf pairing with its neighbour; else the other face pair the finders saw |
| `printed-length` | drop the printed length, raise a question ("printed length disagrees") |
| `no-crossing` | trim both walls at their shared corner |
| `faces-parallel` | the faces of the next-ranked candidate on the same band |
| `walls-close` (close) | the next-ranked candidate along the gap |
| anything else | no repair: a question |

### Build order, ranked by the real-plan run's causes

Expected numbers are estimates, written before any build, to be checked by the real-plan run after each row
(today: found 12 of 118, accepted 5, storeys closed 0 of 8, dimension strings refused 30 of 34).

| Row | What | Answers (first run, 17 Dec) | Expected after the row (estimate) |
|---|---|---|---|
| 1 | the outer ring; `FillFinder` and `TwoLineFinder`; the style profile | F-002, F-009, most of F-005: no walls seen (P226); the convex hull fails an L-shaped plan | found about 35-50; accepted about 10-15; storeys closed 0-1 |
| 2 | leaf pairing, with `LayeredFinder` | F-007, F-008, F-011: leaves refused for thickness (P227) | found about 50-70; accepted about 20-30; storeys closed 2-3 of 8 |
| 3 | dimension marks before scale; printed spans to the resolver | 30 of 34 dimension strings refused (P229) | dimension strings refused under 10 |
| 4 | scale voting and the main angle | F-013: no text layer, at 45 degrees (P228) | F-013 found above 0 |

### Row 1 as built (W1.171)

This shows row 1: three finders behind one interface, each reading the sheet's style profile and the tolerances
file; the resolver turns their candidates into wall bands, keeps the largest group, finds the outer ring and walks it.

```mermaid
flowchart LR
    vec["sheet vectors<br/>lines, outlines + fill"] --> prof["style_profile()<br/>weight bands, fills,<br/>hatch angles"]
    tol[("tolerances.json<br/>(data)")] --> f
    prof --> f["finders, all run:<br/>HatchFinder, FillFinder,<br/>TwoLineFinder"]
    vec --> f
    f --> c["WallCandidate list<br/>(paper mm)"] --> r["resolver: bands, clashes,<br/>largest group, outer ring, walk"]
    r --> o["candidates to offer<br/>(today's look-again loop)"]
```

| Part | Rule (values in `bim/reader/tolerances.json`) |
|---|---|
| style profile | per sheet, from its vectors: stroke widths in bands (widths within 15% are one band) with their total length; fill colours of closed outlines with their total area; the angles of short thin lines (hatch). The wall line weights are the bands holding lines of wall length (at least `min_wall_m` at the sheet's scale), the lightest band left out: a sheet drawn in one weight shows none, and a heavy border is one more weight whose lines find no partner |
| HatchFinder | today's rule: a closed 4-sided outline holding 3 or more lines at the profile's hatch angles (2 degrees) whose ends lie inside it; kind `unknown` |
| FillFinder | every closed outline whose fill is not white: each pair of its own opposite edges, parallel (0.5 degrees), `thickness_m` apart at the sheet's scale, overlapping along at least half the shorter and at least as far as apart (less `same_line_m`: a square corner piece counts), with the point midway between them inside the outline; one candidate per rectangle; kind `unknown` |
| TwoLineFinder | lines of the wall weight bands (not outlines), at least the least thickness long (a corner piece's sides count): each line with its nearest parallel line on either side, `thickness_m` apart, overlapping along at least half the shorter, the two mutual nearest; the faces are the overlap; kind `unknown` |
| bands (merge) | candidates whose two face lines agree (0.5 degrees, 10 mm) are one band; its extent is the union; its evidence is the set of finders. A near-square candidate (long / short under 1.5) joins every band it fits, in either direction: a corner piece belongs to both walls, so each wall's band runs to the corner and a band spans its openings |
| clashes | two bands whose rectangles overlap (more than 0.01 m2) clash; ranked by (a) the number of finders, (b) a printed overall matching its outer face within 1%, (c) a face on the outer ring; the first difference decides; a tie: both dropped, a question "wall candidates disagree" with their ids; every loser is traced with its reason |
| largest group | bands within 1.5 m of each other are one group; the group with the most wall length is the building |
| outer ring | the bands drawn, 30 mm wider each side, on a grid of 50 mm cells over the group's box plus 1 m; cells reached from the box's edge without crossing a band are outside; a band is external when at least 60% of points 60 mm beyond one face are outside: that face is its outer face; when both faces are (an open building), the face farther from the middle of all bands |
| walk | start at the external band with the lowest y, then the lowest x; at its end, the external band whose rectangle lies within 50 mm of that end, not the one just left; on until back at the start, or no band touches (then the walk stops: the rest are offered with their faces as drawn) |

### Second real-plan run (17 Dec 2026, after row 1; counts frozen; stopped by the stop rule)

| job | on plan | found | accepted | refused (thickness) | closed | at least invented / missed |
|---|---|---|---|---|---|---|
| F-002 | 18 | 2 | 2 | 0 | no | 16 missed |
| F-005 | 16 | 73 | 34 | 39 | no | 57 invented |
| F-007 | 12 | 10 | 7 | 3 | no | 2 missed |
| F-008 | 14 | 115 | 48 | 67 | no | 101 invented |
| F-009 | 20 | 96 | 51 | 44 (+1 crossing) | no | 76 invented |
| F-011 | 8 | 202 | 70 | 132 | no | 194 invented |
| F-012 | 10 | 161 | 77 | 83 (+1 crossing) | no | 151 invented |
| F-013 | 20 | 0 | 0 | 0 | no | 20 missed (no scale) |

Against the first run (found 12, accepted 5, closed 0 of 8): found 659, accepted 289, closed 0 of 8. Most found
walls are invented: found is above the frozen count on 5 of 8 plans (F-005, F-008, F-009, F-011, F-012) and below it on 3 (F-002, F-007, F-013). Every miss here is found-wrong (invented or
missed); with counts only, measured-wrong cannot be split out on real plans. Cause: on real sheets the lightest
weight band is a hairline (0 mm), so "every band but the lightest" keeps almost every line, and TwoLineFinder pairs
hundreds of non-wall lines (F-011: 1,417 pairs); the ring then floods between them. The wall-weight rule already
had two changes in this step; a third is the stop rule's "third special case": stopped, not tuned (P232).

### The drawing expert labels every candidate (W1.172; replaces "a labeller only on a tie")

**Why:** the wall-weight rule needed a third special case, so by the switch rule the judgement goes to the AI. The AI
recognises; code measures. The second real-plan run made 659 candidates on 8 plans with 118 walls: code proposes
well, it cannot tell a wall from a pair of lines.

This shows one job: code proposes and draws, the drawing expert (the AI) labels, code checks, a fresh checker
re-labels a sample and the doubtful ones, code measures only the walls labelled outside.

```mermaid
flowchart TD
    cand["code: the candidates on the outer ring,<br/>ids C1, C2 ... (today's finders + resolver)"] --> tiles["code: overlapping tiles, two images each<br/>left: the page as printed, untouched<br/>right: the same, candidates as thin<br/>coloured numbered lines"]
    tiles --> exp["the drawing expert (the AI), one per job,<br/>memory for the whole job: per id<br/>outside wall / inside wall / not a wall;<br/>missed here: tile ids"]
    exp --> chk{"code checks the answer:<br/>schema, ids known, labels in the set,<br/>no numbers"}
    chk -- "refused: re-ask, at most 2 times" --> exp
    chk --> pick["code picks: every fifth id, and every<br/>doubtful one (below)"]
    pick --> fresh["the drawing checker, blind: one fresh call<br/>per tile, the same two images, never the<br/>expert's labels"]
    fresh --> agree{"expert and checker agree?"}
    agree -- "no" --> s1{"1. code tries both labels:<br/>only one lets the storey close?"}
    s1 -- "yes" --> meas
    s1 -- "no" --> s2["2. the drawing expert looks again<br/>with the reason (same 3 rounds)"]
    s2 -- "still not settled" --> q1["3. a question about the drawing;<br/>the candidate is not measured"]
    s2 -- "settled" --> meas
    agree -- "yes" --> meas
    exp -. "missed here" .-> q2["a question per tile; never a wall"]
    meas["code measures only the walls labelled outside:<br/>bands, outer faces, the walk, faces to the corners"] --> v{"BIM model validator"}
    v -- "close refused" --> again["the expert is asked again with the refusal<br/>(at most 3 rounds, traced)"] --> meas
    v -- "accepted" --> done[("our BIM model")]
```

| Rule | Value |
|---|---|
| candidates | the external candidates of today's finders and resolver (the walk and the rest), ids C1, C2 ... |
| tiles | 160 x 160 paper mm, overlapping 40 mm, over the box of all walls of the building plus 20 mm; every tile is kept, with or without a candidate, so a missed wall can be seen. Cut in the page's own frame (where its lines are) and turned as the page is shown; numbers drawn upright (4 of the 8 real plans are turned pages) |
| left image | the page rendered at 150 dpi, cut to the tile: the same pixels as the source render |
| right image | the same tile with each candidate's axis as a thin coloured line (6 colours in turn) and its id's number at the middle of the part of the line inside each tile, so every tile that shows a line shows its number; nothing else changes |
| answer | JSON: `{"labels": {"C1": "outside wall", ...}, "missed_here": ["t04", ...]}`. Labels only from the closed set; every id of the job answered once; no number anywhere except inside an id. Anything else is refused with the reason and asked again: at most 2 re-asks (3 answers) per round, then the job gets a question ("the drawing expert's answer is refused") and nothing is measured. These re-asks do not count toward the 3 rounds below |
| doubtful (code) | labelled outside but outside the BIM model validator's thickness (100-600 mm); labelled outside and overlapping another outside one; labelled not a wall but found by 2 or more finders |
| drawing checker | a peer of the drawing expert: a second experienced UK estimator checking a colleague's mark-up, sceptical, careful about lines that are not walls (worktops, fences, stairs, furniture). Its own prompt (`ai/prompts/drawing_checker.v1.md`). Blind: the same two images, never the expert's labels. One fresh call per tile, no memory; each checked id is shown in one tile (the first that shows it). It labels every fifth id (C5, C10 ...) and every doubtful id |
| a disagreement, settled in order | (1) code tries both labels: up to 4 disagreeing ids in all 16 combinations of their two labels; if exactly one combination lets the storey close, its labels win, no question (more than 4: straight to 2). (2) Else the drawing expert looks again with the reason (the checker's label and what failed), within the same 3 rounds as the row below, traced. (3) Else one grouped question about the drawing ("candidate C14, ground floor: a wall or a worktop?"); the candidate is not measured. Nobody answers questions in this step: they are counted per job |
| missed here | a question per tile ("a wall the code did not propose"); never turned into a wall |
| measure | only candidates labelled outside and not disputed: their bands, the outer ring of those bands, the walk, faces to the corners, offered as today |
| rounds | the storey does not close: the expert gets the refusal (rule, numbers, nearby ids) and may change labels. One budget of 3 rounds per job, shared: a look-again for a disagreement and a look-again for a refused close happen in the same round, never in extra ones. Round 3 is final: what is still unsettled becomes a question. Each round traced |
| where it runs | rule 5: our code calls no model API. `tools/expert_run.py prepare` writes tiles and the candidate list outside git; the expert and the checker are subagents of a Claude session that read them and return the answer; `tools/expert_run.py apply` reads the answer, checks it and measures. Tiles and answers stay out of git; uploads only under `takeoff/bt-cloud/real-run-w1.172/` |
| persona | "drawing expert": an experienced UK estimator reading drawings (not "estimator": that is the firm's person), the only one with memory for the job (one continued conversation). Prompt: `ai/prompts/drawing_expert.v1.md`, our words, versioned. A persona is just the prompt |

#### Result: first real-plan run (18 Dec), stopped by the stop rule

Work-set ground floors, counts frozen, one run of the drawing expert (run 2 not made: see below). Final round per
job; "labelled" is the outside walls the expert named in round 1 / in the final round.

| Job | Candidates | Frozen walls | Labelled outside | Measured | Accepted | Closed | Disagree (round 1 / final) | Settled by code | Missed-here tiles | Questions |
|---|---|---|---|---|---|---|---|---|---|---|
| F-002 | 2 | 18 | 0 / 0 | 0 | 0 | no | 0 / 0 | 0 | 0 | 0 |
| F-005 | 73 | 16 | 12 / 10 | 10 | 2 | no | 3 / 0 | 0 | 2 | 1 |
| F-007 | 10 | 12 | 7 / 7 | 7 | 5 | no | 1 / 1 | 0 | 14 | 2 |
| F-008 | 115 | 14 | 17 / 17 | 16 | 10 | no | 2 / 2 | 0 | 18 | 2 |
| F-009 | 96 | 20 | 11 / 9 | 7 | 6 | no | 5 / 4 | 0 | 6 | 2 |
| F-011 | 202 | 8 | 8 / 8 | 5 | 0 | no | 10 / 10 | 0 | 16 | 2 |
| F-012 | 161 | 10 | 15 / 14 | 13 | 10 | no | 8 / 2 | 0 | 11 | 2 |
| F-013 | 0 | 20 | not run: no scale on the drawing | | | | | | | |

Closed 0 of 8. Accepted 33 walls against 118 frozen. Where the misses are:

- **Found wrong** (code did not propose the wall, or proposed lines the expert could not name): F-002 has 2
  candidates for 18 walls; F-007 reads the first-floor plan on a sheet with both floors (the pages stage is not built);
  the expert marked 67 tiles "missed here" across 6 jobs. Code proposes too few true walls and too many lines.
- **Labelled wrong** (the expert and the checker disagree, or the count is off): 19 ids still disputed at the end;
  F-008 and F-012 have more outside walls labelled than the frozen count (17 vs 14, 14 vs 10).
- **Measured wrong** (labelled outside but not accepted, or accepted but not closing): 65 walls labelled outside in the final
  round, 58 measured, 33 accepted; on no job do the accepted walls close the storey.
- Code settled no disagreement: with walls missing, no label choice closes the storey, so step 1 never decides.

Stop rule: no job closed, the same way on every job, so run 2 was not made (it would show only the expert's noise
on top of a gap that is in what code proposes). Data: `takeoff/bt-cloud/real-run-w1.172/2026-12-18/` (no drawings).

### Picture pages: walls found from pixels (W1.174)

**Why:** on F-002 the ground floor plan is a picture: its walls are pixels; only its text and dimensions are vectors.
No line finder can see them (2 candidates for 18 walls). The same pattern, one more flavour: the shared input
`Drawing` carries the page's pictures as pixels, and one more finder reads them. Hand-overs, resolver, drawing
expert and tests stay as they are.

This shows the shared input after W1.174: one `Drawing` per page, holding its vectors and its pictures; every finder
reads it; the vector finders ignore `pixels`, the pixel finder ignores `vectors`.

```mermaid
classDiagram
    direction LR
    class Drawing {
        vectors: SheetVectors (paper mm)
        scale: int
        profile: StyleProfile
        pixels: PagePixels
    }
    class PagePixels {
        grey: rows x columns, 0-255, or none
        dpi: int
        mm(row, column) paper mm
    }
    class WallFinder {
        <<interface>>
        find(Drawing) WallCandidate list
    }
    class HatchFinder
    class FillFinder
    class TwoLineFinder
    class PixelFinder {
        reads pixels only
        primitives: pixel-region ids
    }
    class WallCandidate {
        faces: paper mm
        kind: unknown
    }
    Drawing --> PagePixels
    WallFinder <|.. HatchFinder
    WallFinder <|.. FillFinder
    WallFinder <|.. TwoLineFinder
    WallFinder <|.. PixelFinder
    WallFinder ..> Drawing : reads
    WallFinder ..> WallCandidate : gives
```

This shows how the pixel finder turns the page's pictures into wall candidates, all in code; the candidates join the
others at the resolver.

```mermaid
flowchart LR
    pdf["PDF page"] --> r["code renders the page's pictures only<br/>(lines and text taken out; the page<br/>unturned, so pixels sit where the vectors do)"]
    r --> ink["ink: pixels darker than pixel_ink"]
    ink --> close["close small gaps (pixel_close_mm):<br/>a hatched or grey wall becomes solid"]
    close --> open["open by the least wall thickness:<br/>thin lines, text strokes, door swings go"]
    open --> ang["main angles from the solid edges"]
    ang --> scan["per angle: scan across, keep runs<br/>thickness_m thick, edges agreeing<br/>from one scan line to the next"]
    scan --> face["both faces drawn: ink along each face<br/>(pixel_face_share): text blobs go"]
    face --> fill["filled inside (pixel_fill_share):<br/>two lines with white between go"]
    fill --> cand["WallCandidate list (paper mm),<br/>each band's end squares too"] --> res["the resolver, as for vectors"]
```

| Rule | Value (data in `bim/reader/tolerances.json`) |
|---|---|
| the pixels | `bim/reader/sheet_pixels.py` renders the page with its lines and text taken out, so only its pictures (embedded images) are left, grey, the page unturned: the same frame as the vectors (paper mm, top-left, y down). Resolution: `pixel_dpi` (150) at 1:50, finer in step with the scale so a pixel is the same size on the building (300 at 1:100), at most `pixel_dpi_max` (400). A page with no picture has blank pixels and the pixel finder finds nothing, so vector pages are unchanged and no ink counts twice. No branch: every finder runs on every page |
| ink | a pixel darker than `pixel_ink` (0.75 of white); the edge lines: darker than `pixel_line` (0.3) |
| close | ink grown then shrunk by `pixel_close_mm` (1.2 paper mm): hatch lines up to about twice that apart and a grey fill become one solid area |
| open | the solid area shrunk then grown by the least wall thickness (`thickness_m`, lower end, at the sheet's scale): lines, text strokes, door swings and furniture outlines thinner than a wall go. For a turned angle, close and open are done on the picture as turned, so a wall's corners are not clipped |
| main angles | the directions of the solid area's edges (smoothed over 5 pixels), folded to 0-90 degrees; each angle holding at least `pixel_angle_share` (0.1) of the edge is scanned, at its mean within 3 degrees, then straightened: within 1 degree of it (0.05 steps), the angle at which the edge pixels line up best (fall on the fewest rows across it and across it plus 90). Edge directions alone miss a small turn (a scan put on the glass at 0.5 degrees) |
| scan | the solid area turned so the angle runs across; down each column, the runs of solid pixels `thickness_m` thick; a run joins a band when both its edges agree with the band's first column within `pixel_edge_px` (1.5 pixels); a run that covers the band and runs on past one edge or both (a crossing wall, a corner, a pattern dash or a mark drawn touching the wall) carries the band on, for at most the greatest wall thickness, so a band runs to its corners; the same across rows |
| kept | a band whose two-edge columns are at least as long as it is thick (less `same_line_m`), as for `FillFinder`; at least `min_wall_m` long in all (a letter or a mark is shorter); **filled**: ink on at least `pixel_fill_share` (0.05) of its inside, between its edge lines. Two lines with white between (witness lines, window frames, walls drawn as two thin lines) close into a solid band too, but hold no ink inside: not this style |
| faces | each face a straight line along the scan at the median edge (the band is scanned along its own angle, so a tilt would only be pixel noise); kept only when ink lies within `pixel_face_mm` (0.3 paper mm) of the face along at least `pixel_face_share` (0.8) of it. The face is the middle of the line drawn along it (the band's edge moved in by half that line, at the sides and the ends); a band dark right through has no such line and does not move |
| end squares | each end of a band, one thickness long, is also offered as a near-square piece. On a vector sheet a corner is often drawn as its own square, which the resolver joins to both walls; in a picture it runs into one of them. With the end squares, a wall broken by an opening at its corner still reaches the corner, as on the vector sheet |
| candidate | faces in paper mm, kind `unknown`, primitives: the band's region number, style `pixels <dpi>` (trace only) |
| convergence | the Duplex ground floor, hatched, printed to a picture by code with its text kept as vectors on top (as on F-002), gives the walls of the vector sheet in the same style: the 4 external walls closed, all within the frozen score's first band (10%), and each wall's length and thickness within 10% of the vector sheet's own. 8 cases: 100, 150 and 300 dpi; JPEG at quality 60; grey fill; turned 45 degrees and 0.5 degrees; 1:100 (`tests/test_styles_duplex.py`) |
| out of scope | text inside a picture (scale, dimensions): the scale is read from the page's vector text; walls drawn in a picture as two thin lines with nothing between them; scans and hand sketches (not tested) |

### Why code misses walls (W1.173 diagnosis, 18 Dec)

Two work-set plans traced stage by stage (finders, bands, largest group, clashes, outer ring), each missed-here tile
read on an image of every stage drawn over the plan. F-002 (2 candidates for 18 walls) and F-008 (the worst of the
two asked: 18 of its 24 tiles missed-here, 75%, against 16 of 30 on F-011; and more outside walls labelled than
frozen). Counts are walls of the frozen count, read by eye on the stage images.

| Cause (the first stage where the wall is lost) | F-002 | F-008 |
|---|---|---|
| not drawn as vectors: the walls are a picture (81 image tiles; only dimensions, text and leaders are vectors) | 18 | 0 |
| outer ring pushed outside the real wall by lines that are not walls: floor hatch read as wall pairs by the two-line finder (344 of its 817 candidates lie at the hatch's 45/135 degrees), a site line outside the building | 0 | 6 |
| openings split the wall: found only as short pieces between windows, never as one wall (76 of 115 numbered candidates are under 1 m) | 0 | 3 |
| offered as a numbered candidate (not a code miss) | 0 | 5 |
| **frozen walls** | **18** | **14** |

What it says:
- **A picture, not vectors** (F-002): no finder can see a wall that is not drawn as lines. A finder for pictures
  needs the page as pixels, which the drawing the finders read (`Drawing`) does not carry today.
- **Lines that are not walls push the ring out** (F-008): the two-line finder pairs any two parallel lines a wall's
  thickness apart. A pattern of short dashes (0.1 to 0.25 m, in pairs about 0.08 m apart, at 45 and 135 degrees)
  gives hundreds of pairs, and merging joins them along their line into long bands that run past the building. The
  outer ring goes round them, and the real walls fall inside it. A length limit would not do: real wall ends and
  corners are as short (0.1 to 0.5 m on the Duplex). What tells them apart is the crowd: a dash has many look-alikes
  close by; a wall end does not.
- **Openings split the wall** (F-008): an existing wall drawn as two thin lines with an insulation pattern is found
  only between windows; the pieces are numbered one by one. A clean wall with windows already joins into one wall
  (pieces on the same faces merge), so the real cause is not reproduced yet (parking lot P631).
- Also seen, not part of this trace: F-007 reads the first-floor plan (the pages stage is not built); F-013 has no
  scale.

### Why walls are lost (5 jobs, W1.175)

The 5 perfect vector jobs hold 70 outside walls (frozen). Where each is lost, from the two runs' numbers (run A, run
B; final round):

| Step | F-005 (16) | F-007 (12) | F-008 (14) | F-009 (20) | F-011 (8) | All (70) |
|---|---|---|---|---|---|---|
| accepted by the BIM model validator | 5, 5 | 2, 5 | 12, 14 | 7, 5 | 1, 1 | 27, 30 |
| labelled outside, not accepted (measured and refused, or not measured) | 6, 7 | 1, 2 | 4, 8 | 2, 1 | 5, 3 | 18, 21 |
| never labelled outside (not offered, or labelled wrong) | 5, 4 | 9, 5 | 0, 0 | 11, 14 | 2, 4 | 27, 27 |
| the AI and the checker still disagree at the end | 1, 0 | 1, 0 | 3, 1 | 4, 2 | 4, 4 | 13, 7 |
| storey closed | no | no | no | no | no | 0 of 5 |
| lost in one run only (AI noise: accepted in the other run) | 0 | 3 | 2 | 2 | 0 | 7 |
| lost in both runs | 11 | 7 | 0 | 13 | 7 | 38 |

"Accepted" is not "right": on F-007 the accepted walls run across both plans of the sheet, and on F-008 two of them are
the kerb outside the building. The drawing habit behind each loss, read on the stage images over the plans:

| Drawing habit | Step where the wall is lost | Jobs | Flavour (code mode) |
|---|---|---|---|
| outside wall drawn as layers (render, block, cavity, block), read leaf by leaf | measured on one leaf: refused, or the storey does not close; some leaves not offered | F-005, F-011 | `cavity_leaves`: **red** |
| two plans on one sheet, their walls lined up | the resolver merges both plans' walls into one band: measured wrong (accepted, but across both plans) | F-007 | `second_plan`: **red** |
| a kerb or site line outside the building | the outer ring goes round the kerb: the kerb is offered and accepted, the wall falls inside | F-008 | `site_line`: **red** in the hatch style |
| a floor or material pattern of short dashes | noise that pushes the ring out | F-008 | `floor_pattern`: fixed (W1.173); one corner pair left (expected fail) |
| openings splitting the wall into pieces whose faces differ (P631) | offered as pieces, refused or not closing | F-008 | a clean wall with windows passes: **not reproduced** |
| bay windows and short returns, walls as thin double lines | not offered | F-007, F-009 | none yet: not traced to a step |
| the AI and the checker disagree on a real wall | labelled wrong | F-008, F-009, F-011 | AI mode (the AI is right on every Duplex flavour so far; its missed-here is not) |

Red flavours are committed and not fixed (the rule: [testing.md](testing.md)).

### Which pages the real-plan run reads

Perfect vector pages only, until OCR and a picture finder: the rule and its thresholds are in
[testing.md, page kinds](testing.md#page-kinds). Today: F-005, F-007, F-008, F-009, F-011 perfect vector; F-002
picture; F-012 mixed (pictures over 39% of its plan); F-013 mixed (no text layer).

### The loop that stops us going in circles (W1.173, W1.175)

The rule (no fix without a failing flavour), the loop, the two modes and the two gates are development time:
[testing.md](testing.md). Below: the reader-side detail of each part.

```mermaid
flowchart LR
    run["real run<br/>(drawing expert flow,<br/>perfect vector pages)"] --> miss["a miss, traced<br/>to its stage<br/>(Why code misses walls)"]
    miss --> red["a Duplex flavour<br/>and a tiny sheet,<br/>named after the cause:<br/>red"]
    red --> fix["fix in a finder,<br/>StyleProfile data<br/>or tolerances.json"]
    fix --> green["full circle green<br/>in code mode:<br/>every flavour, old and new"]
    green --> ai["AI mode on the<br/>flavoured Duplex,<br/>two runs"]
    ai --> ratchet["real run again,<br/>two runs:<br/>real_run.py --check"]
    ratchet -- "worse" --> miss
    ratchet -- "none worse" --> update["--update:<br/>the new baselines"]
    update --> run
```

| Part | Rule |
|---|---|
| cause tests | `tests/test_reader_causes.py`: one tiny sheet per cause, drawn by code with our own geometry, named after the cause, never the job; red before its fix. A cause not fixed in this step stays red as an expected fail that names its brief or parking row |
| Duplex flavours | `bim/firm_sheet.py` draws the Duplex with switchable flavours that copy what the real plans do: `floor_pattern` (short dashes in pairs at 45 degrees over the whole floor plate and 1 m past it, at the door-leaf weight), `site_line` (a kerb drawn as two lines 0.1 m apart, 2.5 m outside the building), `cavity_leaves` (each outside wall as two leaves, each a third of its thickness, an empty cavity between), `second_plan` (the plan again 3 m to the right, its walls lined up). The base drawing already splits the outside walls at every window and door. Flavours combine; new ones are added as causes are found |
| end to end, tiny sheets | `tests/test_reader_variants.py`: box, L, a box turned 45 degrees, clutter, each cause case, in every style; the expected walls are the walls drawn |
| full circle, code mode (by hand: `uv run pytest -q -m bim`; not in CI or the push gate, P314) | `tests/test_duplex_circle.py`: reference BIM model -> flavoured drawing, printed both ways by `bim/printer.py` (as vectors; as a picture with its text kept as vectors, W1.174) -> candidates -> a fake expert -> measured walls -> the frozen score against the reference, wall by wall: every flavour alone and all together, in every style; the same 4 walls, all within 10%, closed. The fake expert is a stand-in: it labels each candidate from the reference model's truth (a candidate whose axis lies inside an external wall of the reference is outside, inside another wall inside, else not a wall), so it tests finders, resolver, measuring and the validator, never the AI |
| full circle, AI mode (session) | `tools/duplex_ai_run.py`: the real drawing expert and drawing checker (subagents, the same prompts as the real run) on each flavour of the Duplex (hatch style). Every candidate's truth is known, so the AI is scored exactly per flavour: noise thrown out (truly not a wall, labelled not a wall / all truly not a wall), real walls kept (truly outside, labelled outside / all truly outside), wrong labels, false missed-here (a flagged tile with no true outside wall left unproposed in it), expert-checker disagreements, and the end result (walls paired within 10% of the reference, closed). Numbers only in `evals/duplex_ai_baseline.json`. Two runs a side |
| code gate (exact) | numbers code alone makes, deterministic: per real perfect-vector job the page kind, the finders' candidates and the candidates after the resolver, the habits detected and three stage hashes (candidates, bands, externals: `bim/reader/hashes.py`, W1.177); the Duplex code mode in pytest. Any change to a real-plan code number fails `--check` ("code changed"): there is no truth per candidate on a real plan, so neither direction is better, and a code change is accepted only by `--update` with two new AI runs that are not worse. The Duplex code mode may not get worse at all (a failing test) |
| AI gate (noise band) | numbers the AI makes: per job, accepted, closed, missed-here tiles (labelled outside is shown, not gated: more is not always better). Two runs a side. A job fails only when BOTH new runs are worse than the WORSE of the two base runs: accepted (more is better) fails when max(new) < min(base); missed-here (fewer is better) fails when min(new) > max(base); closed fails when both base runs closed and neither new run does. The same rule for each flavour of the Duplex in AI mode (real walls kept, noise thrown out, paired within 10%: more is better; wrong labels, false missed-here: fewer is better) |
| baselines | `evals/real_baseline.json` (per perfect-vector job: the code numbers and two AI runs) and `evals/duplex_ai_baseline.json` (per flavour, two AI runs). `tools/real_run.py --check RUN_A RUN_B` and `--update RUN_A RUN_B`; `tools/duplex_ai_run.py --check / --update` the same. `--update` writes only when no gate fails. Jobs on other page kinds are left out and count neither way. Not in CI (the runs need S3 and the AI): run in the session after each step; the checks' output goes in the PR |

Fixes of W1.173 (each red first):
- **The pattern rule** (two-line finder): a line with `pattern_min` (8) or more look-alikes within `pattern_radius_m`
  (1.0 m) of its middle, at the same angle (1 degree) and the same length (`pattern_len`, 10%), is a dash of a pattern,
  not a face.
- **A tie in distance** (two-line finder, found by the 45-degree case): a face is as far from its other face as from
  the next wall's end on the same line; the longer overlap wins. Before, rounding decided, so a turned sheet paired a
  face with a wall end and the box did not close.

#### Result: the re-run after W1.173's fixes (18 Dec), and the ratchet

Perfect vector work jobs only, final round, against W1.172 run 1 (the baseline). One run of the drawing expert.

| Job | Candidates | Labelled outside | Accepted | Closed | Missed-here tiles |
|---|---|---|---|---|---|
| F-005 | 73 -> 39 | 10 -> 11 | 2 -> 5 | no -> no | 2 -> 8 |
| F-007 | 10 -> 10 | 7 -> 3 | 5 -> 2 | no -> no | 14 -> 6 |
| F-008 | 115 -> 50 | 17 -> 16 | 10 -> 12 | no -> no | 18 -> 4 |
| F-009 | 96 -> 97 | 9 -> 9 | 6 -> 7 | no -> no | 6 -> 6 |
| F-011 | 202 -> 85 | 8 -> 6 | 0 -> 1 | no -> no | 16 -> 16 |
| left out | F-002 picture; F-012 mixed; F-013 mixed | | | | |

`--check` FAILS: F-005 missed-here 2 -> 8, F-007 accepted 5 -> 2. Neither is the code: F-007's candidates are the same
10 lines in both runs, and only the drawing expert's labels changed (7 outside walls, then 3); F-005's missed-here
count moved 15, 5, 8 across the three rounds of this one run. The ratchet as built gates on numbers the AI makes, and
one run a side cannot tell a code change from the AI's noise. The baseline is not updated.

#### Result: W1.175, the two gates seeded, and AI mode on the Duplex (18 Dec)

Real plans, perfect vector jobs, two runs on the same code (run A = the W1.173 re-run, run B new); the baseline
`evals/real_baseline.json` is seeded from them and `--check` passes. Final round per run (A, B):

| Job | Found (code) | Candidates (code) | Labelled outside | Accepted | Closed | Missed-here |
|---|---|---|---|---|---|---|
| F-005 | 473 | 39 | 11, 12 | 5, 5 | no, no | 8, 14 |
| F-007 | 175 | 10 | 3, 7 | 2, 5 | no, no | 6, 14 |
| F-008 | 520 | 50 | 16, 22 | 12, 14 | no, no | 4, 16 |
| F-009 | 310 | 97 | 9, 6 | 7, 5 | no, no | 6, 6 |
| F-011 | 595 | 85 | 6, 4 | 1, 1 | no, no | 16, 16 |
| left out | F-002 picture; F-012 mixed; F-013 mixed | | | | | |

The noise band is wide: on the same candidates, F-007 accepted 2 and 5, F-008 missed-here 4 and 16.

AI mode, the Duplex in the hatch style, one round, two runs (A, B); `evals/duplex_ai_baseline.json`:

| Flavour | Candidates | Real walls kept | Noise thrown out | Wrong labels | False missed-here | Paired within 10% | Closed |
|---|---|---|---|---|---|---|---|
| plain | 4 | 1.0, 1.0 | 1.0, 1.0 | 0, 0 | 5, 5 | 4, 4 | yes, yes |
| floor pattern | 5 | 1.0, 1.0 | 1.0, 1.0 | 0, 0 | 6, 7 | 4, 4 | yes, yes |
| site line | 4 | (none to keep) | 1.0, 1.0 | 0, 0 | 6, 6 | 0, 0 | no, no |
| all | 4 | (none to keep) | 1.0, 1.0 | 0, 0 | 6, 6 | 0, 0 | no, no |

- The AI labels every candidate right on every flavour; what fails is code: with a site line in the hatch style the
  only candidates are the kerb's four sides (the real walls fall inside the ring), so nothing is measured. The same
  as the code-mode test's expected fail.
- "Missed here" is not to be trusted yet: the AI flags 5 to 7 tiles per flavour where no outside wall is missing.
- Code mode found an edge of the pattern rule: the dashes at the pattern's corners have 7 look-alikes, under 8, so one
  pattern pair is still a candidate. Lowering `pattern_min` to 6 clears it on the Duplex (walls have at most 4) but
  changes the real plans a lot (F-008 candidates 50 -> 114, F-005 39 -> 33): not done, reported.

#### Result: the full circle printed both ways (W1.174, 18 Dec)

Every style and flavour of the Duplex, as vectors and as a picture, in code mode (`tests/test_duplex_circle.py`):

| Printed as | hatch | grey fill | two lines |
|---|---|---|---|
| vectors | as before (W1.175): site line, cavity leaves and second plan red | as before | as before |
| picture | plain, floor pattern, site line, cavity leaves, both: 4 walls within 10%, closed; second plan red (the same cause as vectors) | the same as hatch | red: two thin lines with white between are not a filled wall (P233) |

The picture reads the site line and the cavity leaves where vectors do not: the kerb is two thin lines (not filled),
and closing bridges a cavity between two filled leaves. The floor pattern first broke the picture: a dash drawn
touching a wall's corner made the row there run past both faces, so the band stopped short of its corner; a run that
covers the band now carries it on, past one edge or both.

### Tests

| Layer | What it proves | Rule |
|---|---|---|
| (a) each finder alone | the finder finds its style and nothing else, on tiny drawings made by code: one wall, a corner, a wall with an opening, a wall among clutter, and a must-find-nothing case of another style; furniture, door swings and grid lines alone give no wall | red first; `tests/test_finders.py` |
| (b) the Duplex in every style | the same building in each survey style gives the same walls, scored by the frozen score; an L-shaped Duplex variant must close | the style generator is written apart from the finders, from the survey's description, shares no code with them, and randomises hatch angle, spacing and line weight |
| (c) metamorphic | rotate 0, 45, 90 degrees; 1:50 and 1:100; one wall's style swapped: identical walls | same building, changed drawing |
| (d) the real plans | the headline: `tools/real_run.py` on the 8 work-set plans, counts frozen | re-run after every row; never tuned on the holdout |

### Code map

Built, but for the rows and names marked "not built".

| Box | File |
|---|---|
| `Drawing`, `StyleProfile`, `WallCandidate`, `WallFinder`; `PrintedSpan` (not built) | `bim/reader/candidates.py` |
| one finder per file, and the marker finder | `bim/reader/finders/hatch.py`, `fill.py`, `two_line.py`, `pixels.py`; `layered.py`, `markers.py` (not built) |
| the page's pictures as pixels | `bim/reader/sheet_pixels.py` (built, W1.174) |
| printing a drawn sheet as vectors or as a picture (tests and the AI-mode run) | `bim/printer.py` (built, W1.174) |
| the core: bands, clashes, largest group, outer ring, walk (W1.177: closed) | `bim/reader/core/resolver.py`; tests on hand-made Bands: `tests/test_core_bands.py` |
| the core: corners where face lines meet (W1.177: closed) | `bim/reader/core/corners.py` |
| the AI's labels: the closed set and its checks; the tiles, the settling, the offer | `bim/reader/labels.py`, `bim/reader/expert.py`, `tools/expert_run.py` |
| the repair table | `bim/reader/repairs.json` (data; not built) |
| the look-again rounds and the adds | `bim/reader/offer.py` |
| the style generator for tests (b) and (c) | `bim/firm_sheet.py` (`STYLES`, `FLAVOURS`), apart from `bim/reader/` |
| the habit runner, `Evidence`, the registry (W1.177) | `bim/reader/habit_runner.py`, `bim/reader/habits/__init__.py` |
| one drawing habit per file (W1.177) | `bim/reader/habits/floor_pattern.py`, `window_frame.py` |
| the stage hashes (W1.177) | `bim/reader/hashes.py` |

## Layers: the core apart from drawing habits (W1.177)

**Purpose:** a fix for one drawing habit cannot move a drawing that lacks it. Code that changes often (habits) is
kept apart from code that changes rarely (the core). Why: a window-frame fix for F-009 in the shared resolver moved
F-008. History: [ADR 0102](../../decisions/0102-drawing-habits-are-separate-pieces.md).

### The four layers

This shows who may import whom: down only. Habits never import each other. Green: extension points (add a file).
Grey: closed, do not extend (a change needs a failing test on hand-made `Band` objects and Florin's merge).

```mermaid
flowchart TB
    l3["L3 habits, change weekly: OPEN<br/>bim/reader/habits/: one file each<br/>floor_pattern, window_frame (built)"]
    l2["L2 style finders, change monthly: OPEN<br/>bim/reader/finders/: hatch, fill,<br/>two-line, pixels"]
    l1["L1 core, changes rarely: CLOSED<br/>bim/reader/core/: bands, clashes, largest group,<br/>outer ring, walk; corners<br/>reads Band geometry and printed spans only"]
    l0["L0 never changes: CLOSED<br/>geometry helpers, the data types<br/>(candidates.py, sheet_vectors.py),<br/>the BIM model validator (bim/bimmodel/)"]
    l3 --> l2 --> l1 --> l0
    l3 --> l1
    l3 --> l0
    l2 --> l0
    classDef open fill:#d9f2dc,stroke:#2e7d32
    classDef closed fill:#e0e0e0,stroke:#616161
    class l3,l2 open
    class l1,l0 closed
```

| Layer | Reads | Never reads |
|---|---|---|
| L1 core | Band geometry (u, w, t0, t1, s0, s1), printed spans | finder id, style, line weight, medium, primitives (one gap today: clashes rank by the number of finders agreeing, P236) |
| L2 finders | the drawing (vectors or pixels), the style profile, tolerances.json | another finder, a habit |
| L3 habits | the drawing, the frozen style profile, L2 and L1 functions | another habit |

How to add a habit or a finder, step by step (the recipe): [reader-extend.md](reader-extend.md).

### Every interface

This shows every interface of the walls stage and the core's input types. Green: open, add an implementation.
Grey: closed, do not extend.

```mermaid
classDiagram
    direction LR
    class StyleProfile {
        weights, wall_weights, fills, hatch_angles
        read once, before seam A; frozen
    }
    class Drawing {
        vectors, scale, profile, pixels
        not_faces: segment indices
    }
    class WallFinder {
        <<interface>>
        id
        find(Drawing) WallCandidate list
    }
    class Habit {
        <<interface>>
        id, flavour
        seam: A, B or C
        media: the scope
        after: habit ids before it
        detect(Drawing) Evidence or None
        apply(items, Evidence) items
    }
    class Evidence {
        habit, witnesses: primitive ids
        box: paper mm, marks: item indices
    }
    class Runner {
        REGISTRY: Habit list
        run_seam(seam, Drawing, items)
    }
    class SeamA {
        items: Drawing, the ink
    }
    class SeamB {
        items: WallCandidate list
    }
    class SeamC {
        items: WallCandidate list, one region
    }
    class WallCandidate {
        id, finder, kind, face_a, face_b
        primitives, style
    }
    class Core {
        <<closed: do not extend>>
        bands_of(WallCandidate list, scale) Band list
        largest_group(Band list) Band list
        settle_clashes(Band list, Ring, spans)
        Ring(Band list).outer_face(Band, centre)
        walk(External list) order, closed, rest
        meet(line, line) corner point
    }
    class Band {
        <<closed: do not extend>>
        u, w, t0, t1, s0, s1
        finders, candidates
    }
    class Labeller {
        <<interface>>
        label(candidate ids, tiles) Label list
    }
    WallFinder ..> Drawing : reads
    WallFinder ..> WallCandidate : gives
    Drawing --> StyleProfile
    Runner ..> Habit : detect, then apply
    Habit ..> Evidence : gives
    Runner --> SeamA
    Runner --> SeamB
    Runner --> SeamC
    Core ..> WallCandidate : reads faces only
    Core ..> Band : makes
    Labeller ..> Core : labels its externals
    classDef open fill:#d9f2dc,stroke:#2e7d32
    classDef closed fill:#e0e0e0,stroke:#616161
    class WallFinder:::open
    class Habit:::open
    class Labeller:::open
    class Core:::closed
    class Band:::closed
    class StyleProfile:::closed
```

- `detect` is pure: no evidence, no `apply`, the items pass through untouched.
- `apply` is pure: items in, new items out; it changes only what the evidence names (`marks`).
- Scope is declared (`media`); a habit has no if-else on style or medium inside.
- The registry is a list; the order inside a seam is the list's order, and each habit's `after` names only habits
  earlier in it (checked when the registry loads).
- Every evidence goes in the trace (`habits` in `Found`; the `read` line of `read_storey`'s trace and `habits.json`
  beside the drawing expert's candidates): habit id, witness count, marks count, box; with the stage hashes.
- Seam A: `detect` sees the drawing as the habits before it in the list left it; `apply` returns a new drawing whose
  `not_faces` holds the lines the evidence marks (never a wall face). The ink itself stays, so a finder that reads
  it another way (the hatch finder counts short lines inside an outline) sees the same page; the style profile is
  never touched.

### The three seams

This shows where habits run in the walls stage. The style profile is read before seam A and frozen.

```mermaid
flowchart LR
    vec["sheet vectors,<br/>page pixels"] --> prof["style profile<br/>(frozen)"]
    prof --> A{{"seam A: ink<br/>floor_pattern;<br/>site_line (later)"}}
    A --> fnd["L2 finders, all run"]
    fnd --> B{{"seam B: candidates<br/>window_frame;<br/>cavity_leaves, picture_corner (later)"}}
    B --> C{{"seam C: region<br/>second_plan (later)"}}
    C --> core["L1 core: bands, clashes,<br/>group, ring, walk, corners"]
    core --> offer["candidates to offer"]
    A & B & C -. "evidence" .-> trace[("trace")]
```

| Seam | Items in and out | Habits |
|---|---|---|
| A ink | the drawing (its segments and outlines, and the lines marked not a wall face), before the finders | `floor_pattern` (built, step 3), `site_line` (step 5) |
| B candidates | the finders' candidates, before the core | `window_frame` (built, step 4), `cavity_leaves`, `picture_corner` (step 6) |
| C region | the candidates of one plan region, before the core | `second_plan` (step 7) |

### The habits as built

| Habit | Seam | Detect (evidence) | Apply |
|---|---|---|---|
| `floor_pattern` | A | lines of the wall weights, at least the least thickness long, with `pattern_min` (8) or more look-alikes within `pattern_radius_m` (1.0 m): same angle (1 degree), same length (`pattern_len`, 10%). Witnesses: their paths | mark those lines not a wall face (`Drawing.not_faces`): the two-line finder skips them; the ink stays for every other finder, so nothing else moves. The rule moved unchanged out of `TwoLineFinder` (W1.173) |
| `window_frame` | B | the finders' candidates in bands; a band lying inside another band (parallel, between its two faces, within its length), sharing one of its face lines, at most `frame_share` (0.3) of its thickness, at least `min_wall_m` (0.5 m) long, and with `frame_gap` (0.5) of its length over a gap between that band's own candidates (an opening): the wall's window frame (the W1.176 rule, narrowed). Witnesses: the frame's paths | drop the frame's candidates, unless another band also holds one (a corner piece) |

### Rules that keep the core still

| Rule | How it is checked |
|---|---|
| a core fix needs a failing test on hand-made `Band` objects, no drawing | review; such tests live in `tests/test_core_bands.py` |
| a commit touches the core or habits, never both; a core commit says `Core change: <reason>` | review today; the gates PR (#119, Florin merges) enforces it, and a PR touching `bim/reader/core/` goes to Florin |
| a habit change moves only jobs where it is detected | `tools/real_run.py --check` and `--update` ([testing.md](testing.md#the-isolation-gates)) |
| a habit is silent on every bench sheet without its flavour | the leave-one-out test ([testing.md](testing.md#the-isolation-gates)) |

### Next steps (not in W1.177)

| Step | Moves into a habit | Seam |
|---|---|---|
| 5 | the site line (a kerb outside the building) | A |
| 6 | cavity leaves; the picture corner (the pixel finder's row carried past a band's edge) | B |
| 7 | the second plan on one sheet; then whether the largest group stays core | C |

### Result: steps 1-4 on the bench (W1.177, 18 Dec)

The bench: 6 tiny sheets (7 with the frame sheet) in 3 styles, and the Duplex in 3 styles, printed both ways, with
7 flavour sets (9 with `frame_lines`): stage hashes (candidates, bands, externals), found and outside candidates,
per sheet, before and after each step.

| Step | Sheets moved | Habit detected on |
|---|---|---|
| 1 ratchet records habits and hashes | none (no habit yet) | none |
| 2 the runner, empty registry | none | none |
| 3 `floor_pattern` moved to seam A | none of 60 | `floor_pattern`: the 12 sheets that draw a pattern, no other |
| 4 `window_frame` at seam B | none of the 54 sheets without frames | `window_frame`: the 6 vector sheets that draw frames alone (Duplex and tiny, 3 styles each), no other |

- Step 3 first deleted the dashes from the ink: 9 Duplex sheets moved, because the hatch finder had counted the
  dashes as hatch inside filled walls. Marking them not a wall face instead moved none.
- Step 4, red first: frame lines on vectors turned 4 outside candidates into 7 (hatch), 13 (fill), 17 (two-line),
  and ties dropped the real walls. With the habit every frame sheet gives the same 4 walls, closed. Pictures: the
  frames do not change the outside candidates (the habit reads vectors only).
- Step 4 first sat at seam A, marking the frame's lines not a wall face: on the real plans it fired on 4 jobs and
  F-008 went from 50 candidates to 166 (a line feeds several candidates), while F-009 moved 97 to 96. Dropping the
  frame's candidates at seam B, as W1.176 dropped the band, with the frame at most 0.3 of its wall (F-009's are
  about 0.2; the near misses on F-005 and F-008 are 0.28 to 0.49, or under 0.5 m long), fires on F-009 only.
- Not covered: frames together with cavity leaves (the all-flavours sheet). With the wall drawn as two leaves there
  is no whole-wall band for a frame to sit in, so the habit is silent and the frames stay as candidates (two-line: 9
  outside candidates, not 4). Cavity leaves are an open failing flavour; frames there wait for it.
- Found on the way: the Duplex sheet drew its walls in a different order in every process (a set), so the two-line
  sheet gave 39 or 40 candidates by chance (it was P234). The walls are now drawn in the file's order.

### Result: the real plans (W1.177, 18 Dec)

Code numbers on the 5 perfect vector work jobs, `tools/real_run.py` `code_numbers`, before step 1 (= main) and after
each step. Hashes: candidates, bands, externals.

| Job | Habits detected (after step 4) | Found | Candidates | Hashes, steps 1 to 3 | Hashes, step 4 |
|---|---|---|---|---|---|
| F-005 | floor_pattern | 473 | 39 | equal | equal |
| F-007 | none | 175 | 10 | equal | equal |
| F-008 | floor_pattern | 520 | 50 | equal | equal |
| F-009 | floor_pattern, window_frame | 310 -> 306 | 97 -> 81 | equal | all three moved |
| F-011 | floor_pattern | 595 | 85 | equal | equal |

The anchor (`frame_lines`) is green; F-009 is the only job that moves.

## Where the outside-wall prototype (W1.206 to W1.220) stands against this design

**Purpose:** an honest side-by-side, so the prototype's lessons come into the design and the two converge. The
prototype is scratch code on branches (`proto/w1206/` on `claude/proto-w1.217` and after; not on `main`, not product,
not imported by product code). It was built to learn what real drawings need, fast. It did not follow the flow above.
Read on 22 Dec 2026 from its README and code at `claude/proto-w1.217`; W1.220 (openings placed from the floor plans)
was still running and is not described.

This shows the two flows side by side: where they are the same thing and where they are not.

```mermaid
flowchart TB
    subgraph design["The design (product code, bim/reader)"]
        direction LR
        dp["page: vector, picture or both"] --> df["finders propose candidates, each with an id<br/>(vector finders + pixel finder)"]
        df --> dr["resolver"] --> da["the AI labels every candidate by id"] --> dm["code measures"] --> db["BIM model validator"]
    end
    subgraph proto["The prototype (scratch, proto/w1206)"]
        direction LR
        pp["vector plan pages only,<br/>with a 1 m grid picture"] --> pa["the AI traces the outside face<br/>as grid points (no candidates, no ids)"]
        pa --> pm["code measures on the page's vector lines<br/>near those points (sheet_vectors only)"] --> pb["BIM model validator"]
        pe["every elevation and section,<br/>schedules"] --> ph["the AI reads parts, heights, openings;<br/>code checks printed numbers in the page's text"] --> pb
    end
    db --> same["one BIM model, the same add calls,<br/>the same quantities"]
    pb --> same
```

| Step of the designed flow | The design | The prototype today | The gap | To converge |
|---|---|---|---|---|
| Job and pages: which sheet is which | code reads title blocks; the AI labels a page only where code cannot; a drawing list with kind, storey and box on the page. Designed in W1.222: [the drawing list of a job](bim-reader-job.md#1-the-drawing-list-of-a-job) | the sheet list per job (which page is the ground plan, each upper plan, each elevation, section, schedule) is a hand-made file outside git | the build gap only: designed, no code. No code and no AI step picks the sheets today | build it; the prototype's sheet lists are its first test data |
| Page class: vector, picture, both | every finder runs on every page; no fork | vector pages only: it needs the page's lines to measure and its text to check numbers. A picture page gives it nothing | the prototype cannot read a picture page at all. Its 5 jobs were chosen for the firm's outside-wall scope, not by page kind; their floor plans hold vector lines. Two of them, F-012 and F-013, are classed mixed and left out of the real-plan run (`evals/real_baseline.json`, `left_out`; what mixed means: [testing.md](testing.md#page-kinds)). Where a sheet had no text layer (F-013) or a picture elevation (F-009), its numbers are the AI's reading, marked assumed | use the reader's `Drawing` (vectors and pixels) as the one input. Where code cannot read a number, it is measured by code or `missing` with a question, never the AI's: [picture pages and pages whose text code cannot read](bim-reader-job.md#picture-pages-and-pages-whose-text-code-cannot-read) |
| Find candidates | finders propose wall candidates with ids from the lines or the pixels | none. The AI proposes: it traces the outside face as points on a grid picture | the direction is turned round: the AI goes first and gives positions; in the design code goes first and the AI only names. The finders are not used | run the finders on the same pages and compare their candidates with the walls the prototype accepted; where the finders miss, that is a finder gap with a real case |
| The resolver | merges, pairs leaves, outer ring, ranks by evidence | not used. The outside ring is whatever the AI traced; leaves are not paired (one wall, one face) | no evidence ranking; "which leaf" is still open in the prototype (a line that counts both leaves scores at half) | the resolver's leaf pairing is the designed answer; the prototype's cases (cavity wall, block both leaves) are its tests |
| The AI labels every candidate | labels by id, code checks each label; the AI never makes a number | the AI gives points, part names, storey counts, and where nothing is printed a judged height or size (kept as assumed, with a question) | a wall code cannot measure keeps the AI's traced length as assumed (one wall that is all sliding door on F-012) | move positions to code candidates so the AI picks an id, not a point; and the AI judges no number at all: a number is printed, measured by code, or missing with a question ([labels](bim-reader-job.md#labels-one-answer-shape-one-closed-set-for-each-kind-of-id)). The marked guesses left are code's, listed in [rule 3 of a whole job](bim-reader-job.md) |
| Code measures | code measures the labelled candidates | code measures length and thickness on the vector lines near the AI's points; refuses a wall it measures under half the AI's length | same principle (code makes the number), different input | once candidates carry ids, this step is the same code |
| Adds to the BIM model validator | one add call per element; refused with a reason; look again up to 3 rounds | yes: walls, storeys per part, openings, all through the add API; refusals are counted and listed. No look-again rounds | the prototype is ahead here: it drove storeys per part (W1.211), openings (W1.216) and their fixes (W1.219) into the BIM model from real cases | none for the adds; add the look-again loop when the reader replaces the prototype |
| Parts of a building (main block, wing, store) | code proposes parts from which storeys stand where; the AI names each; a wall gets its part by where its line lies. Designed in W1.222: [parts of a building](bim-reader-job.md#4-parts-of-a-building). The BIM model holds parts (W1.211) | the AI names the parts and says which wall belongs to which | the build gap only: designed, no code. In the prototype some walls got no part | build it |
| Storeys: one set of walls per floor plan | each floor plan through the same finders, resolver and labels; upper plans put in the ground plan's frame; a gap candidate for a wall no finder offers. Designed in W1.222: [the walls of every storey](reader-walls.md#3-the-walls-of-every-storey) | the AI traces each floor plan; code fits upper plans onto the ground plan's frame | the build gap only: designed, no code. The reader as built reads one storey from one sheet | build it |
| Heights: storey and wall heights | level finders propose level marks, vertical dimensions and level lines on every elevation and section; the AI picks by id; the number is the text item's own, or code's measure. Designed in W1.222: [heights](reader-heights.md#5-heights) | the AI points at printed levels and dimensions on every elevation and section; code finds the number in the page's own text; else assumed with a question | the level finders are built (W1.230: 25 of 25 levels on the frozen readable pages, 29 of 37 on fresh ones); the picks are not, so no height reaches the BIM model | build it |
| Openings | opening finders place each opening on its wall from the plan; the size comes from a schedule row or an elevation box; the AI labels by id; into the BIM model before the storey closes. Designed in W1.222: [openings](reader-doors.md#6-openings) | the AI finds each opening on the elevations and reads its printed size from the schedule; code checks the size in the page's text; placement on the wall is from the AI's box (W1.220 moves it to the plan) | [windows and outside doors](reader-windows.md#outside-openings) from the plan and the schedule are built (W1.318, W1.325; five known houses only), and so are [inside doors](reader-doors.md#inside-doors). Not built: heights and sills from elevation boxes, arched heads. The prototype holds the real cases (schedules, arched heads, doors below floor level, bay windows) | build the elevation boxes with the prototype's cases as [tests](bim-reader-job.md#tests) |
| Jobs it has run on | the real-plan run: 5 perfect vector ground floor plans (F-005, F-007, F-008, F-009, F-011), walls found and offered, counts only | F-007, F-008, F-009, F-012, F-013: outside walls, storeys, heights, openings, scored against the calibrated take-offs | different job sets; only F-007, F-008, F-009 are in both | run both on the same jobs before the reader replaces the prototype |

**Said plainly.**
- The prototype proves the back half (BIM model, storeys, heights, openings, quantities) on real jobs. It does not
  prove the front half of this design (finders, resolver, labels by id), because it does not use it.
- Four of the prototype's steps had no place in this design: parts of a building, storeys traced per floor plan,
  heights from elevations and sections, and openings. They are designed since W1.222, not built, but for the level finders and, from the plan and the schedule, windows and outside doors (W1.318):
  [drawing reader, a whole job](bim-reader-job.md) says which page holds each part. That design has 6 questions for Florin.
- A picture page is still out of reach on real jobs both ways: the reader's pixel finder has never run on a real scan,
  and the prototype cannot read one at all.

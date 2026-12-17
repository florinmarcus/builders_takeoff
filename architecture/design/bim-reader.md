# Drawing reader: drawings in, BIM model out (W1.151, "Build a BIM model")

**What this page is for:** the detail of the drawing reader, stages 1 to 3 of
[the life cycle of one element](bim.md#the-life-cycle-of-one-element): find candidates, label them, measure them.
Stages 4 to 6 (the BIM model validator) are on [bim model](bim-model.md). Read [the route's entry page](bim.md) first.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/reader/`.
> The drawing reader of the BIM-model route (ADR 0094); the old route was removed by ADR 0095.

Today the drawing reader does stages 1 and 3 for walls, by code (steps 2 to 5 below); it has no stage 2 (labels), records no
source, and writes the IFC file itself (step 6) instead of offering each wall to the BIM model validator. Changing that is part B of
W1.161.

This diagram shows the drawing reader's steps today, from a plan sheet PDF to the walls of one storey written as an IFC file.

```mermaid
flowchart LR
    pdf["plan sheet PDF<br/>(vector)"] --> scale["1. printed scale<br/>bim.reader.scale.scale_of"]
    pdf --> poche["2. black-filled shapes<br/>(cut walls, frames, bar)"]
    poche --> pieces["3. wall pieces<br/>min-area rectangle:<br/>midline, thickness"]
    scale --> pieces
    pieces --> join["4. join pieces of one path<br/>on one line (across openings)"]
    poche --> band["4b. band rule: a path's other<br/>shapes stretch the wall<br/>whose band holds them"]
    join --> band
    band --> bld["5. building: largest group<br/>within 1.5 m; drop < 0.5 m<br/>walls.building"]
    bld --> walls[("6. bim.reader.write.write_walls<br/>walls.json + walls.ifc")]
```

Code: `bim/reader/scale.py` (step 1), `bim/reader/walls.py` (steps 2 to 5, `read_walls`), `bim/reader/write.py`
(step 6). Not built yet: the BIM model's checks on each add (the drawing reader writes the IFC file itself), openings, rooms,
heights, and the AI naming what code cannot.

Code first at every level ([ADR 0094](../../decisions/0094-route-builds-a-bim-model.md), decisions 8 and 9):
code measures (geometry, scale, lengths, joins, sums, checks); the AI (Claude reading drawings) only labels what code
cannot (wall or lining, door or window, legends, notes, tags, odd joins). Code proposes candidates with ids, the AI
labels them by id, code measures and checks; the AI never makes a number. A code rule that needs a third special case
goes to the AI instead.

Where the drawing reader sits in the top-down flow (job, page, drawing, BIM model):

| Level | ADR 0094 says | Built today |
|---|---|---|
| Job | code reads title blocks; the AI only for unclear or picture pages | nothing: one sheet is given |
| Page | code finds the drawing boxes and their scales | scale from the sheet's text (step 1); one drawing per sheet assumed |
| Drawing | code pulls candidate shapes with ids; the AI labels them per crop | walls only, by code (steps 2 to 5); no AI labelling |
| BIM model | code measures and adds through a checked API; every add refused with a reason when it fails | no: the drawing reader writes the IFC file itself (step 6); the add contract and wall checks 1 to 7 are built ([bim model](bim-model.md)), the drawing reader does not use them yet (W1.161 part B) |

Picture pages (scans, no vectors) give step 2 nothing to read: they need their own way to find candidates (P219).

What changes next (ADR 0094 decision 10, D1 to D18, Florin 17 Dec):
- **Step 1** (W1.161, no AI): the BIM model's add API and checks 1 to 7 are written and tested first (pass and
  must-refuse tests); the drawing reader then adds the reference BIM model's (first one: the Duplex) ground floor
  external walls through it, not by writing the IFC file itself. Then the comparer's score, one wall quantity, one draft line.
- **Refusals** carry the rule, the numbers, nearby ids and a hint; the drawing reader looks again, at most 3 rounds, then the
  wall is logged and marked unresolved and the run goes on (D9 to D11).
- **Traces:** one file per run, one line per step; firm drawings' traces stay in S3 (D11).
- **Sheets:** the generated sheets must look like the firm's drawings (line styles, hatching, text, dimensions),
  matched to the work-set survey (D3, D16, W1.162). Increments 1 and 2 used our clean style only.
- **Stop rule:** if step 1 is not all within 10% on the generated drawings, stop and read the traces (D14).

## Increment 1: the walls of one storey (16 Dec)

Input: the Duplex Level 1 sheet (stage 1 step 2a: A1, 1:100), printed by PyMuPDF in the test (Chromium is not in CI;
the sheet's style is written inline on every shape so both printers draw the same; checked: 46 vs 48 black shapes,
Chromium splits two, same 39 words).

Boundary (in the test): cut walls only, straight only; no curved walls, no dashed walls above the cut, no openings,
no rooms. Frame: metres on the sheet, origin its top-left corner, y down (sheet mm x scale / 1000); placing the plan
on a site origin is out of scope.

Answer key: each Level 1 wall IfcOpenShell cuts (17), its axis = the midline of its body seen from above (the
minimum-area rectangle of the outline), from end to end; thickness = that rectangle's short side. Not the IFC
`Axis` line: Revit puts it on the wall's core, 20 to 28 mm off the body's middle on the brick-on-block walls, and a
solid black wall on a plan does not show its core.

Pass marks (written before the code): count exact; each axis end within 20 mm; thickness within 10 mm; two runs
byte-identical (JSON and IFC).

Method (fixed before the first run):
1. Scale from the sheet's text (`bim.reader.scale.scale_of`).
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
    cand --> loop["bim.reader.offer<br/>add_wall, up to 3 rounds,<br/>then unresolved + a question"]
    dims --> addd["add_dimensions"]
    loop --> close["close_storey"]
    loop & addd & close --> trace[("trace: one JSON line per step")]
```

Rules, fixed before the code (17 Dec):

| Rule | Value | Why |
|---|---|---|
| Lines | every straight line of the page, from `l`, `re` and `qu` path items, in paper mm (a curve is flattened into lines by the printer) | the PDF holds vectors |
| Scale | from the sheet's text (`bim.reader.scale.scale_of`); none or unclear: the drawing stops, a question | rule 4: no guessed scale |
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
| Storey | after every candidate: `close_storey`; refused: `ask("external walls do not close", storey, ids)` | checks 1 and 5 |
| Source | drawing: the sheet's title text, page 1, how: "faces of the hatched wall shapes, scaled at 1:N; corners where face lines meet" | rule 4 |
| Trace | one JSON line per step: run, step (read, candidate, offer, dimensions, close, question), candidate id, round, the input numbers, the answer (accepted id, or rule, message, numbers, hint), the outcome. Generated drawings only; firm drawings' traces stay in S3 | D11 |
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

**Purpose:** find walls in any drawing style without a branch per style ([ADR 0099](../../decisions/0099-design-for-variation.md),
proposed). Designed, not built. Up: [bim.md, variation stage by stage](bim.md#variation-stage-by-stage) (stage 3).

### Interface

This shows the finder interface: every finder takes the same drawing and gives candidates with evidence; the
resolver is the only thing that reads them all.

```mermaid
classDiagram
    direction LR
    class Drawing {
        vectors: lines, outlines, fills (paper mm)
        texts, numbers
        scale: checked, with basis
    }
    class WallFinder {
        <<interface>>
        id: str
        find(Drawing) list~WallCandidate~
    }
    class HatchFinder { today's: hatched closed outlines }
    class FillFinder { solid or grey fill }
    class TwoLineFinder { two heavy parallel lines }
    class LayeredFinder { several thin parallel lines }
    class AIFinder { the AI: names a crop, code measures }
    class WallCandidate {
        id, finder
        face_a, face_b: paper mm
        style: hatch, fill, two lines, layered
        evidence: score 0..1, why
    }
    class Resolver {
        resolve(candidates, dimensions) list~ResolvedWall~
    }
    class ResolvedWall {
        faces (sheet metres), leaves
        evidence: all finders that agreed
        printed length (Value) or none
    }
    WallFinder <|.. HatchFinder
    WallFinder <|.. FillFinder
    WallFinder <|.. TwoLineFinder
    WallFinder <|.. LayeredFinder
    WallFinder <|.. AIFinder
    WallFinder ..> WallCandidate : gives
    Resolver ..> WallCandidate : reads all
    Resolver ..> ResolvedWall : gives
    ResolvedWall ..> WallIn : to_wall_in(), a small function
```

### Runtime flow

This shows the resolver: pure code from all candidates to walls to offer; what code cannot settle goes to the AI as
one more finder, or becomes a question.

```mermaid
flowchart TD
    all["every finder runs on the drawing"] --> cands["all candidates, paper mm"]
    cands --> metres["to sheet metres by the checked scale"]
    metres --> merge["merge: same two faces (10 mm, 0.5 deg)<br/>from several finders -> one, evidence adds up"]
    merge --> leaves["pair leaves: two parallel candidates,<br/>each 75-140 mm, a gap of 40-160 mm<br/>-> one cavity wall with its build-up"]
    leaves --> clash{"candidates that overlap<br/>but do not agree?"}
    clash -- "no" --> rank["rank by evidence: finders agreeing,<br/>a printed dimension matching (1%)"]
    clash -- "yes" --> best{"one clearly ahead?<br/>(score gap 0.3)"}
    best -- "yes" --> rank
    best -- "no" --> ai["the AI finder on that crop<br/>(names, never measures)"]
    ai -- "still no" --> q["a question: grouped, with the ids"]
    ai -- "named" --> rank
    rank --> ext["external walls: on the outer outline"]
    ext --> corners["faces to the corners"] --> offer["to_wall_in() -> BIM model validator<br/>(look again: up to 3 rounds)"]
```

### Rules and tolerances

The numbers above are first values, set before any finder is built; each goes into the rules register with its
evidence and is changed only as data, one at a time, with a re-run of the real plans.

### The first finders, ranked by the real-plan run's causes

| Order | What | Real-plan cause it answers (first run, 17 Dec) |
|---|---|---|
| 1 | `FillFinder` and `TwoLineFinder` | F-002 (solid grey), F-009 (two heavy lines), most of F-005 (layered with fill): 0 or almost 0 walls found (P226) |
| 2 | leaf pairing in the resolver | F-007, F-008, F-011: cavity leaves of about 100 mm refused for thickness (P227) |
| 3 | dimension pairing by the dimension line and its ticks, not by number rows | 30 of 34 dimension strings refused (P229) |
| 4 | scale sources that vote (bar, dimensions) | F-013: no text layer, no scale (P228) |

### Tests

| Layer | What it proves | Rule |
|---|---|---|
| (a) each finder alone | the finder finds its style and nothing else, on tiny drawings made by code: one wall, a corner, a wall with an opening, a wall among clutter, and a must-find-nothing case of another style | red first; one test file per finder |
| (b) the Duplex in every style | the same building drawn in each survey style (hatch, fill, two lines, layered, cavity leaves, at an angle) gives the same walls, scored by the frozen score | the style generator is written apart from the finders, from the survey's description, and shares no code with them |
| (c) the real plans | the headline: `tools/real_run.py` on the 8 work-set plans, counts frozen | re-run after every finder; never tuned on the holdout |

### Code map (planned, not built)

| Box | File |
|---|---|
| `Drawing`, `WallCandidate`, `ResolvedWall`, `WallFinder` | `bim/reader/candidates.py` |
| one finder per file | `bim/reader/finders/hatch.py`, `fill.py`, `two_line.py`, `layered.py` |
| the resolver | `bim/reader/resolver.py` |
| `to_wall_in()` and the look-again rounds | `bim/reader/offer.py` (today's) |
| the style generator for test (b) | `bim/styles.py`, apart from `bim/reader/` |

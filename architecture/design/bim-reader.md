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

# BIM reader: drawings in, BIM model out (W1.151, ADR 0094 proposed)

> Where am I: [map](../README.md) → [method](method.md) → [bim](bim.md) → **this page**. Code: `bim/reader/`.
> A new reader for the BIM-model route; the old route (scan, inventory, house) is untouched (Florin, 16 Dec).

```mermaid
flowchart LR
    pdf["plan sheet PDF<br/>(vector)"] --> scale["printed scale<br/>(SCALE 1:100)"]
    pdf --> poche["black-filled shapes<br/>(cut walls, frames, bar)"]
    poche --> pieces["wall pieces<br/>min-area rectangle:<br/>midline, thickness"]
    scale --> pieces
    pieces --> join["join pieces on one line<br/>(across openings)"]
    join --> walls[("walls: axis, thickness, storey<br/>walls.json + walls.ifc")]
```

Plain code first. A model call only where code cannot name something, and then it only names, never measures.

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
1. Scale from the sheet's text (`extract.vectors.scale_of`).
2. Every black-filled path, split into its closed shapes.
3. Each shape: its minimum-area rectangle; a wall piece when the shape fills at least 80% of it and its thickness is
   60 to 600 mm.
4. One PDF path is one wall object: its pieces on one line (parallel within 1 degree, midlines within 10 mm, the same
   thickness within 10 mm) join across the openings between them, however wide; a square piece takes the line it
   sits on; pieces of one path on another line make another wall. (Changed before the reader's first run, after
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

## Increment 3: doors and windows in their host walls (16 Dec)

Key: each opening of a wall cut on the sheet whose body spans the 1.2 m cut (so it leaves a gap in the poche), with
its filling's class; centre = the opening's middle along the host wall's axis, width = its length along it. Level 1:
6 doors, 4 windows; Level 2: 8 doors, 10 windows (8 more windows sit above and below the cut, stacked in the same
openings: no gap of their own). Pass marks: count exact per kind; centre within 50 mm; width within 10 mm; host right.

Method (`bim/reader/openings.py`): an opening is a gap of at least 250 mm between the stretches a wall's shapes cover
along its axis (`Wall.cover`, from step 4). It is a door when a door swing is drawn beside it: a black stroked path of
6 or more segments (the arc comes as short lines), roughly square (sides within 1.33 of each other), its side within
25% of the gap's width or of half of it (a double door), its middle within one gap width of the gap's middle; else a
window. Written to the IFC file as IfcOpeningElement voiding its IfcWall, filled by IfcDoor or IfcWindow with the
width read (no height: a plan does not give one).

Result (green, plain code, $0): Level 1 10 of 10 (6 doors), Level 2 18 of 18 (8 doors); kind right on all; centres
and widths 0.0 mm off; host right; two runs the same bytes.

## Increment 2b-a: wall ends at junction centres (16 Dec; manager's decision, Florin reviews)

2b stopped on corner ownership: where two walls meet, the model gives the corner to one of them (Revit's join), and a
drawing that fills all walls as one shape does not show which. The answer key and the reader now both use the
centre-line convention, as a QS measures a girth: **a wall end at a junction is the point where the two walls'
midlines cross**. Rule, the same words in the test and the code (two separate implementations):

- An end of wall A is at a junction with wall B when B is not parallel to A (more than 30 degrees apart) and the end
  lies within (A's thickness + B's thickness) / 2 + 20 mm of B's midline, measured to B's midline segment stretched
  by half B's thickness + 20 mm at each end. Then the end moves to where A's midline line crosses B's. The nearest
  such B wins. An end with no junction stays at the body's end.
- Butt joint (Level 1) and mitre (Level 2) give the same point, whoever owns the corner.

Pass marks unchanged (count exact, ends 20 mm, thickness 10 mm, two runs the same bytes). This step's mark: both
clean sheets green under the new key; the export sheets stay red until 2b-b (openings) and 2b-c (noise).

Result 2b-a (green on clean sheets): the centre-line key moves 30 wall ends on Level 1 and 38 on Level 2; the reader
(its own implementation, step 6) reads both clean sheets at 0.0 mm ends and thickness, 17/17 and 19/19; doors and
windows still 28/28. Export sheets still red (as expected): 19 and 21 walls read for 17 and 19, ends up to 5.0 m off,
thickness up to 18 mm off: corner squares and the opening-or-two-walls question (2b-b) and the noise (2b-c).

## Increment 2b-c: real noise, then thickness (16 Dec) — stopped

Measured on B-004 P003 (a Revit export), plain code: 2180 axis edges, lean 0.0000 mm at every percentile; the
export sheet's jitter is now that level, 0 mm. Marks stay. Finding: B-004 draws each cut wall as several rectangles
side by side, one per material layer (12.7 to 50.8 mm each, each its own path): neither our sheet styles nor the
reader (pieces 60-600 mm) handle that yet.

Thickness as the median face-to-face distance along a piece: it read the notched party wall 139374 as 0.436 m
against 0.55 m (key and the model's layers), so it failed on a clean sheet and was not committed. Manager's
decision (16 Dec): rule dropped (the measured noise is 0); thickness stays outer face to outer face of the whole wall
body, all layers together, which is what the take-off needs; its test removed.

## Increment 2b-layers: walls drawn as layer strips (16 Dec; manager's decision after 2b-c)

B-004 (a Revit export) draws each cut wall as rectangles side by side, one per material layer, each its own path.
Sheet style `layers` (bim.md) draws the Duplex walls so: each true rectangle of a cut wall cut across its thickness
into 12.7, 50.8, 38.1, 23.3, 10.6 mm strips (B-004's most common), repeated; mitred and notched shapes stay whole.

Reader step 2b, `join_strips` (used by `wall_pieces`): rectangles parallel within 0.5 degree, a long face on a long
face within 2 mm, running side by side for at least half the shorter one, are one wall piece; the piece keeps its
strips' thicknesses face to face (`Piece.layers`), for per-face finishes later. Mark: the layer sheet's joined
pieces equal the clean sheet's (count exact; centre, length, thickness within 2 mm); layers add up to the thickness.
Result: Level 1 26 of 26 pieces, Level 2 32 of 32, all 0.0 mm off; up to 16 strips in one piece.
Not yet: `read_walls` still groups pieces by path (one path, one wall), so walls on the layer sheet are 2b-b's work,
with the walls' layers into walls.json.

## Increment 2b-b: symbols first, walls without paths (16 Dec) — stopped

Tried (not committed; S3 `takeoff/bt-cloud/ifc-target/INC2B-B.md`): long pieces define lines, every black shape in a
line's band is a member, members join across a gap only where a door swing (quarter circle, any segment count) or
window lines mark it. Stopped on a method problem: a lining built as its own wall against another (the Duplex 152 mm
furring face to face with the 493 mm party wall, same length) draws exactly like two layers of one wall, so the strip
join fuses them; the key has two walls. Window marks were not read in the hour (an open bug). The export and layer
sheet cases are xfail with that reason; the committed reader (one path, one wall) still passes the clean sheets.
Open: is a lining a wall of its own in the take-off, or a layer of the wall it stands against?

## Increment 2b-b, second go: linings are layers; every cluster kept; window marks (16 Dec; manager's decisions)

Rules, written before the code (test and reader each implement them on their own):
- **A lining is a layer.** Walls side by side, parallel (within 1 degree), their faces touching or overlapping (gap
  2 mm or less) and running together for at least half the shorter one, are one wall: its axis the midline of their
  joint outline, its thickness that outline's width, its layers the parts' thicknesses in order across it (from one
  face to the other: the side each part sits on). A partition with its own gap from other walls stays its own wall.
  The take-off measures a lining as its own item from the layer list (manager, 16 Dec; Florin reviews).
- **Every cluster is kept** that holds at least 2 m of wall and one wall at least 1.5 m long (the scale bar's 1 m
  blocks hold none; a detached store does); never only the largest.
- **Window marks** are tested on one window first (a unit test), then the reader reruns on all three styles.

Second go, stopped (S3 `takeoff/bt-cloud/ifc-target/INC2B-B.md`): the key fuses linings (Level 1 17 -> 13, Level 2
19 -> 17, checked by name). The attempt (not committed) found the window bug (PyMuPDF gives frame lines as quads; the
stroke reader dropped them) and read windows again, but its fusion groups and the key's did not match, partitions'
junctions moved with the fused walls, and window marks were too generous: L1 7 of 13 walls off the marks, L2 13 of 17.
The walls test and the two unit tests are xfail with that reason until the reader fuses.

## First real sheet: B-004 P003, today's committed reader (16 Dec)

No reader change (manager's order). Key: every IfcWall of storey 03 the 1.2 m cut passes through (335), every door
(47) and window (19); sheet mapped to the model by W1.146's registration (room centroids, mean residual 0.12 m).
Harness and overlays: S3 `takeoff/bt-cloud/ifc-target/REAL-P003.md`.

| | result |
|---|---|
| Read walls on a model wall | 140 / 146, 97% of read length |
| Model walls covered within 10% / 25% / 50% | 132 / 147 / 153 of 335 (39% / 44% / 46%) |
| Model wall length covered | 324.8 / 495.7 m = 66% |
| Doors / windows found | 0 / 47, 0 / 19 |

Where it breaks, by cost: (1) stud partitions drawn as two 12.7 mm boards round an empty cavity: 69 of 78 missed,
110 m, 22% of all wall length; (2) openings: none, because they are looked for as gaps inside one path and every
strip here is its own path; (3) linings as thin strips: 97 of 206 missed but only 26 m; (4) a few internal and
external walls, 16 m; (5) 6 false reads, 18.6 m. Coordinate noise: none.

The harness is in the repo (16 Dec): `python -m bim.realcheck IFC PDF REGISTRATION --storey 03`, and the opt-in test
`tests/test_bim_real.py` (marker `bim_real`, files via `BT_BIM_REAL`) pins the key (335 walls, 47 doors, 19 windows,
78 stud partitions by count and id hash) and the first number as a floor (132 within 10%, 324.8 m covered).
Correction to cause (1): the stud partitions are not two boards round an empty cavity; P003 draws each as five
black strips touching side by side (12.7, 12.7, 50.8, 12.7, 12.7 mm = 101.6 mm), each its own path, each under the
60 mm piece size. The layer join of 2b-layers would read them; read_walls does not use it yet.

## Stud partitions on P003 (16 Dec) — stopped

Pass marks (red bee90df): 60 of 78 partitions or more (ends within 50 mm after the centre-line rule, thickness
within 10 mm), no new false reads over 1 m. Tried (not committed; S3 `ifc-target/REAL-P003-PARTITIONS.md`): join
layer strips across paths before grouping walls. Real sheet before -> after: walls within 10% 132 -> 213 of 335;
length covered 66% -> 82%; false reads 6 -> 5 (over 1 m: 2 -> 2); partitions 0 -> 33 of 78. Stopped: 33 is under
60 (ends 50-300 mm off on 34; the registration from room centroids is good to 0.12 m, too coarse for a 50 mm mark),
and the change breaks the clean sheets' doors and windows (a party wall and its lining touch there, so their paths
join). The partition test is a strict xfail with that reason. Next: register the sheet on the walls themselves.

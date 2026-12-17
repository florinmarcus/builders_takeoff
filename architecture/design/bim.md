# BIM model: plans drawn from a BIM model (W1.151, ADR 0094)

> Where am I: [map](../README.md) → **this page**. Code: `bim/`. Status: stage 1, step 1 of
> the full-circle test. Words: **BIM model** = objects that know what they are; **IFC file** = the format it is
> saved in ([domain model](domain-model.md), glossary); **the AI** = Claude reading drawings.
>
> The route (ADR 0094, decisions 5, 8, 9): code first at every level (job, page, drawing, BIM model), the
> AI only labels what code cannot, and the BIM model is always valid: every add is checked and refused with a
> reason. This page is the test bed (BIM model to plans to sheets); the reader is [bim reader](bim-reader.md). The BIM
> model's add contract and wall checks 1 to 7: [bim model](bim-model.md) (W1.161 part A). Not built yet, no design
> doc: the rest of its validator (W1.159) and quantities from the BIM model (W1.160).
> Next: step 1 of the full circle (W1.161; ADR 0094 decision 10): code draws the Duplex ground floor as drawings
> that look like a firm's (D3), the reader reads its external walls, the comparer scores them (D12). What a firm's
> drawings look like (kinds, scales, wall styles) is in the [drawing survey](drawing-survey.md) (W1.162, D16).

```mermaid
flowchart LR
    ifc[("BIM model<br/>(IFC file)")] --> draw["storey_plans<br/>IfcOpenShell draw,<br/>cut 1.2 m above the storey"]
    draw --> plan["one plan per storey<br/>shown: GlobalId -> cut / symbol / above / below"]
    draw -. "objects IfcOpenShell leaves off" .-> ours["our outline<br/>(convex hull, y flipped)"] --> plan
    plan --> test{"test: every room, wall,<br/>door, window of the storey<br/>is on its plan"}
```

## What it does

`bim.plans.storey_plans(model)` draws one floor plan per storey with IfcOpenShell's drawing module (the same
serializer as IfcConvert), cut at 1.2 m above the storey, and records how each object is shown:

| Mark | Meaning | Drawn as |
|---|---|---|
| `cut` | the cut passes through it; a room's outline and number | solid (IfcOpenShell, or our outline when it leaves the object off) |
| `symbol` | IfcOpenShell draws only a symbol (a door swing at floor level) | IfcOpenShell's symbol |
| `above` | its body is wholly above the cut (Florin, 16 Dec, option b) | our outline, dashed; IfcOpenShell's symbol for it removed |
| `below` | its body is wholly below the cut | our outline, solid |

Our outline is the convex hull of the body seen from above, placed with the storey's `matrix3` and the y flip that
matrix leaves out (checked: our outline of each wall IfcOpenShell cuts matches its drawing within 1 mm on paper).

## The test (on demand)

`tests/test_bim_plans.py`, marker `bim` (deselected by default): `uv sync --group bim`, then `uv run pytest -m bim`
(about 2 minutes). Input: the public Duplex Apartment model (buildingSMART community, CC BY 4.0), fetched at test time
from a pinned commit, sha256 checked, cached outside git. The answer key is read from the BIM model by containment:
Level 1 holds 10 rooms, 21 walls, 8 doors, 4 windows; Level 2 holds 10, 25, 8, 18.

Step 1 history (16 Dec): three cuts (0.6, 1.2, 2.0 m) missed 10 walls near the ceiling (S3
`takeoff/bt-cloud/ifc-target/STAGE1-STEP1.md`). Florin chose: one cut at 1.2 m, everything above it dashed, as a test,
red first. Red (commits eb2c6e1, 73ac44d): 22 objects missing (14 wholly above the cut; 8 Level 2 windows that run
down from Level 1, left off every plan by IfcOpenShell). The pinned key: 6 (Level 1) and 8 (Level 2) objects lie
wholly above the cut. Green: all 7 tests pass; Level 2 shows 57 cut, 12 above, 7 symbol, 4 below.

## Dependencies

Group `bim`: `ifcopenshell==0.8.4` (LGPL-3.0, used as a library). 0.9.0's draw module fails (an SVG class lookup on
a raw pointer), so the version is pinned.

## Stage 1, step 2: sheets, the reader, the comparer (16 Dec)

```mermaid
flowchart LR
    plan["storey plan<br/>(step 1)"] --> sheet["bim.sheets.sheet<br/>A1, 1:100, title,<br/>printed scale, 0-5 m bar"]
    sheet --> pdf["sheet PDF (vector)<br/>Chromium, or PyMuPDF in tests"] --> reader["bim.reader.read_walls<br/>Wall: axis, thickness (m)"]
    plan --> key["bim.sheets.sheet_key<br/>objects on the sheet (mm)"]
    reader -. "Wall to bim.compare.Found<br/>not built yet" .-> cmp["bim.compare<br/>object by object, bands"]
    key --> cmp
```

Solid: built and tested. Dashed: not built yet. Nothing makes a `bim.compare.Found` today: the reader returns
`Wall` objects in sheet metres (y down), the comparer reads wall runs in sheet mm; the step that turns one into the
other is not written. The reader's own test checks its walls against the answer key directly
([bim reader](bim-reader.md)).

- `bim.sheets.sheet(plan)`: the A1 sheet as SVG. Style fixed before any reader ran: cut walls black (Revit poche,
  as on B-004), room labels as IfcOpenShell prints them, objects above the cut dashed. Changed for the BIM reader
  (16 Dec, [bim reader](bim-reader.md)): the style is written inline on every path and text (PyMuPDF ignores a
  `<style>` sheet), and only cut walls are filled; cut windows, doors, stairs are outlined, as architects draw (the
  first sheets filled every cut object, and a 4.8 m door frame read as a wall).
- `bim.sheets.sheet_key(model, plan)`: each room, wall, door and window of the storey on the sheet (mm). A room's
  point is its printed label; its area is its outline as drawn (the Duplex hallways' bodies give a footprint of 0).
- `bim.compare`: rooms by the found shape holding the label point, banded by area; walls by the share of their axis
  a found run lies beside (parallel within 15 degrees, within 300 mm); doors and windows by a door arc within 1 m.
  Bands as ADR 0074. Standard library only; tests in the default suite (`tests/test_bim_compare.py`).

Step 2 result (S3 `takeoff/bt-cloud/ifc-target/STAGE1-STEP2.md`): 2a sheets pass (both sheets: 10/10 room numbers
in the text layer, the scale printed, black fills). 2b stopped: the old route's page reader ran (2 drawing pages);
its wall picture found no walls on either sheet; its wall runs did not run (they needed an AI step this baseline
left out). The old route was removed by ADR 0095; the BIM reader (`bim/reader/`) replaces it. Stop rule: the room finder and the comparison were not run.

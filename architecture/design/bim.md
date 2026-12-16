# BIM model: plans drawn from a BIM model (W1.151, ADR 0094 proposed)

> Where am I: [map](../README.md) → [method](method.md) → **this page**. Code: `bim/`. Status: stage 1, step 1 of
> the full-circle test. Words: **BIM model** = objects that know what they are; **IFC file** = the format it is
> saved in ([domain model](domain-model.md), glossary).

```mermaid
flowchart LR
    ifc[("BIM model<br/>(IFC file)")] --> draw["storey_plans<br/>IfcOpenShell draw,<br/>cut 1.2 m above the storey"]
    draw --> plan["one plan per storey<br/>shown: GlobalId -> cut"]
    plan --> test{"test: every room, wall,<br/>door, window of the storey<br/>is on its plan"}
```

## What it does

`bim.plans.storey_plans(model)` draws one floor plan per storey with IfcOpenShell's drawing module (the same
serializer as IfcConvert), cut at 1.2 m above the storey, and records how each object is shown:

| Mark | Meaning | Drawn as |
|---|---|---|
| `cut` | the cut passes through it; a room's outline and number | solid (IfcOpenShell) |

Next step, not built yet (the test is red on it): objects the drawing leaves off get drawn by our code, dashed when
wholly above the cut (Florin's option b), solid when the cut passes through them or they lie below it.

## The test (on demand)

`tests/test_bim_plans.py`, marker `bim` (deselected by default): `uv sync --group bim`, then `uv run pytest -m bim`
(about 80 s). Input: the public Duplex Apartment model (buildingSMART community, CC BY 4.0), fetched at test time
from a pinned commit, sha256 checked, cached outside git. The answer key is read from the BIM model by containment:
Level 1 holds 10 rooms, 21 walls, 8 doors, 4 windows; Level 2 holds 10, 25, 8, 18.

Step 1 history (16 Dec): three cuts (0.6, 1.2, 2.0 m) missed 10 walls near the ceiling (S3
`takeoff/bt-cloud/ifc-target/STAGE1-STEP1.md`). Florin chose: one cut at 1.2 m, everything above it dashed (not built
yet). Today the test is red: 22 objects missing (14 wholly above the cut; 8 Level 2 windows that run down from
Level 1, left off every plan by the drawing). The pinned key also says 6 (Level 1) and 8 (Level 2) objects lie wholly
above the cut.

## Dependencies

Group `bim`: `ifcopenshell==0.8.4` (LGPL-3.0, used as a library). 0.9.0's draw module fails (an SVG class lookup on
a raw pointer), so the version is pinned.

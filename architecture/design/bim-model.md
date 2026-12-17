# BIM model: the gate, its add contract and its checks (W1.161, ADR 0094)

**What this page is for:** the detail of the gate, stages 4 to 6 of
[the life cycle of one element](bim.md#the-life-cycle-of-one-element): what a reader offers, what the gate checks,
what it answers. Read [the route's entry page](bim.md) first.

> Where am I: [map](../README.md) → [bim](bim.md) → **this page**. Code: `bim/bimmodel/`. Status: part A of
> full-circle step 1 (ADR 0094 decision 10, D17, D18): the add contract and hard checks 1 to 7 for the external walls
> of one storey. Built and tested on tiny buildings drawn by code. Not built yet: the reader feeding it (part B),
> doors, windows, rooms, internal-wall rules, saving the checked BIM model as an IFC file (P221).

The BIM model is always valid (ADR 0094 decision 5). Every element goes in through one API. Plain code checks each
add; an add that breaks a rule is refused with a reason, and the BIM model stays exactly as it was. One validator
for this state, owned by the BIM model ([ADR 0067](../../decisions/0067-code-guidelines-and-early-validation.md)).
No AI, no file, no network: domain code only ([code guidelines](code-guidelines.md), layer "Domain").

This diagram shows the inside of the gate: a reader's add call goes through the contract checks, then the element's
own checks, and comes back accepted (with an id) or refused (with a reason); a refused add changes nothing. From
`close_storey` on it shows the storey-done call, which runs the whole-storey checks 1 and 5. A worked example with real numbers is
on [the entry page](bim.md#a-worked-example-three-answers-from-the-gate).

```mermaid
flowchart LR
    reader["a reader<br/>(part B, not built)"] -- "WallIn / DimensionString<br/>geometry in metres + source" --> add["BimModel.add_wall<br/>BimModel.add_dimensions"]
    add --> contract{"contract checks<br/>source, numbers,<br/>storey open"}
    contract -- "fails" --> refused["Refused<br/>rule id, numbers,<br/>nearby ids, hint"]
    contract --> rules{"element checks<br/>6, 2, 3, 4 (walls)<br/>7 (dimensions)"}
    rules -- "fails" --> refused
    rules -- "passes" --> accepted["Accepted<br/>id: W1, W2 ... / D1 ..."]
    accepted --> state[("BIM model<br/>always valid")]
    refused -. "BIM model unchanged;<br/>the reader looks again (D9, D10)" .-> reader
    state --> close["BimModel.close_storey"] --> storey{"storey checks<br/>1 loop, 5 area"}
    storey -- "fails" --> refused
    storey -- "passes" --> closed["Accepted: storey closed<br/>no more walls on it"]
```

## What goes in

All geometry is in metres, on the storey's plan: x east, y north, the storey's own origin.

| Input | Fields | Notes |
|---|---|---|
| `Source` | `drawing` (its number or name), `page` (1-based), `how` (how it was measured, in words) | required on every add (rule 4: every quantity has a source) |
| `WallIn` | `storey`, `face_a` and `face_b` (each a line: two points), `external` (yes/no), `source`, `printed_length` (metres, or none) | the two face lines, as a reader sees them on a plan. Faces may run either way; code turns `face_b` to run as `face_a` does |
| `DimensionString` | `storey`, `overall` (metres), `chain` (the parts, metres, in order), `source` | one printed overall dimension and the chain of parts printed beside it |

From the faces code derives the wall's **axis**: each end is the midpoint of the two faces' matching ends (at a
mitred corner that is the centreline corner), and its **thickness**: the mean distance from `face_b`'s two ends to
`face_a`'s line.

## What comes back

Each call returns one of two answers. It never raises for a bad building; it raises only for a programming error
(a wrong type).

| Answer | Fields |
|---|---|
| `Accepted` | `id`: `W<n>` for a wall, `D<n>` for a dimension string, the storey's name for a closed storey |
| `Refused` | `rule` (an id below), `message` (one plain sentence), `numbers` (name to value, metres or m2 or degrees), `nearby` (ids of elements within 1 m, nearest first, at most 5), `hint` (what to look at again) |

- **Unchanged after a refusal.** A refused add leaves every element, id counter and storey state as before
  (`BimModel.snapshot()` is equal before and after).
- **Ids are stable.** Counted per BIM model in add order; a refusal uses no number. The same adds in the same order
  give the same ids. An id never changes and is never reused.
- **Order of checks.** Contract first, then the element's checks in the order of the table below; the first rule
  broken is the one refused (one reason at a time, D9).

## The rules and their tolerances (written before the code)

| Id | D17 | When | Rule | Tolerance | Numbers in the refusal |
|---|---|---|---|---|---|
| `source-missing` | - | every add | drawing, page (1 or more) and how measured are all given | - | - |
| `bad-geometry` | - | every add | every number finite; each face at least 10 mm long; thickness above 0; a dimension string has 2 or more parts, all above 0 | - | the bad value |
| `storey-closed` | - | every add | no wall or dimension string is added to a closed storey | - | - |
| `faces-parallel` | 6 | add wall | the two faces are parallel, and the thickness is steady along the wall | angle 0.5 degrees; thickness at the two ends differs by 5 mm or less | `angle_deg`, `thickness_start`, `thickness_end` |
| `thickness` | 2 | add wall | thickness 100 to 600 mm, ends included | - | `thickness`, `min`, `max` |
| `printed-length` | 3 | add wall, when `printed_length` is given | the axis length matches the printed dimension | 1% of the printed length | `measured`, `printed`, `diff_pct` |
| `no-crossing` | 4 | add wall | the new wall's axis crosses no other wall's axis on the storey, and the new wall does not lie on another (parallel, their bodies overlap) | a point within 10 mm of a wall's end is a join, not a crossing (corner and T joins pass); parallel is within 0.5 degrees; bodies overlap when the axes are closer than half the two thicknesses added, less 1 mm, along more than 10 mm | `x`, `y` (the crossing), or `gap`, `overlap` |
| `chain-sum` | 7 | add dimension string | the chain's parts add up to the overall dimension | 1 mm per part (each part printed to the mm) | `chain_sum`, `overall`, `diff` |
| `walls-close` | 1 | close storey | the storey's external walls make one loop: at least 3 walls, each axis end meets exactly one other external wall's end, and all are in one loop | ends meet within 10 mm | `x`, `y` of a free end and `gap` to the nearest other end, or `loops`, `walls` |
| `footprint-area` | 5 | close storey | the area inside the loop of external wall axes is positive and sane | 10 to 2,000 m2 | `area`, `min`, `max` |

Why checks 1 and 5 wait for `close_storey`: one wall cannot close a loop, and the walls arrive one by one. The
reader adds every external wall of a storey, then closes it. A refused close leaves the storey open and unchanged,
so the reader can add a missing wall and close again. Once closed, the storey takes no more walls (`storey-closed`).

Rule 4 runs on every wall of the storey, external or not; rules 1 and 5 look at external walls only.

## Choices made here (open to the manager)

- **Faces in, not an axis.** Check 6 needs two faces to test; an axis and a thickness would pass it by construction.
- **Footprint on the axes.** Check 5 uses the centreline loop, as the loop check does. The outer-face area is larger
  by about half a thickness times the perimeter; both are far inside 10 to 2,000 m2 for a house.
- **Printed length against the axis.** Check 3 compares the axis length. A printed external dimension is often to the
  outer face; the reader must turn it into an axis length (say so in `source.how`) before it adds. Parking lot P222.
- **Dimension strings are kept** in the BIM model as evidence (ids `D<n>`), not tied to a wall yet. Parking lot P222.

## Tests

`tests/test_bim_model.py`, default suite, standard library only. Buildings drawn by code: a 10 x 8 m box of four
external walls, 300 mm thick, mitred corners, then broken on purpose. Each of checks 1 to 7 has a pass test and
must-refuse tests that assert the rule id and its numbers; the contract tests assert the refusal's shape, the
unchanged state after every refusal, and stable ids.

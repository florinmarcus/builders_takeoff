# Roofs in the BIM model: slopes, true area, sides (W1.330)

**Purpose:** what a roof is in the BIM model, the checks on it, and the quantities read from it. How a roof is read off drawings: [the drawing reader, roofs](bim-reader-job.md#roofs).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim model](bim-model.md) → **this page**. Code: `bim/bimmodel/roof_elements.py` (what is held),
> `roof_adds.py` (the adds, a part of `BimModel`), `roof_rules.py` (the checks), `roof_quantities.py`. Why it is so: [ADR 0145](../../decisions/0145-a-roof-is-flat-slopes-picked-by-line-id.md).

A roof is flat slopes. Each has an outline **on plan**, a pitch, and sides that each have a kind. The true area is worked out, never offered.

```mermaid
flowchart LR
    r["add_roof<br/>name, outline on plan"] --> p["add_roof_part, one by one:<br/>slope, flat, dormer, chimney"]
    p --> c{"checks on the part"}
    c -- "Refused: rule, hint" --> p
    c -- "Accepted: S1, S2 ..." --> cl["close_roof"]
    cl --> d{"checks on the whole roof:<br/>covered, sides shared,<br/>slopes meet"}
    d -- "Refused" --> p
    d -- "Accepted, or accepted<br/>with a question held" --> q["slope areas,<br/>lengths by kind"]
```

## What it holds

```mermaid
erDiagram
    ROOF ||--|{ ROOF_PART : "is made of"
    ROOF_PART ||--|{ ROOF_SIDE : "has, in order"
    ROOF_PART |o--o{ ROOF_PART : "a dormer carries its own slopes"
    ROOF {
        string name
        loops outline "metres on plan; one loop or more"
        string question "set when it was closed with a doubt"
    }
    ROOF_PART {
        string id "S1, S2 ..."
        string kind "slope, flat, dormer, chimney"
        Value pitch "degrees; a slope only"
        string on "the dormer it is on, or none"
        string basis "of the outline"
    }
    ROOF_SIDE {
        points start_end "on plan"
        string kind "ridge, hip, valley, eaves, verge, top, other"
    }
```

| Side | What it is | Level? | Shared by two slopes? |
|---|---|---|---|
| ridge | the level top line where two slopes fall away from each other | yes | yes |
| hip | a sloping line; both slopes fall away from it | no | yes |
| valley | a sloping line; both slopes fall to it | no | yes |
| eaves | the level bottom line, at the edge of the roof or at its gutter | yes | no |
| verge | the sloping end of a slope at a gable or a parapet | no | no |
| top | the level top line against a flat roof or a wall | yes | no |
| other | anything else: a side against a wall or a flat roof, a foot on a flat roof, a line where the pitch changes | not known | no |

- **Slopes and flats lie side by side** and cover the outline. **A dormer or a chimney stands over them:** what it covers comes off the slope under it. A dormer's own slopes say which dormer they are `on`.
- **Which way a slope falls** comes from its level sides: square to them, down to the eaves, away from the ridge or the top. So no direction is offered.
- **A pitch is a `Value`**, in degrees: `dimensioned` (printed), `scaled` (a line measured on a section or an elevation), `calculated` (from the slope beside it), or `missing` with a question.
  Never a usual pitch ([principle 4](../ARCHITECTURE.md#principles)).

<a id="roof-checks"></a>
## The checks

The first rule broken is the one refused, in this order. After the contract rules (`source-missing`, `bad-geometry`, `basis-unanswered`, [the table](bim-model.md#rules-and-tolerances-written-before-the-code)):

| Id | When | Rule | Tolerance |
|---|---|---|---|
| `roof-twice`, `roof-unknown`, `roof-closed` | add roof; add part, close | one roof of a name; it is held; it is open | - |
| `roof-part-on` | add part | `on` names a dormer held on this roof, and the part lies in it | 0.05 m2 |
| `slope-pitch` | add a slope | the pitch is there, or missing with a question; 5 to 75 degrees. Less is a flat roof, more is a wall | ends included |
| `slope-level` | add a slope | it has a level side, and its level sides run the same way | 2 degrees |
| `side-kind` | add a slope | it falls away from its ridges, hips and tops, and down to its valleys and eaves | a fall within 2 degrees of along the side is neither: refused |
| `parts-overlap` | add part | a slope or flat lies over no other one of its level (the roof, or the same dormer) | 0.05 m2 |
| `roof-cover` | close | slopes and flats cover the outline and stay in it | 1% of the outline, or 0.5 m2 if that is more |
| `sides-shared` | close | a ridge, hip or valley has another slope on its far side that says the same. On a dormer, one along the dormer's outline is shared with the slope under it | 5% of its length, or 0.3 m if that is more |
| `slopes-meet` | close | along a shared side both slopes rise the same. Not judged where a pitch is missing or assumed | 2 degrees of pitch |

**A doubt that stays is asked, not hidden.** `close_roof(name, question)` with a question the BIM model holds accepts what `roof-cover` and `sides-shared` would refuse; every total of that roof is then `assumed`, with
that question. `slopes-meet` has no such way: the reader marks the pitch of every slope in the clash `assumed`, with one question, because code cannot tell which is wrong.

**What takes area off brings its doubt**: a slope under an `assumed` chimney has an `assumed` area. **Nothing read is not nought**: a roof closed with a question that holds no slope has `missing` totals, its flat area too when it holds no flat.

<a id="over-a-hip"></a>
**Why `slopes-meet` matters.** Two slopes that meet at a hip fix each other's pitch: the hip's direction on plan and one pitch give the other. So a wrong pitch does not go in quietly, and a pitch that is on no sheet can be
worked out (`pitch_beside`) from the slope next to it:

> tan(pitch B) = tan(pitch A) x (how far the side runs down A's fall) / (how far it runs down B's fall)

The eaves may be at two levels; the side must be where the two slopes truly meet. When the reader takes that as sure, and when it asks: [the reader](bim-reader-job.md#roof-pitch-over-a-hip).

<a id="roof-quantities"></a>
## The quantities

`bim/bimmodel/roof_quantities.py`, read only, each a `Value`:

| Quantity | How |
|---|---|
| `slope_plan_area(model, id)` | the area in its outline, less what dormers and chimneys cover |
| `slope_area(model, id)` | plan area / cos(pitch) |
| `side_length(model, id, n)` | hypot(length on plan, rise along the side); the rise is tan(pitch) x how far the side runs down the fall |
| `roof_totals(model, name)` | slope area, plan area, flat area, and the true length of each kind of side. A shared side counts once |

The basis is `calculated`; the weakest input wins, `missing` first, then `assumed`. A dormer with none of its own slopes is in no total: the reader asks.

**Not here:** tiles, battens, timbers, gutters, laps; what a flat roof is made of; the NRM mapping. A gable wall's area still waits for its roof ([bim model](bim-model.md#storeys-and-wall-heights-w1207)).

## Tests

`tests/test_bim_roof.py`, drawn by code, invented sizes: a gable roof, a hipped one, one with two pitches, an L with a valley, a flat top, a dormer with its own slopes, a chimney; then each broken on purpose, one test a rule.

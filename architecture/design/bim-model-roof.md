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
    ROOF ||--o{ ROOF_PART : "is made of"
    ROOF_PART ||--|{ ROOF_SIDE : "has, in order"
    ROOF_PART |o--o{ ROOF_PART : "a dormer carries its own slopes and flats"
    ROOF {
        string name
        loops outline "metres on plan; one loop or more"
        string basis "of the outline"
        string question "the doubt on the outline, or none: set at add_roof"
        bool closed "set at close_roof"
        string closed_with "the question it was closed with, or none: set at close_roof"
        string room "a ceiling only: whose it is"
        list cut "a ceiling only: openings that rise above it, each with its question"
    }
    ROOF_PART {
        string id "S1, S2 ..."
        string kind "slope, flat, dormer, chimney"
        Value pitch "degrees; a slope only"
        string on "the dormer it is on, or none"
        string basis "of the outline"
        string question "the doubt on the outline, or none"
        list heights "a ceiling only: how high it is along a line"
    }
    ROOF_SIDE {
        points start_end "on plan"
        string kind "ridge, hip, valley, eaves, verge, top, other"
    }
```

The roof and each part also keep their `source`, as every add does. What says "a ceiling only": [sloping ceilings](bim-model-ceiling.md#what-it-adds-to-a-roof).

| Side | What it is | Level? | Shared by two slopes? |
|---|---|---|---|
| ridge | the level top line where two slopes fall away from each other | yes | yes |
| hip | a sloping line; both slopes fall away from it | no | yes |
| valley | a sloping line; both slopes fall to it | no | yes |
| eaves | the level bottom line, at the edge of the roof or at its gutter | yes | no |
| verge | the sloping end of a slope at a gable or a parapet | no | no |
| top | the level top line against a flat roof or a wall | yes | no |
| other | anything else: a side against a wall or a flat roof, a foot on a flat roof, a line where the pitch changes | not known | no |

- **Slopes and flats lie side by side** and cover the outline. **A dormer or a chimney stands over them:** what it covers comes off the slope or flat under it. A dormer's own slopes and flats say which dormer they are `on`.
- **Which way a slope falls** comes from its longest level side (ridge, eaves or top): square to it, down to the eaves, away from the ridge or the top. So no direction is offered.
- **A pitch is a `Value`**, in degrees: `dimensioned` (printed), `scaled` (a line measured on a section or an elevation), `calculated` (from the slope beside it); `assumed`, or `missing` with no number, each with a question.
  Never a usual pitch ([principle 4](../ARCHITECTURE.md#principles)).

<a id="roof-checks"></a>
## The checks

The first rule broken is the one refused. Each call has its own order (`roof_adds.py`):

| Call | Order |
|---|---|
| `add_roof` | `source-missing`, `bad-geometry`, `roof-twice`, `basis-unanswered` |
| `add_roof_part` | `source-missing`, `roof-unknown`, `roof-closed`, `plane-heights` (a roof's part has [no heights](bim-model-ceiling.md#the-checks)), `bad-geometry`, `basis-unanswered`, `roof-part-on`, `slope-pitch`, `slope-level`, `side-kind`, `parts-overlap` |
| `close_roof` with no question | `roof-unknown`, `roof-closed`, `roof-cover`, `sides-shared`, `slopes-meet` |
| `close_roof` with a question | `roof-unknown`, `roof-closed`, `basis-unanswered` (the question must be held), `slopes-meet` |

`source-missing` and `basis-unanswered` are [the contract's](bim-model.md#rules-and-tolerances-written-before-the-code). The rules on a roof:

| Id | When | Rule | Tolerance |
|---|---|---|---|
| `bad-geometry` | add roof, add part | a roof has a name and an outline, not `missing`; a part's kind and its sides' kinds are from the sets above; its sides run on from each other; a slope has a pitch (a number, or `missing` with none), no other part has one; every loop has 3 finite corners or more, does not touch or cross itself, and has an area | 1 mm; 0.05 m2 |
| `roof-twice`, `roof-unknown`, `roof-closed` | add roof; add part, close | one roof of a name; it is held; it is open | - |
| `roof-part-on` | add part | only a slope or a flat is `on` a dormer; the dormer is held on this roof, and the part lies in it | 0.05 m2 |
| `slope-pitch` | add a slope | a pitch with a number is 5 to 75 degrees. Less is a flat roof, more is a wall | ends included |
| `slope-level` | add a slope | it has a level side, and its level sides run the same way | 2 degrees |
| `side-kind` | add a slope | it falls away from its ridges, hips and tops, and down to its valleys and eaves | a fall within 2 degrees of along the side is neither: refused |
| `parts-overlap` | add part | a slope or flat lies over no other slope or flat of its level (the roof, or the same dormer). A dormer or chimney lies over no other dormer or chimney | 0.05 m2 |
| `roof-cover` | close | slopes and flats cover the outline and stay in it. A dormer's own do not count, and a dormer or chimney past the outline is not refused | each way 1% of the outline, or 0.5 m2 if that is more |
| `sides-shared` | close | along a slope's ridge, hip or valley, other slopes have a side of the same kind on the same line. For a slope on a dormer, what runs along the dormer's outline counts as shared with the slope under it | not shared: 5% of its length, or 0.3 m if that is more; one line: 0.02 m |
| `slopes-meet` | close | along a shared hip or valley both slopes rise the same. A ridge is level, so it says nothing. Not judged where a pitch is missing or assumed | 2 degrees of pitch |

**A doubt that stays is asked, not hidden.** `close_roof(name, question)` with a question the BIM model holds does not run `roof-cover` and `sides-shared`: [the reader](bim-reader-job.md#roof-part-not-held) asks them itself wherever a side is missing or a part is not held, and puts a gap in the cover, and each part that is not held, into that question. Every total of that roof is then `assumed`, also where nothing was wrong, or
`missing` where a part of it is. It names one question: the outline's own where that is `assumed`, else the one it was closed with; a `missing` total names the question on what is missing. `slopes-meet` has no such way: the reader marks the pitch of every slope in the clash `assumed`, with one question, because code cannot tell which is wrong.

**What takes area off brings its doubt**: a slope under an `assumed` chimney or dormer has an `assumed` area. **Nothing read is not nought**: a roof closed with a question that holds no slope has `missing` slope area, plan area and lengths, and its flat area is `missing` too when it holds no flat.

<a id="over-a-hip"></a>
**Why `slopes-meet` matters.** Two slopes that meet at a hip or a valley fix each other's pitch: the line's direction on plan and one pitch give the other. So a wrong pitch does not go in quietly, and a pitch that is on no sheet can be
worked out (`pitch_beside`) from the slope next to it:

> tan(pitch B) = tan(pitch A) x (how far the side runs down A's fall) / (how far it runs down B's fall)

The eaves may be at two levels; the side must be where the two slopes truly meet. When the reader takes that as sure, and when it asks: [the reader](bim-reader-job.md#roof-pitch-over-a-hip).

<a id="roof-quantities"></a>
## The quantities

`bim/bimmodel/roof_quantities.py`, read only. Every number is a `Value`:

| Quantity | How |
|---|---|
| `slope_plan_area(model, id)` | of a slope or a flat: the area in its outline, less what dormers and chimneys cover, but for the dormer it is `on` |
| `slope_area(model, id)` | of a slope: plan area / cos(pitch) |
| `side_length(model, id, n)` | of a slope's side: a ridge, eaves or top is its length on plan and needs no pitch; any other, hypot(length on plan, rise along the side), and the rise is tan(pitch) x how far the side runs down the fall |
| `roof_totals(model, name)` | of a closed roof only (an open one is a programming error, `ValueError`): the slopes' true area, their plan area, the flat area, and the true length of each kind of slope side. A ridge, hip or valley two slopes share counts once |

The basis is `calculated`; the weakest input wins, `missing` first, then `assumed`, `read by eye` and `said by the estimator`. A dormer with none of its own slopes or flats takes its area off and gives none back: the reader holds it `assumed` and asks.

**A room's sloping ceiling** is held with the same objects, plus heights: [its own page](bim-model-ceiling.md).

**Not here:** tiles, battens, timbers, gutters, laps; what a flat roof is made of; the NRM mapping. A gable wall's area still waits for its roof ([bim model](bim-model.md#storeys-and-wall-heights-w1207)).

## Tests

`tests/test_bim_roof.py`, drawn by code, invented sizes: a gable roof, a hipped one, one with two pitches, two slopes that meet in a valley, a flat top, a dormer with its own slopes, a chimney; then each rule broken on purpose. Not tested: a dormer or chimney over another (P560).

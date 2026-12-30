# Sloping ceilings in the BIM model: planes, true area, the walls under them (W1.412)

**Purpose:** what a sloping ceiling is in the BIM model, the checks on it, and the areas read from it. Not here: how it is read off drawings (a later piece).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim model](bim-model.md) → [roofs](bim-model-roof.md) → **this page**. Code: `bim/bimmodel/ceiling_planes.py` (heights of a plane),
> `ceiling_rules.py` (the checks), `ceiling_quantities.py` (the areas); held by `roof_adds.py` and `roof_elements.py`. Built on drawn cases only: nothing offers such a ceiling yet, so no list has one.
> Why it is so: [ADR 0193](../../decisions/0193-a-sloping-ceiling-is-a-roof-seen-from-inside.md) (proposed).

**A sloping ceiling is a roof seen from inside, plus heights.** It is held with the roof's own objects (`Roof`, `RoofPart`, `RoofSide`) and checked by the roof's own rules. New are only: the room it belongs to, and how high each part is. No second geometry.

```mermaid
flowchart LR
    room["a room held, its ceiling 'sloping'"] --> a["add_ceiling<br/>outline = the room's own"]
    a --> p["add_roof_part, one by one:<br/>slope, flat, dormer,<br/>each with its heights"]
    p --> c{"checks on the part"}
    c -- "Refused: rule, hint" --> p
    c -- Accepted --> cl["close_roof"]
    cl --> d{"checks on the whole:<br/>covers the room,<br/>planes close"}
    d -- Refused --> p
    d -- Accepted --> q["ceiling, true area;<br/>each wall side up to the slope, gross and net;<br/>dormer cheeks"]
```

## What it adds to a roof

| Field | On | What |
|---|---|---|
| `room` | `Roof` | the room's id. None: a roof |
| `cut` | `Roof` | the openings that rise above the ceiling, each with its question |
| `heights` | `RoofPart` | one or more `HeightAt(line, height)`: along this line on plan the part is this high above the room's floor. The height is a `Value`; the line is measured on the plan |

- **A slope's plane** needs one height and a pitch, or two heights. A low wall is a height along the wall; a printed "ceiling at x m" line is a height along that line; the flat part's edge is one too. So three ways to draw it, one way to hold it.
- **With two heights and no pitch** code works the pitch out, `calculated`. The pitch is never offered as if it were printed.
- **A flat** needs one height, on any line in it.
- **A dormer** has its outline, and its own flat or slopes `on` it, with their heights. A dormer whose height is on no sheet: its flat is held with a `missing` height and a question. It may stand at the wall or in the middle of a slope (the box of a rooflight).
- **The sides' kinds are the roof's:** the slope's low side at a wall is `eaves`, its side against the flat part `top`, two slopes in a corner meet in a `hip`, its end against a gable wall is a `verge`.

## The checks

All of [the roof's](bim-model-roof.md#roof-checks) that fit, unchanged: `bad-geometry`, `roof-part-on`, `slope-pitch`, `slope-level`, `side-kind`, `parts-overlap`, `sides-shared`, `slopes-meet`. New, in `ceiling_rules.py`:

| Id | When | Rule | Tolerance |
|---|---|---|---|
| `ceiling-room` | add ceiling | the room is held, has an outline, is called sloping, and has no ceiling held yet | - |
| `plane-heights` | add part | a slope has a pitch and a height, or two heights on lines at least 0.3 m apart; a flat has one; a slope's lines run as its level side. A dormer has none (its own flat or slopes have), a chimney is no part of a ceiling, and no part of a roof has one | 2 degrees |
| `heights-agree` | add part | more facts than needed all say the same plane | 0.05 m |
| `ceiling-height` | add part | no corner of the part is under the floor or over 6.0 m | 0.05 m at the floor |
| `ceiling-cover` | close | slopes and flats cover the room's outline and stay in it, and a dormer's own do the same with the dormer (tighter than a roof's cover) | each way 0.1 m2 |
| `planes-close` | close | two parts side by side are as high along the line between them. **Not judged so: a dormer's upright sides**, where the heights differ on purpose; its own ceiling is only never under the slope it stands in | 0.05 m |
| `opening-over-ceiling` | close | an opening on the room's sides that is higher than the ceiling over it is named in `cut`, with a question held | 0.02 m |

The first rule broken is the one refused (`roof_adds.py`):

| Call | Order |
|---|---|
| `add_ceiling` | `source-missing`, `ceiling-room`, `roof-twice` |
| `add_roof_part`, in a ceiling | `source-missing`, `roof-unknown`, `roof-closed`, `bad-geometry`, `slope-level`, `plane-heights`, `basis-unanswered`, `roof-part-on`, `slope-pitch`, `side-kind`, `parts-overlap`, `heights-agree`, `ceiling-height` |
| `close_roof`, of a ceiling | `roof-unknown`, `roof-closed`, `ceiling-cover` and `sides-shared` (with a question: `basis-unanswered` for it), `slopes-meet`, `planes-close`, `basis-unanswered` for `cut`, `opening-over-ceiling` |

`heights-agree` and `planes-close` judge sure numbers only: one that is `assumed` or `missing` has its question already. Where a sure and an assumed height are given for one part, the sure one counts. `close_roof` with a question works as for a roof: every total is then `assumed`, one of a kind of part that none was read of is `missing`, no plane runs on into a part of the room that was not read (its sides are `missing`, and named), and `ceiling-cover` and `sides-shared` are not run.

**A gap `ceiling-cover` lets by** gives its place to the nearest part of the same ceiling, the dormer's own inside a dormer: no wall or cheek changes its height, or drops out, for a side drawn 20 mm short, and a dormer drawn up to 30 mm short of the wall stands at it. `planes-close` looks over a gap of up to 30 mm.

A step (a boxed part, a hall open above) breaks `planes-close` on purpose: the upright face between its two flats is an area nobody gave. It stays a question, as today (P1061).

**An opening above the ceiling line** is a drawing that disagrees with itself: its height, its place or the ceiling is wrong. So its area is cut at the ceiling, and asked: the net of that side is `assumed`. A window whose head follows the slope is the honest exception, and code cannot tell it yet: an opening held is a `rectangle` or `arched`. The word for it would be a third shape, said by what labels the opening, never by the overlap itself (P1062). Until then it asks.

## The areas

| Quantity | How |
|---|---|
| ceiling | the slopes' true area, plan area / cos(pitch), and the flats'. Holes in the floor above come off, by the slope they are over. `quantities.ceiling_area` gives this for a room with such a ceiling; for every other room it does what it did. While the ceiling is not closed it is `missing`, and `rooms_by_storey` leaves that room out by name |
| a room's wall side, gross (`room_sides`) | along each side of the room with something on it: the area under the ceiling, piece by piece; a new piece where the side passes from one part to the next |
| openings in it | the part of each opening that is under the ceiling there |
| the side, net | gross less openings |
| dormer cheeks | the upright area between the dormer's own ceiling and the slope it stands in. A line of its own; never in the walls |

Each is a `Value`: the weakest input wins. A dormer's outline is an input of its cheeks, of the wall under it and of the pieces of wall that end at it. **Missing is not nought:** with a dormer of unknown height, the dormer's own ceiling, its cheeks and the wall under it are `missing` with its question; every other area of the room stands. `ceiling_totals` gives the sums, and names in `without` each part and each side they leave out.

**Not here: the wall itself**, whose top above a slope is on no sheet: it stays asked, as today (P1060).

**A height taken as flat overstates.** So on this page a side under a slope never takes the flat height. (The list's inside walls beside a slope do, as a lowest height, assumed and asked: [wall areas](quantities.md#wall-areas).)

<a id="nrm-to-check"></a>
NRM, **to check**: the ceiling's true area and the wall linings are measured on the face, NRM 2 section 28; NRM 1 2.7.1 for the wall itself. Nobody has yet looked up what they say of work on a slope, so slope and flat stay two numbers.

## Worked by hand (the tests' first case; sizes invented)

A room 4.0 m along the low wall, 5.0 m deep. Low wall 1.2 m, pitch 45 degrees, flat part at 2.4 m, so its edge is 1.2 m in.

| | sum | m2 |
|---|---|---|
| ceiling, slope | 4.0 x 1.2 / cos 45 | 6.788 |
| ceiling, flat | 4.0 x 3.8 | 15.200 |
| low wall | 4.0 x 1.2 | 4.80 |
| far wall | 4.0 x 2.4 | 9.60 |
| each end wall | 1.2 x (1.2 + 2.4) / 2 + 3.8 x 2.4 | 11.28 |
| walls, gross | 4.80 + 9.60 + 2 x 11.28 | 36.96 |
| (all at 2.4 m, wrong) | 18.0 x 2.4 | 43.20 |
| a door 0.9 x 2.1 in an end wall, from 0.6 to 1.5 m | 0.3 x (1.8 + 2.1) / 2 + 0.6 x 2.1 | 1.845, not 1.890 |

With a dormer 1.5 m wide, flat at 2.1 m, so 0.9 m deep:

| | sum | m2 |
|---|---|---|
| slope loses | 1.5 x 0.9 / cos 45 | 1.909 |
| dormer's flat | 1.5 x 0.9 | 1.350 |
| low wall gains | 1.5 x (2.1 - 1.2) | 1.350 |
| two cheeks | 2 x 0.9 x 0.9 / 2 | 0.810 |

## Tests

`tests/test_bim_ceiling.py`, drawn by code: the room above by each of the three ways; two slopes that meet in a corner; a slope with no flat part; a pitch and a line that disagree; the dormer, with and without its height; an opening cut by the slope; an open side; a dormer in the middle of a slope; a cheek that passes beside two slopes 60 mm apart that do not; then each rule broken on purpose.

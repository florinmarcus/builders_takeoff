# BIM model validator: the add contract and its checks (W1.161, "Build a BIM model")

**Purpose:** the BIM model validator, the only way into the BIM model. One add API; plain code checks every add and answers Accepted or Refused, so the BIM model
is always valid (ADR 0094 decision 5). Stages 4 to 6 of [the life cycle of one element](bim.md#the-life-cycle-of-one-element).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page** (level 2: one part, zoomed in).
> Code: `bim/bimmodel/`. Status: part A of full-circle step 1 (ADR 0094 decision 10, D17, D18): the add contract and
> hard checks 1 to 7 for the external walls of one storey. Built and tested on tiny buildings drawn by code. Not
> built yet: linings, saving the checked BIM model as an IFC file (P221). W1.207 adds
> storeys (name, floor level, floor-to-floor height), a wall's height and the first quantities read from the BIM model
> ([storeys and wall heights](#storeys-and-wall-heights-w1207)). W1.216 adds openings (a window or a door in a wall)
> and wall areas net of them ([openings in walls](#openings-in-walls-w1216)). Sections in the order of
> [ADR 0096](../../decisions/0096-architecture-on-top-designs-hold-the-how.md). W1.228 adds wall types, and a type, a
> status and an own height on inside walls: their fields, checks and quantities are on
> [inside the building](bim-model-inside.md); this page names them where they join the add contract. W1.232 adds rooms and
> their checks, on the same page. W1.330 adds roofs: [their own page](bim-model-roof.md).

One validator for this state, owned by the BIM model ([ADR 0067](../../decisions/0067-code-guidelines-and-early-validation.md)).
No AI, no file, no network: domain code only ([code guidelines](code-guidelines.md), layer "Domain").

## Interface

This shows the BIM model validator's interface: the inputs it takes, what it keeps, and its two answers.

```mermaid
classDiagram
    direction LR
    class Source {
        drawing: str
        page: int
        how: str
    }
    class StoreyIn {
        name: str
        floor_level: Value
        height: Value
        part: str or None
    }
    class WallIn {
        storey: str
        face_a: Line
        face_b: Line
        external: bool
        basis: Basis
        question: id or None
        printed_length: Value or None
        height: Value or None
        spans: storeys, gable or None
        thickness: Value or None
        thickness_judged: bool
        foot_below: Value or None
        type: type id or None
        type_question: id or None
        status: new, existing or None
        status_question: id or None
        own_wall: bool
    }
    class WallTypeIn {
        mark: str
        use: partition, lining
        frame: metal stud, ...
        thickness: Value or None
    }
    class OpeningIn {
        wall: wall id
        kind: window, door, opening
        offset: Value
        sill: Value
        width: Value
        height: Value
        size_judged: bool
        shape: rectangle, arched
        shape_question: id or None
        mark, fire: str
        leaf: single, pair, sliding, not said
        leaf_size: LeafSize or None
        status, status_question
    }
    class Opening {
        id: O1, O2 ...
        storey: str
        wall, kind, offset, sill
        width, height, shape ...
        mark, leaf, leaf_size, fire, status ...
    }
    class DimensionString {
        storey: str
        overall: Value
        chain: tuple of Value
    }
    class BimModel {
        add_storey(StoreyIn) Result
        add_wall_type(WallTypeIn) Result
        add_wall(WallIn) Result
        add_opening(OpeningIn) Result
        add_lone_door(LoneDoorIn) Result
        add_room(RoomIn) Result
        add_hole(HoleIn) Result
        add_backing(BackingIn) Result
        add_ceiling_hole(CeilingHoleIn) Result
        add_roof(RoofIn) Result
        add_roof_part(RoofPartIn) Result
        close_roof(name, question) Result
        add_dimensions(DimensionString) Result
        ask(cause, storey, ids) Result
        answer(question, words) Result
        close_storey(storey, with_parts) Result
        storeys: dict name to StoreyIn
        wall_types: dict id to WallType
        walls: dict id to Wall
        rooms: dict id to Room
        openings: dict id to Opening
        lone_doors: dict id to LoneDoor
        holes: dict id to Hole
        backings: dict id to Backing
        ceiling_holes: dict id to CeilingHole
        roofs: dict name to Roof
        roof_parts: dict id to RoofPart
        dimensions: dict id to DimensionString
        questions: dict id to Question
        is_closed(storey) bool
        footprint_area(storey) float
        loop(storey) corners and wall ids
        snapshot() tuple
    }
    class Wall {
        id: W1, W2 ...
        storey: str
        start: Pt
        end: Pt
        thickness: float
        external: bool
        basis: Basis
        printed_length: Value or None
        face_a, face_b: Line
        height: Value or None
        spans: str or None
        thickness_value: Value
        foot_below: Value or None
        type, status, own_wall ...
        length() float
    }
    class Accepted {
        id: str
    }
    class Refused {
        rule: str
        message: str
        numbers: dict
        nearby: ids
        hint: str
    }
    StoreyIn --> Source
    WallIn --> Source
    OpeningIn --> Source
    DimensionString --> Source
    Wall --> Source
    Opening --> Source
    Opening --> Wall : in one
    BimModel ..> WallTypeIn : takes, keeps as T1 ...
    WallTypeIn --> Source
    Wall --> WallTypeIn : drawn as one
    BimModel ..> RoomIn : takes, keeps as R1 ...
    RoomIn --> Source
    RoomIn --> Wall : edges name its faces
    BimModel ..> WallIn : takes
    BimModel ..> OpeningIn : takes
    BimModel "1" o-- "*" Opening : keeps, ids O1 ...
    BimModel "1" o-- "*" StoreyIn : keeps, by name
    Wall --> StoreyIn : on one
    BimModel "1" o-- "*" Wall : keeps
    BimModel "1" o-- "*" DimensionString : keeps, ids D1 ...
    BimModel ..> Accepted : answers
    BimModel ..> Refused : answers
```

All geometry is in metres, on the storey's plan: x east, y north, the storey's own origin. Storeys that close
together (one floor, several parts) share one origin and one pair of axes.

| Input | Fields | Notes |
|---|---|---|
| `StoreyIn` | `name`, `floor_level` (a `Value`: metres above the job's datum), `height` (a `Value`: floor to floor, metres), `source` | added before any wall, dimension string or close on it ([storeys](#storeys-and-wall-heights-w1207)) |
| `Source` | `drawing` (its number or name), `page` (1-based), `how` (how it was measured, in words) | required on every add (rule 4: every quantity has a source) |
| `WallIn` | `storey`, `face_a` and `face_b` (each a line: two points), `external` (yes/no), `source`, `basis` and `question` (of the face points), `printed_length` (a `Value` in metres, or none), `height` (a `Value`, or none: the storey's, **on an outside wall only**; an inside wall gives its own, or a `missing` one with a question, else `inside-height` refuses it), `spans` (`storeys`, `gable` or none), `thickness` (a `Value`, or none: measured from the faces), `thickness_judged` (yes when the AI judged the thickness), `foot_below` (a `Value`: metres the wall's foot is below its storey's floor level, or none: at it); `type`, `type_question`, `status`, `status_question`, `own_wall` (W1.228, [inside the building](bim-model-inside.md#the-objects-and-their-fields)); `grid_step` (metres, or none: not measured, [W1.354](#inside-the-drawings-own-noise)) | the two face lines, as a drawing reader sees them on a plan. Faces may run either way; code turns `face_b` to run as `face_a` does. The eight face coordinates are one measurement, so they share one basis |
| `WallTypeIn` | `mark`, `use`, `frame`, `thickness`, `source` | a row of the wall legend, added before the walls drawn as it ([inside the building](bim-model-inside.md#the-objects-and-their-fields)) |
| `OpeningIn` | `wall` (the id of a wall held), `kind` (`window`, `door`, or `opening`: a hole with neither), `offset`, `sill`, `width`, `height` (each a `Value`, metres), `source`, `size_judged` (yes when the AI judged the size from a picture), `shape` (`rectangle` or `arched`), `shape_question` (id or none); `mark`, `leaf`, `leaf_size`, `fire`, `status`, `status_question` (W1.254, [inside the building](bim-model-inside.md#the-objects-and-their-fields)) | a window, a door or a plain hole in a wall ([openings in walls](#openings-in-walls-w1216)). `offset` runs along the wall's axis from `Wall.start` to the opening's near edge (below 0 on a face that runs past the axis at an outside corner); `sill` is the opening's foot above its storey's floor level (0 for a door at floor level; below 0 down to the wall's foot) |
| `RoomIn` | `storey`, `with_parts`, `names`, `label_at`, `loops` (each a ring of `Edge`s), `outline_basis`, `height`, `ceiling`, `printed_area`, its questions, `source` | a room between the walls held (W1.232, [inside the building](bim-model-inside.md#the-objects-and-their-fields)); added after every wall of its floor |
| `HoleIn` | `storey`, `outline`, `source`, `basis`, `question`, `under` | a hole in the floor of that storey, after its rooms (W1.272, [inside the building](bim-model-inside.md#a-hole-in-a-floor)) |
| `BackingIn` | `wall`, `start`, `end`, `behind`, `source`, `basis`, `question` | what is behind a stretch of an outside wall, added last, also after its storey is closed (W1.408, [its page](roof-space.md#in-the-bim-model)) |
| `CeilingHoleIn` | `room`, `outline`, `source`, `basis`, `question`, `kind` (`roof light`) | a hole in that room's own ceiling, after the room (W1.419, [inside the building](bim-model-inside.md#a-hole-in-a-ceiling)) |
| `DimensionString` | `storey`, `overall` (a `Value`, metres), `chain` (the parts, `Value`s in metres, in order), `source` | one printed overall dimension and the chain of parts printed beside it |
| `Value` | `number` (or none), `basis`, `question` (id or none) | every number the drawing reader offers (ADR 0097). `missing` has no number; every other basis has a finite one |
| `ask(cause, storey, ids)` | a cause in words, the storey, the element or candidate ids | one question per cause and storey: asking again answers the same `Q<n>` and adds the new ids, in order, once each |
| `answer(question, words)` | the id of a question held, and the estimator's answer | kept on the question; adding ids later does not lose it |

From the faces code derives the wall's **axis**: each end is the midpoint of the two faces' matching ends (at a
mitred corner that is the centreline corner), and its **thickness**: the mean distance from `face_b`'s two ends to
`face_a`'s line.

Each call returns one of two answers. It never raises for a bad building; it raises only for a programming error
(a wrong type).

| Answer | Fields |
|---|---|
| `Accepted` | `id`: `T<n>` for a wall type, `W<n>` for a wall, `O<n>` for an opening, `R<n>` for a room, `H<n>` for a hole, `B<n>` for what is behind a stretch of a wall, `L<n>` for a hole in a ceiling, `S<n>` for a part of a roof, `D<n>` for a dimension string, `Q<n>` for a question, the storey's name for an added or closed storey, the roof's name for an added or closed roof |
| `Refused` | `rule` (an id below), `message` (one plain sentence), `numbers` (name to value, metres or m2 or degrees), `nearby` (ids of elements within 1 m, nearest first, at most 5), `hint` (what to look at again) |

- **Unchanged after a refusal.** A refused add leaves every element, id counter and storey state as before
  (`BimModel.snapshot()` is equal before and after).
- **Ids are stable.** Counted per BIM model in add order; a refusal uses no number. The same adds in the same order
  give the same ids. An id never changes and is never reused.

<a id="part-b-additions-designed-not-built"></a>

### Part B additions (basis and questions built; storeys built by W1.207; eaves and ridge designed, not built)

This shows what part B adds to the interface: a basis on every number, levels as elements, and grouped questions
([ADR 0097](../../decisions/0097-every-number-has-a-basis-levels-before-areas.md)).

```mermaid
classDiagram
    direction LR
    class Value {
        number: float or None
        basis: Basis
        question: question id or None
    }
    class Basis {
        <<enumeration>>
        dimensioned
        scaled
        calculated
        schedule
        inferred
        read by eye
        said by the estimator
        assumed
        missing
    }
    class LevelIn {
        storey: str
        kind: storey, eaves, ridge
        height: Value
        source: Source
    }
    class Question {
        id: Q1, Q2 ...
        cause: str
        storey: str
        elements: ids
        answer: str or None
    }
    Value --> Basis
    LevelIn --> Value
    Value ..> Question : assumed or missing
    Question "1" --> "*" Value : one per cause and storey
```

- **A basis per number, not per element.** Each number the drawing reader offers is a `Value`. `dimensioned` (printed on the
  drawing) and `scaled` reuse the [review file](review-file.md)'s words; `calculated`, `schedule` (looked up by
  mark), `inferred` and `missing` are new. The line format keeps its words until its next version.
- **Assumed or missing needs a question.** The BIM model validator refuses a `Value` with basis `assumed` or `missing` and no
  question id. Totals say how much of them rests on assumed values.
- **Answers and what is read by eye** (W1.272). `BimModel.answer(question, words)` keeps the estimator's answer on its question: never who
  said it, and one answer a question (another: build again). A number with basis `said by the estimator` names a question that holds an answer, else
  `basis-unanswered`. `read by eye` is a look at a sheet that no code measured: its element's source says so.
  It is a known exception to [principle 3](../ARCHITECTURE.md#principles). **For storey and room heights Florin allows it on any house**, each with its sheet, page and printed words
  ([ADR 0131](../../decisions/0131-heights-read-by-eye-on-any-house.md)). **All else read by eye is not approved**: on trial for the one F-007 list only
  ([ADR 0121](../../decisions/0121-a-first-whole-list-on-a-known-house-before-heights.md), point 4). What is behind an outside wall (`BackingIn`) is such a look too, [run for its marks only until Florin says yes](roof-space.md). A room's ceiling may come from another
  sheet or from an answer: `RoomIn.ceiling_told` (basis, source, question). In a worked-out number the weakest basis wins: missing, assumed, read by eye,
  said, then calculated. Used by the list of a whole job (W1.281).
- **Levels before areas.** Storey levels, eaves and ridge are elements, read by code from the level marks on
  elevations and sections, each with its basis. Until a storey's height is read there is one question for that
  storey, never a default height; a wall quantity is a length (m) until then.
- **Grouped questions.** One question per cause and storey, listing the element ids, not one per element.

Built (W1.161 part B, increment 1): `Value`, `Basis`, `Question`, `BimModel.ask`, and the rules `basis-unanswered`
and `bad-question` (in the rules table below). W1.207 builds the storey level as `StoreyIn` (its floor level and
floor-to-floor height); its stacking rule `storeys-stack` replaces the storey part of `levels-rise`. Eaves and ridge
(`LevelIn` kinds `eaves`, `ridge`), the rest of `levels-rise` and `level-agrees` are not built.

| Id (not built) | When | Rule | Tolerance |
|---|---|---|---|
| `levels-rise` | add level | on one storey, storey level below eaves below ridge; each storey above the one below | - |
| `level-agrees` | add level | the same level read on two drawings agrees | 10 mm (Florin, 17 Dec, relayed by the manager: brief W1.165, "Decision relayed") |

<a id="storeys-and-wall-heights-w1207"></a>

### Storeys and wall heights (W1.207)

A run on 5 real jobs put outside walls into the BIM model and found it had no height, so no wall area could come
from it. W1.207 adds storeys as elements, a height on every wall, and the first quantities read from the BIM model.
This shows how a wall gets its height and what code reads from it.

```mermaid
flowchart LR
    storey["StoreyIn<br/>name, floor_level, height<br/>(each number a Value)<br/>part: main block, wing, or none"] -- "add_storey:<br/>storey-height,<br/>storeys-stack (in its part),<br/>wall-foot (walls held above)" --> held[("storeys, by name;<br/>one stack for each part")]
    wall["WallIn<br/>faces, storey,<br/>height or none, spans,<br/>foot_below or none"] -- "add_wall:<br/>storey-unknown ...<br/>wall-height, wall-taller,<br/>wall-foot" --> walls[("walls")]
    held --> h{"wall's own<br/>height?"}
    walls --> h
    h -- "none: an outside<br/>wall only" --> sh["the storey's height<br/>(its Value, its basis)"]
    h -- "given" --> wh["the wall's height<br/>(its own basis, source)"]
    sh --> q["quantities.py (plain code)<br/>wall_height, face_areas<br/>centre_line, outer_girth"]
    wh --> q
    walls -- "closed floor:<br/>the one loop, across the parts<br/>(close_storey, with_parts)" --> q
```

- **A storey is added first.** `add_storey(StoreyIn)` answers `Accepted(name)`. A wall, a dimension string or a
  close on a storey not added is refused (`storey-unknown`). The BIM model holds one building; the storeys of each
  of its parts stack (below).
- **Floor level and height are `Value`s.** `floor_level` is metres above the job's datum (the ground floor's finished
  floor level is often 0.000). `height` is floor to floor. A number not read is `missing` with a question (one per
  storey: "storey height not read"), never a default height. The drawing reader adds each storey so, until it reads
  level marks from elevations and sections.
- **Height range 2.0 to 6.0 m** (`storey-height`). Why: a UK house storey is about 2.4 to 3.0 m floor to floor; 2.0 m
  is the least headroom a stair needs, so a storey lower than that is a misread (a ceiling void, a scale slip);
  6.0 m leaves room for a double-height hall or a small commercial unit. A taller number is more likely a mm-for-m
  slip or two storeys read as one. Each end included.
- **Storeys stack, in their part** (`storeys-stack`). Sorted by floor level, each storey's floor is at or above the
  floor below plus the lower storey's height, within 10 mm (as `level-agrees`). Two storeys of one part on one floor
  level overlap. A gap is not refused: a storey may not be read yet (a basement not drawn). A storey whose level or
  height is missing waits.
- **An inside wall never takes its storey's height.** It gives its own `height`, or a `missing` one with a question
  (`inside-height`, [inside the building](bim-model-inside.md#the-checks)). Why: it seldom stops where the storey does.
- **An outside wall's height**: none means the storey's height, with the storey's basis and question. Any wall may give its own
  `height` (a `Value`, with its own basis; its source is the wall's `source`): a single-storey wing lower than the
  main building, a parapet, a gable. It is above 0 and at most 15 m (`wall-height`; 15 m: three storeys of 5 m, or a
  tall gable). It is not taller than its storey within 10 mm (`wall-taller`) unless `spans` says `storeys` (a wall
  that runs up two storeys, as in a double-height hall) or `gable` (the triangle above the eaves).
- **A wall's foot** (W1.219): none means the wall stands on its storey's floor level, as before. A wall may give
  `foot_below`, a `Value` in metres: how far its foot is below that floor level (a garage door's threshold, a step
  down at an outside door; on 2 of 5 real jobs such doors stood 30 to 150 mm below the floor and were refused). It
  has a basis like every number, so an assumed or missing foot carries a question; its source is the wall's.
  - It is 0 to 1.0 m (`wall-foot`). Deeper is a wall of the storey below or a wall below ground, not this wall.
  - It is given only on the lowest storey of its part (`wall-foot`): where a storey of the part lies below, that
    strip is the lower storey's wall, and giving it twice would count it twice.
  - **The wall's `height` does not change meaning:** it is still floor level to head, so `wall-taller` and
    `storeys-stack` are as before. The wall's **face** runs from foot to head: `face_height` is the height plus
    `foot_below`, and `face_areas` uses it. The strip below the floor is real wall, so it counts in that wall's
    face area, on its own storey. With no foot given every result is as before.
  - **In either order** (W1.229): a storey added later below such a wall is refused, with the same rule. A **missing
    foot** follows the same line: what is certain is refused, what can still fit waits. With no storey below, its
    openings were accepted down to 1.0 m below the floor. A storey offered below is refused when one of them needs a
    foot below the floor (its sill is below the floor, or it is taller than the wall), since then the strip is
    certain. If none does, the foot can still be 0, so the storey is accepted, and from then on the wall takes no
    opening below its floor.
- **A thickness the AI judged** (not printed, not measured off the faces) is `assumed`, with a question, never
  `scaled` (`thickness-judged`). A thickness given apart from the faces is kept as `Wall.thickness_value` and checked
  against the wall's range (check 2); without one, `thickness_value` is the faces' measured thickness, with the faces'
  basis.

#### Parts of a building (W1.211)

A run on 5 real jobs (W1.209) found one-storey wings taller than the main block's ground storey on 2 of them. With
one stack of storeys, `wall-taller` refused those real walls. One BIM model for each part held them, but no part's
walls close alone, so there was no centre line and no outer girth. So a storey may belong to a named part.

```mermaid
flowchart LR
    subgraph block["part: none (the main block)"]
        b1["storey 01<br/>floor 2.700, 2.7 m"]
        b0["storey 00<br/>floor 0.000, 2.7 m"]
    end
    subgraph wing["part: wing"]
        w0["storey wing 00<br/>floor 0.000, 3.1 m"]
    end
    b0 -- "close_storey(00, with_parts: wing 00)<br/>parts-apart, floor-levels,<br/>no-crossing, lining-is-wall<br/>across the parts,<br/>walls-close, footprint-area" --> loop[("one loop for the floor:<br/>centre line, outer girth,<br/>footprint")]
    w0 --> loop
    b1 -- "close_storey(01)" --> loop1[("its own loop")]
```

- **A storey names its part.** `StoreyIn.part` is the part's name as the drawings give it (main block, wing), or
  none. None is the one unnamed part: a building read as a whole, exactly as before W1.211. Storey names stay unique
  in the BIM model, so a wall names its part's storey by the storey's name alone. A blank part name is refused
  (`bad-geometry`).
- **Each part has its own stack.** `storeys-stack` looks only at storeys of the same part. So a wing's one storey of
  3.1 m and the block's ground storey of 2.7 m both start at floor 0.000.
- **A wall is checked against its own storey**, so its own part's: a wing wall of 3.1 m passes on the wing's 3.1 m
  storey and is refused on the block's 2.7 m storey (`wall-taller`). A wall on a storey of a part not added is
  refused (`storey-unknown`).
- **One floor closes as one loop.** `close_storey(storey, with_parts)` names the storeys of the other parts on the
  same floor. Their external walls and this storey's must make the one loop (checks 1 and 5); all the named storeys
  close together and share the loop and the footprint, so `centre_line` and `outer_girth` of any of them is the
  floor's. The storeys named must be on one plan frame (one origin, the same axes): walls of different parts meet
  end to end only then. With no other part named it is the close of before. A part closed alone, when its walls are open where
  the other part joins, is refused (`walls-close`) and nothing closes.
- **Refused at such a close**, in this order:
  - `storey-unknown`, `storey-closed`: for each storey named.
  - `parts-apart`: a storey named twice, or two storeys of one part. Why: two storeys of one part stack, so they
    are two floors, not one.
  - `floor-levels`: the floor levels that have numbers differ by more than 10 mm (the tolerance of
    `storeys-stack`). Why: one loop is one floor; a wing's floor 2.7 m up is another floor of the building. A level
    that is missing waits: it already carries its question.
  - `no-crossing` (check 4) between walls of different parts. Why: on `add_wall` check 4 looks at the wall's own
    storey only, so a wing wall read again as a block wall would pass until the parts meet.
  - `lining-is-wall` over all the storeys named (W1.229). Why: the same; a new partition of one part beside a wall of
    another part is judged only here.
  - then `walls-close` and `footprint-area`, on the external walls of all the named storeys. `walls-close` also
    refuses a storey named that has no external wall in the loop. Why: a part with no wall read (or only internal
    walls) would close on another part's walls and answer that part's centre line as its own.
- **Choice: floor levels that differ are refused, not accepted with a question.** A stepped floor (a wing 150 mm or
  300 mm down) is a real building, and its plan outline still closes. But the BIM model would then say one floor
  level for a loop that has two, and every later number from that floor (wall heights from a level, floor areas)
  would rest on it. Refusing says plainly what is not held yet; the two parts stay open and the drawing reader asks
  its "external walls do not close" question. Holding a stepped floor is parking lot P247.

Not built: the drawing reader does not name parts yet (`bim/reader/offer.py` adds one storey, no part).

Quantities, `bim/bimmodel/quantities.py`: plain code, read only, each answer a `Value`.

| Quantity | How | Basis of the answer |
|---|---|---|
| `wall_height(model, id)` | the wall's own height; an outside wall without one: its storey's | as given |
| `face_areas(model, id)` | for face a and face b: the face's length (as measured, mitred ends) x the face's height, foot to head (`face_height`: the wall's height plus its `foot_below`; with no foot, the wall's height), m2. A gable (`spans` `gable`) is not a rectangle: its area waits for roofs (eaves and ridge), so it raises `ValueError`, never a rectangle that overstates it | `calculated`; `assumed` with the question when an input is assumed; `missing` (no number) with the question when an input is missing |
| `centre_line(model, storey)` | the perimeter of the closed loop of external wall axes, m | as above, from the walls' face basis |
| `outer_girth(model, storey)` | the perimeter of the loop moved out by each wall's half thickness (offset lines meet at the corners; where two walls run on in line, parallel within 0.5 degrees as check 4, a step between their thicknesses), m. A 10 x 8 m box of 300 mm walls: centre line 36.0 m, outer girth 37.2 m | as above, from the walls' face basis and thickness |

`centre_line` and `outer_girth` need a closed storey (the loop); on an open storey they raise `KeyError`, as
`footprint_area` does. For a floor closed across parts, each of its storeys answers the floor's one loop. When two answers disagree on basis, `missing` wins, then `assumed`; the question is the first
input's that carries one.

Next steps, not built: leaves and build-ups (a cavity wall as two leaves and their layers), gable walls under
a roof ([roofs](bim-model-roof.md) themselves are built, W1.330). Inside walls with a type and a status, and their length and gross area by type, are built (W1.228), and rooms with their floor and ceiling areas (W1.232), and
inside doors with their size, tag and count (W1.254); linings are designed, not built: [inside the building](bim-model-inside.md) (W1.227). The IFC file does not carry storey or wall heights yet: only the first reader writes an IFC file, on our test sheets,
from its own walls, not from the BIM model (P221, P246).

<a id="openings-in-walls-w1216"></a>

### Openings in walls (W1.216)

A run on 5 real jobs (W1.210) took windows and outside doors off the wall areas beside the BIM model, with its checks
in scratch code. That is a shortcut from a drawing to a quantity. So an opening is an element: it goes in through
the BIM model validator, and the net wall area is read from the BIM model. This shows how an opening gets in and
what code reads from it.

```mermaid
flowchart LR
    o["OpeningIn<br/>wall id, kind: window, door, opening<br/>offset, sill, width, height<br/>(each a Value)<br/>shape: rectangle or arched<br/>mark, leaf, leaf size, fire, status"] -- "add_opening" --> c{"contract:<br/>source, wall held,<br/>storey open, numbers,<br/>size-judged, basis,<br/>arched-head,<br/>status-unanswered"}
    c -- "fails" --> r["Refused<br/>rule id, numbers,<br/>the wall's id, hint"]
    c --> f{"fits its wall:<br/>opening-size,<br/>leaf-size,<br/>opening-in-wall,<br/>opening-in-height,<br/>openings-overlap"}
    f -- "fails" --> r
    f -- "passes" --> held[("openings,<br/>ids O1 ...")]
    walls[("walls<br/>(axis, two faces,<br/>foot, height)")] --> f
    held --> q["quantities.py (plain code)<br/>opening_area, opening_perimeter<br/>wall_areas: gross, openings, net<br/>total_wall_areas, outer_wall_areas<br/>opening_totals<br/>inside_doors_by_size"]
    walls --> q
```

- **An opening sits in one wall held.** `add_opening(OpeningIn)` answers `Accepted(O<n>)`. Its wall is named by id;
  a wall not held is refused (`wall-unknown`), so an opening whose wall was refused becomes a question, never a
  deduction from nothing. The opening is on its wall's storey; a closed storey takes no more (`storey-closed`), so
  openings go in before the close.
- **Where it is, on the wall.** `offset` is metres along the wall's axis from `Wall.start` to the opening's near
  edge. The axis is the one reference; a face is placed on it by its two ends (`rules.wall_runs`). At an outside
  corner a face runs past the axis, so an opening on that face may start below 0 or end past the wall's length
  (W1.219). `sill` is the opening's foot above its storey's floor level: 0 for a door at floor level, below 0 for a
  door that stands below the floor in a wall whose foot is below it. The wall's head is its own height above the
  floor level, else (an outside wall) its storey's.
- **Every number is a `Value`** with its own basis: a size from a schedule is `schedule`, a printed size
  `dimensioned`, a place measured off the plan `scaled`. A number not read is `missing` with a question; the checks
  on it wait, and so do the quantities.
- **A size the AI judged** from a picture (an elevation with nothing printed) is `assumed`, with a question, never
  `scaled` (`size-judged`, as `thickness-judged` for a wall).
- **It fits its wall**, each within 10 mm (the tolerance of an end that meets):
  - `opening-size`: width and height above 0.
  - `opening-in-wall`: the opening lies whole within the wall's axis, or whole within one of its two faces
    (W1.219). An opening exactly as long as its wall, or as its longer face, is accepted (a wall that is all
    sliding door; a window that fills a bay face). One that needs two of them to hold it is refused: it starts
    on one face's overhang and ends on the other's.
    - Why not the axis alone: at an outside corner the axis is shorter than the outer face by half the
      neighbour's thickness. On 4 of 5 real jobs (W1.217) 8 openings a run, 21 to 24 m2, fitted the face they
      were drawn on and were refused. The 10 mm is not loosened.
  - `opening-in-height`: sill at or above the wall's foot, sill plus height at or below the wall's head. The foot
    is the floor level, or `foot_below` it. A wall height that is missing waits. A foot that is missing is
    taken at the deepest `wall-foot` allows on that storey (1.0 m; 0 where a storey of the wall's part lies
    below): what could still fit waits, and what fits no allowed foot (a
    sill 7 m below the floor, a door taller than the wall plus 1.0 m) is refused.
  - **Each number that is there is checked on its own.** With the offset missing, a width longer than the wall's
    longest face is still refused; with the width missing, an offset outside every face is; the same for a height
    taller than the wall's face (foot to head) and a sill above its head. Why: a missing number must not let a number that cannot fit go in and be
    taken off in full.
  - `openings-overlap`: it overlaps no other opening in that wall by more than 10 mm both along the wall and up it.
    A fanlight above a door passes; two doors with touching jambs pass. When a sill or a height is missing, overlap
    along the wall alone refuses. Why: the common slip is one opening read twice, and it must not pass because a
    height is not there yet.
- **Choice: the 10 mm two openings may share is answered, not refused.** An always-valid BIM model cannot hold
  something its own quantities cannot answer. So the net area takes off what the openings cover together on a
  face: a shared strip comes off once, and a net area is never below 0. Refusing every touch within 10 mm instead
  would refuse real openings read a few mm into each other. Each opening's own area and the totals by kind stay
  whole (`openings`); only `deducted` and `net` use the covered area.
- **Choice: an arched head is held as a rectangle, with a question; it is not refused.** `shape` `arched` gives
  `width` and `height` as the rectangle to the crown of the arch, and must carry `shape_question`, a question the
  BIM model holds (`arched-head`). Its area and perimeter are then `assumed`, with that question, and so is every
  net area they go into. Why not refuse: on a real job two arched garage doors were 16.5 m2; refusing them would
  leave that area on the wall with no mark at all. The rectangle takes off a little too much (the two corners
  above the arch), and the question says so to the estimator. The true shape (springing height, rise) is parking
  lot P250.
- **A door's own size is not the hole's** (W1.254). `width` and `height` stay the hole, used for areas; the leaf goes in
  `leaf_size`, a pair as both leaves together. A leaf must fit its hole (`leaf-size`), and only a door has one.
- **An opening in an inside wall says whether it is new or existing**, or carries a question (`status-unanswered`), as
  the wall does. One in an outside wall may say neither, so outside doors and windows are offered as before.
- **Not in this step:** which rooms a door joins, and code that ties a mark to its schedule row.

Quantities from openings, `bim/bimmodel/quantities.py`: plain code, read only. The basis of each answer follows the
rule above (`missing` wins, then `assumed`).

| Quantity | How | Notes |
|---|---|---|
| `opening_area(model, id)` | width x height, m2 | arched: of the rectangle, `assumed` with the arch's question |
| `opening_perimeter(model, id)` | twice the width plus twice the height, m | all four sides; an item measured on three sides (jambs and head) is for the NRM quantities (W1.160) |
| `face_height(model, wall id)` | the wall's height plus its `foot_below` (W1.219); with no foot, the wall's height, the same `Value` | the face runs from foot to head |
| `wall_areas(model, wall id)` | `gross`: the two face areas of `face_areas`; `openings`: the sum of the wall's opening areas (0 when it has none); `deducted`: for each face, the part of the openings that lies on that face; `net`: each face's gross less its `deducted`; `count`; `sources`: the wall's, then each opening's | an opening goes through the wall, so it comes off both faces. A face mitred short at a corner is shorter than the wall's axis: an opening as long as the wall takes off only what lies on that face (a 3.0 m door in a wall whose inner face is 2.7 m takes 2.7 m off it), so a net area is never below 0. An opening on the longer face past the axis comes off that face in full and off the shorter face only where it lies on it. Up the wall it comes off between the wall's foot and head. Two openings may share up to 10 mm (`openings-overlap`): the shared strip comes off once, so `deducted` is the area the openings cover together on the face. Every BIM model whose adds were accepted gets an answer. A gable raises `ValueError`, as `face_areas` does (a caller's slip, not a state the answer cannot hold) |
| `total_wall_areas(model, wall ids or all)` | `gross`, `openings` (whole), `deducted` and `net` over the walls named, each wall on its **mean face**: the mean of its two faces, which is its axis length x its face height (foot to head) | any walls, on an open storey too. For the outer face of a closed floor: `outer_wall_areas`. A wall id not held raises `KeyError`, never a zero; one named twice counts once. `left_in` (here and in `wall_areas`): openings the caller leaves in, such as those with no size; it says so beside the number (W1.293) |
| `outer_wall_areas(model, storey)` | for each outside wall of a closed floor, its outer face: length, height, `gross`, `deducted`, `net`; and the floor's three totals ([the outer face](#the-outer-face-w1331)) | on an open storey it raises `KeyError`, as `outer_girth` does |
| `opening_totals(model, wall ids or all)` | count by kind, area by kind, and the length round every opening | the count needs no size, so it is whole even when an area is missing. `opening` is listed once one is held. A wall id not held raises `KeyError` |
| `inside_doors_by_size(model)` | the doors in inside walls, counted by storey, printed size, leaf, fire rating and status (W1.254, [inside the building](bim-model-inside.md#the-quantities)) | the leaf's printed size, else the hole's, else one size group "not printed" with the widths held beside it |

**The deduction rule, in our words:** a wall's net area is its gross face area less the area of every window and
door opening held in it, as far as the opening lies on that face, each part of the face taken off once. This follows NRM 2 work section 14 (masonry), where walls are measured by area with
openings taken off. NRM gives a least size below which a void is not taken off; that limit is not applied here:
every opening held is deducted. It is an open question, parking lot P248, not a guess.

<a id="a-door-by-itself"></a>
### A door that stands by itself (W1.377)

One door is held with no wall: one drawn where we hold none ([ADR 0174](../../decisions/0174-a-door-drawn-with-no-wall-held-still-counts.md)). It is no opening: it has no wall, so nothing can come off a wall for it.

```mermaid
flowchart LR
    d["LoneDoorIn<br/>storey, shut: its line on the plan,<br/>width, leaf, mark, question"] -- "add_lone_door" --> c{"source, storey open,<br/>numbers, opening-size,<br/>lone-door-asked"}
    c --> w{"lone-door-has-wall,<br/>openings-overlap"}
    c -- "fails" --> r["Refused"]
    w -- "fails" --> r
    w -- "passes" --> h[("lone_doors,<br/>ids O...")]
```

- **`lone-door-asked`**: its width is `assumed`, with a question that was asked. It is never sure.
- **`lone-door-has-wall`**: no held wall of its storey runs along it: within 10 degrees, both its ends within 0.12 m of the wall's faces. Such a door goes in that wall, by `add_opening`, or it is a question.
- **`openings-overlap`**: no other door that stands by itself, and no opening in a wall, has its middle within 0.3 m of this one's.
- Its id is taken from the openings' numbers, so a door is "O7" whichever way it is held. An opening with no wall is still refused (`wall-unknown`).
- **Not checked**: that it stands inside the outside walls (P761). Its rules run when it is added, not when a wall or an opening comes after it: the steps add it last (P764).

<a id="the-outer-face-w1331"></a>
### The outer face of the outside walls (W1.331)

Brick and render are measured on the outer face. The mean face is short of it by half a thickness at each outside corner. Once a floor is closed, its loop says which side is
outside, so code can measure there. This shows how, for one wall of the loop.

```mermaid
flowchart TD
    loop["a closed floor's loop"] --> len["length: the wall's edge of the loop moved out<br/>to the outer faces, as in outer_girth"]
    len --> gable{"a gable?"}
    gable -- "yes" --> out["left out by name, with its length"]
    gable -- "no" --> top{"is its top held?<br/>its own height, else its storey's"}
    top -- "no" --> ask["left out by name,<br/>with the question the BIM model holds"]
    top -- "yes" --> foot["gross: length x foot to head.<br/>The foot is the storey's floor,<br/>or foot_below it where that is given"]
    foot --> open{"openings held in it:<br/>all with a size?"}
    open -- "no" --> net0["gross counts;<br/>net is left out by name"]
    open -- "yes" --> net["net: less what lies on the outer face"]
```

- **The lengths add up to `outer_girth`,** always. Where two walls in line differ in thickness, the small return between them goes with the thicker wall: it is that wall's side.
- **From where to where.** From the storey's floor, or the foot given below it (the ground line, on a lowest storey), up to where the wall stops. A storey's own height is floor to floor, so the walls of
  two storeys meet with no strip missing or counted twice.
- **A top nobody read is never a usual height.** The wall is named with its question, and the total is `Covered`: "at least", until every wall is in.
- **A thickness given as not read** leaves out that wall and the two beside it, by name: they end at its outer face, and nobody knows where that is.
- **Openings come only from the BIM model,** by the deduction rule above. No opening held means net is gross; whether a floor's windows were looked for is not known here, so whoever prints the net says it.
- **Where the wall stops at the top** (plate, soffit, parapet) is decided by whoever offers the height ([measuring](measuring.md), P350).

## Runtime flow

This shows one add going through the BIM model validator: contract checks, then the element's checks, then Accepted or Refused;
`close_storey` runs the whole-storey checks 1 and 5.

```mermaid
flowchart LR
    reader["a drawing reader<br/>(bim/reader/offer.py)"] -- "StoreyIn / WallIn / DimensionString<br/>geometry in metres + source" --> add["BimModel.add_storey<br/>BimModel.add_wall<br/>BimModel.add_opening<br/>BimModel.add_room<br/>BimModel.add_dimensions"]
    finder["the rough rooms reading<br/>(proto/w1232): walls, rooms,<br/>inside doors, windows,<br/>outside doors (W1.318)"] -- "WallIn, RoomIn,<br/>OpeningIn" --> add
    add --> contract{"contract checks<br/>source, numbers,<br/>storey added and open<br/>(an opening: its wall held)"}
    contract -- "fails" --> refused["Refused<br/>rule id, numbers,<br/>nearby ids, hint"]
    contract --> rules{"element checks<br/>storey height, stack,<br/>feet of the walls above (storeys)<br/>6, 2, 3, 4, wall height (walls)<br/>fits its wall, no overlap (openings)<br/>7 (dimensions)"}
    rules -- "fails" --> refused
    rules -- "passes" --> accepted["Accepted<br/>id: storey name / W1 ... / O1 ... / D1 ..."]
    accepted --> state[("BIM model<br/>always valid")]
    refused -- "BIM model unchanged;<br/>the drawing reader looks again (D9, D10)" --> reader
    state --> close["BimModel.close_storey<br/>(with the other parts'<br/>storeys on the floor)"] --> storey{"floor checks<br/>parts apart, floor levels,<br/>4 and linings across parts,<br/>1 loop, 5 area"}
    storey -- "fails" --> refused
    storey -- "passes" --> closed["Accepted: storey closed<br/>no more walls on it"]
```

This shows an add refused, retried and accepted: the hint sends the drawing reader back, at most 3 rounds, then a question
(built: `bim/reader/offer.py`). Asking the AI which face a dimension is to is not built (marked "later").

```mermaid
sequenceDiagram
    participant R as Drawing reader (offer.py)
    participant A as The AI (later)
    participant G as BIM model validator (BimModel)
    participant C as Checks (rules.py)
    R->>G: add_wall(WallIn, printed_length 10.0)
    G->>C: contract, then 6, 2, 3, 4
    C-->>G: printed-length broken
    G-->>R: Refused(printed-length, measured 9.7, printed 10.0, hint)
    Note over G: snapshot unchanged, no id used
    opt code cannot tell what it measured (later)
        R->>A: which face is this dimension to?
        A-->>R: a name, never a number
    end
    R->>R: round 2: turn the outer-face dimension into an axis length
    R->>G: add_wall(WallIn, printed_length 9.7)
    G->>C: contract, then 6, 2, 3, 4
    C-->>G: all pass
    G-->>R: Accepted(W1)
    Note over R: still refused after round 3: unresolved, a question
```

A worked example with real numbers is on [the entry page](bim.md#a-worked-example-three-answers-from-the-bim-model-validator).

## Data

The BIM model validator keeps storeys, walls, openings, dimension strings and closed storeys in memory (the interface diagram above). How they sit in
the whole building (doors, windows, rooms, IFC file, evidence) is level 1: [bim.md, what it holds](bim.md#what-it-holds).

## States

This shows one element's states, from the drawing reader's candidate to an element in the BIM model or a question.

```mermaid
stateDiagram-v2
    [*] --> offered: drawing reader measures a candidate, one add call
    offered --> accepted: every check passes
    offered --> refused: first rule broken
    refused --> retried: round 2 or 3, look or measure again
    retried --> offered
    refused --> unresolved: 3 rounds used
    accepted --> [*]: kept, id never changes
    unresolved --> [*]: logged, becomes a question
```

This shows a storey's states: it is added first (a wall on a storey not added is refused, `storey-unknown`); walls
go in while it is open; `close_storey` runs checks 1 and 5 once.

```mermaid
stateDiagram-v2
    [*] --> open: add_storey accepted
    open --> open: add_wall, add_opening, add_room, add_hole, add_ceiling_hole, add_dimensions
    open --> open: close_storey refused (parts-apart, floor-levels, no-crossing, lining-is-wall, room rules across parts, walls-close, footprint-area)
    open --> closed: close_storey accepted
    closed --> closed: any add refused (storey-closed)
```

## Rules and tolerances (written before the code)

Contract first, then the element's checks in the order of this table; the first rule broken is the one refused (one
reason at a time, D9).

| Id | D17 | When | Rule | Tolerance | Numbers in the refusal |
|---|---|---|---|---|---|
| `source-missing` | - | every add | drawing, page (1 or more) and how measured are all given | - | - |
| `bad-geometry` | - | every add | every number finite; a `missing` value has no number, any other has one; a wall's faces are not `missing`; each face at least 10 mm long; thickness above 0; a dimension string has 2 or more parts, all above 0; a storey has a name, and its part's name, when given, is not blank; `spans` is `storeys`, `gable` or none, and comes with a height | - | the bad value |
| `storey-unknown` | - | add wall, add dimensions, close storey | the storey was added first (`add_storey`) | - | - |
| `storey-closed` | - | every add | no wall, opening, room or dimension string is added to a closed storey (an opening's storey is its wall's) | - | - |
| `basis-unanswered` | - | every add | a number with basis `assumed` or `missing` carries the id of a question the BIM model holds (ADR 0097); one with basis `said by the estimator`, the id of a question that holds an answer | - | - (the message names the number) |
| `bad-answer` | - | answer | the question is held and has no other answer; the answer has words | - | - |
| `bad-question` | - | ask | cause, storey and every id are not blank | - | - |
| `storey-twice` | - | add storey | no storey of that name is held already | - | - |
| `storey-height` | - | add storey, when the height has a number | floor to floor 2.0 to 6.0 m, ends included | - | `height`, `min`, `max` |
| `storeys-stack` | - | add storey, when its floor level and height have numbers | among the storeys of its part, sorted by floor level, each storey's floor is at or above the floor below plus that storey's height | 10 mm | `floor_level`, `below_top`, `overlap` |
| `thickness-judged` | - | add wall, when `thickness_judged` | a thickness judged by the AI (not printed, not measured) is given, with basis `assumed` (so with a question, `basis-unanswered`), never `scaled` or any other | - | - |
| `faces-parallel` | 6 | add wall | the two faces are parallel, and the thickness is steady along the wall; a little uneven is held, assumed, with a question ([below](#a-slightly-uneven-wall), W1.346) | angle 0.5 degrees; thickness at the two ends differs by 5 mm or less: steady; by more, up to 10% of the average and never over 25 mm: held as assumed; more: refused | `angle_deg`, `thickness_start`, `thickness_end` |
| `type-twice`, `type-unknown`, `type-unanswered`, `status-unanswered`, `inside-height`, `type-thickness`, `lining-is-wall` | - | add wall type, add wall | [inside the building](bim-model-inside.md#the-checks) (W1.228) | there | there |
| `rooms-held` | - | add wall | the storey holds no room ([inside the building](bim-model-inside.md#the-checks), W1.232) | - | `rooms` |
| `room-assumed`, `room-closed`, `room-edge`, `room-hides-wall`, `room-label`, `rooms-overlap`, `room-area`, `room-height` | - | add room; `room-edge` (for edges that name no wall), `room-hides-wall`, `room-label`, `rooms-overlap` also at the close of a floor in parts | [inside the building](bim-model-inside.md#the-checks) (W1.232) | there | there |
| `hole-in-storey`, `holes-overlap`, `hole-under` | - | add hole | [inside the building](bim-model-inside.md#a-hole-in-a-floor) (W1.272) | there | there |
| `behind-on-outside`, `behind-in-wall`, `behind-window`, `behind-not-said` | - | add backing; `behind-window` also add opening | [what is behind an outside wall](roof-space.md#in-the-bim-model) (W1.408) | there | there |
| `room-unknown`, `ceiling-hole-slope`, `ceiling-hole-in-room`, `ceiling-holes-overlap` | - | add ceiling hole | [inside the building](bim-model-inside.md#a-hole-in-a-ceiling) (W1.419) | there | there |
| `thickness` | 2 | add wall | thickness within the range for the wall, ends included: new outside 100 to 600 mm; new inside 50 to 600; existing 50 to 1000 (W1.228). Status not said: as new; but when a question held asks it (`status_question`), up to 1000, for it may be an old one, and no thinner than a new one (W1.299, [ADR 0135](../../decisions/0135-a-wall-whose-status-is-asked-about-may-be-as-thick-as-an-old-one.md)) | a measured one: one step of its sheet's grid, at most 5 mm: held as assumed, with a question ([below](#inside-the-drawings-own-noise), W1.354); no step given: none | `thickness`, `min`, `max` |
| `printed-length` | 3 | add wall, when `printed_length` is given | the axis length matches the printed dimension | 1% of the printed length | `measured`, `printed`, `diff_pct` |
| `no-crossing` | 4 | add wall | the new wall's axis crosses no other wall's axis on the storey, and the new wall does not lie on another (parallel, their bodies overlap) | a point within 10 mm of a wall's end is a join, not a crossing (corner and T joins pass); parallel is within 0.5 degrees; bodies overlap when the axes are closer than half the two thicknesses added, less 1 mm, along more than 10 mm | `x`, `y` (the crossing), or `gap`, `overlap` |
| `wall-height` | - | add wall, when its `height` has a number | above 0 and at most 15 m | - | `height`, `min`, `max` |
| `wall-taller` | - | add wall, when its `height` and the storey's height have numbers | the wall is not taller than its storey, unless `spans` says it spans storeys or is a gable | 10 mm | `height`, `storey_height` |
| `wall-foot` | - | add wall, when its `foot_below` has a number | the foot is 0 to 1.0 m below the storey's floor level, ends included; above 0 only where no storey of the wall's part with a known floor level lies below | - | `foot_below`, and `min`, `max` when out of range |
| `wall-foot` | - | add storey, when its floor level has a number | it does not lie below a storey of its part that holds a wall with a foot below its floor: a foot above 0, or a missing foot whose opening breaks `opening-in-height` with the foot at the floor | as `storeys-stack`, `opening-in-height` | `floor_level`, `level_above`, and `foot_below`, or the opening's as in `opening-in-height` (nearby: the walls, or the wall and its opening) |
| `wall-unknown` | - | add opening | the wall named is held in the BIM model | - | - |
| `size-judged` | - | add opening, when `size_judged` | a width and a height judged by the AI from a picture each have basis `assumed` (so a question, `basis-unanswered`) | - | - (nearby: the wall) |
| `arched-head` | - | add opening, when `shape` is `arched` | it carries `shape_question`, a question the BIM model holds | - | - (nearby: the wall) |
| `opening-size` | - | add opening, for the numbers given | width above 0, height above 0 | - | `width` or `height` |
| `status-unanswered` | - | add opening, in an inside wall | its status is said, or `status_question` is a question the BIM model holds ([inside the building](bim-model-inside.md#the-checks), W1.254) | - | - (nearby: the wall) |
| `leaf-size` | - | add opening, for each side of `leaf_size` that has a number | the side is above 0; unless the leaf is `sliding`, it is not over the same side of the hole | 10 mm; 25 mm where that side of the hole is `scaled` | `leaf_width` or `leaf_height`, and the hole's `width` or `height` |
| `opening-in-wall` | - | add opening, for each of offset and width that has a number | the offset is not before the first face's start nor past the last face's end; the width is not longer than the longest of the axis and the two faces; offset to offset plus width lies whole within the axis or within one face | 10 mm | `wall_length`, `reach_from`, `reach_to` (where the faces start and end along the axis), and those of `offset`, `width`, `end` that have numbers |
| `opening-in-height` | - | add opening, for each of sill and height that has a number | the sill is at or above the wall's foot (the floor level, or `foot_below` it) and not above its head; the height is not taller than the wall's face, foot to head; sill plus height is at or below the wall's head (its own height, else, for an outside wall, its storey's; a missing wall height waits; a missing foot is taken at the deepest `wall-foot` allows on that storey: 1.0 m, or 0 where a storey of the wall's part lies below) | 10 mm | `sill` (below the foot), with `wall_foot` when the wall gives a foot; or `wall_height`, `wall_foot` when given, and those of `sill`, `height`, `head` that have numbers |
| `openings-overlap` | - | add opening, when offset and width have numbers | it does not overlap another opening in the same wall along the wall and up it; when a sill or height is missing, overlap along the wall alone refuses | more than 10 mm each way | `overlap_along`, `overlap_up` (nearby: the other opening, the wall) |
| `lone-door-asked` | - | add lone door | its width is `assumed` with a question the BIM model holds ([a door by itself](#a-door-by-itself), W1.377) | - | - |
| `lone-door-has-wall` | - | add lone door | no held wall of its storey runs along it | within 10 degrees, both ends within 0.12 m of its faces | - (nearby: the wall) |
| `openings-overlap` | - | add lone door | no other lone door and no opening of its storey has its middle there | 0.3 m | `apart` (nearby: the other) |
| `chain-sum` | 7 | add dimension string, when every number is there | the chain's parts add up to the overall dimension | 1 mm per part (each part printed to the mm) | `chain_sum`, `overall`, `diff` |
| `parts-apart` | - | close storey | the storeys named in one close are each named once, and each is of another part | - | - (nearby: the two storeys of one part) |
| `floor-levels` | - | close storey, for the floor levels that have numbers | the storeys named in one close sit on one floor level | 10 mm | `low`, `high`, `diff` |
| `no-crossing` | 4 | close storey with other parts | as on add wall, between walls of different storeys named in the close | as on add wall | as on add wall |
| `lining-is-wall` | - | close storey | as on add wall ([inside the building](bim-model-inside.md#the-checks)), over all the walls of the storeys named in the close | as on add wall | as on add wall (nearby: the partition, then the walls it runs beside) |
| `walls-close` | 1 | close storey | the external walls of the storeys named make one loop, and each storey named has a wall in it: at least 3 walls, each axis end meets exactly one other external wall's end, and all are in one loop | ends meet within 10 mm | `x`, `y` of a free end and `gap` to the nearest other end, or `loops`, `walls` |
| `footprint-area` | 5 | close storey | the area inside the loop of external wall axes (of the storeys named) is positive and sane | 10 to 2,000 m2 | `area`, `min`, `max` |

<a id="a-slightly-uneven-wall"></a>
**A slightly uneven wall (W1.346, [ADR 0155](../../decisions/0155-a-slightly-uneven-wall-is-held-assumed.md)).** This shows what check 6 does with the difference between the thickness at a wall's two ends.

```mermaid
flowchart LR
    w["a wall's two faces"] --> a{"over 0.5<br/>degrees apart?"}
    a -- yes --> r["Refused"]
    a -- no --> d{"thickness at the<br/>two ends differs by"}
    d -- "5 mm or less" --> ok["held, basis as offered"]
    d -- "more, up to 10% of the average,<br/>never over 25 mm" --> h["held at its average thickness,<br/>assumed; the validator asks:<br/>one question a storey"]
    d -- "more than that" --> r
```

- **The validator decides and asks.** The caller can neither switch it on nor leave the question out. The wall's basis is `assumed` whatever was offered. A wall refused by another check leaves no question behind.
- **One question a storey** lists its uneven walls by id, and those [inside the drawing's own noise](#inside-the-drawings-own-noise). It becomes the wall's question. A question the wall came with stays asked, and names the wall too.
- **The faces stay as measured**; only the thickness is the average. So a wall saved and offered again to a new BIM model is uneven there too, and is asked about there: the doubt cannot get lost on the way.
- **Which number is used where.** The average thickness is the wall's one thickness: for its range (check 2), its match with its type (`type-thickness`), the outside girth, the thickness the list groups
  inside walls by, and a volume once one is built (none is). A thickness given apart from the faces stays the given one. Lengths, face areas and the rooms' edges follow the measured faces.
- **What rests on it is as weak as it is**, by the rule that exists (missing, then assumed): its areas, the floor of the rooms along it, the net area with its doors. No exception.
- No other check moves. The angle's 0.5 degrees is looked at first, so a short leaning wall is still refused.

<a id="inside-the-drawings-own-noise"></a>
**Inside the drawing's own noise (W1.354, [ADR 0159](../../decisions/0159-a-thickness-inside-the-drawings-own-noise-breaks-no-limit.md)).** This shows what check 2 does with a wall measured just outside its range.

```mermaid
flowchart LR
    t["a wall's measured thickness"] --> in{"inside its range?"}
    in -- yes --> ok["held, basis as offered"]
    in -- no --> n{"outside by at most one step<br/>of its own sheet's grid,<br/>and at most 5 mm?"}
    n -- yes --> h["held as measured, assumed;<br/>the one question a storey<br/>of the uneven walls"]
    n -- "no, or no step measured" --> r["Refused"]
```

- **Why one step.** A PDF rounds the ends of its lines to a grid ([how the step is read](bim-reader-job.md#the-step-of-a-sheets-grid)). A face is up to half a step off, so a thickness up to one step. On a grid of
  0.53 mm, 49.74 and 50.27 mm can be one wall type, drawn twice.
- **The limits do not move.** The wall keeps the thickness measured, not the limit's.
- **The caller gives the step** (`WallIn.grid_step`, metres); the wall keeps it, so it can be offered again. The cap (`GRID_MOST_M`) is the validator's.
- **Only what is measured.** A thickness given apart from the faces gets no such room, nor does any other check.

Why checks 1 and 5 wait for `close_storey`: one wall cannot close a loop, and the walls arrive one by one. The drawing
reader adds every external wall of a storey, then closes it. A refused close leaves the storey open and unchanged,
so the drawing reader can add a missing wall and close again. Rule 4 runs on every wall of the storey, external or not;
rules 1 and 5 look at external walls only.

Order on `add_storey`: `source-missing`, `bad-geometry`, `storey-twice`, `basis-unanswered`, `storey-height`,
`storeys-stack`, `wall-foot`. Order on `add_wall_type`: `source-missing`, `bad-geometry`, `basis-unanswered`, `type-twice`. Order on `add_wall`: `source-missing`, `storey-unknown`, `storey-closed`, `rooms-held`, `bad-geometry`,
`thickness-judged`, `basis-unanswered`, `status-unanswered`, `type-unknown`, `type-unanswered`, `inside-height`,
`faces-parallel`, `thickness` and `type-thickness` (each on the given thickness too), `printed-length`,
`no-crossing`, `lining-is-wall`, `wall-height`, `wall-taller`, `wall-foot`. Order on `add_opening`: `source-missing`, `wall-unknown`,
`storey-closed`, `bad-geometry` (kind, shape, leaf, status, mark, fire, each number's shape), `size-judged`, `basis-unanswered`, `arched-head`,
`status-unanswered`, `opening-size`, `leaf-size`, `opening-in-wall`, `opening-in-height`, `openings-overlap`, `behind-window`. Order on `add_room`: `source-missing`, `storey-unknown` and `storey-closed` (each
storey named), `parts-apart`, `floor-levels`, `bad-geometry`, `room-assumed`, `basis-unanswered`, `room-closed`, `room-edge`, `room-hides-wall`, `room-label`,
`rooms-overlap`, `room-area`, `room-height`. Order on `add_hole`: `source-missing`, `storey-unknown`, `storey-closed`, `bad-geometry`, `basis-unanswered`, `hole-in-storey`, `holes-overlap`, `storey-unknown` and `hole-under` (the storey below). Order on `add_backing`, also after its storey is closed: `source-missing`, `wall-unknown`, `bad-geometry`, `behind-on-outside`, `behind-not-said`, `basis-unanswered`, `behind-in-wall`, `behind-window`. Order on `add_ceiling_hole`: `source-missing`, `room-unknown`, `storey-closed`, `bad-geometry`, `basis-unanswered`, `ceiling-hole-slope`, `ceiling-hole-in-room`, `ceiling-holes-overlap`. The three calls on a roof: [their own page](bim-model-roof.md#roof-checks). Order on `close_storey`: `storey-unknown` and `storey-closed` (each
storey named), `parts-apart`, `floor-levels`, `no-crossing`, `lining-is-wall` and the room rules (across parts), `walls-close`, `footprint-area`.

<a id="any-order-of-adds"></a>

### Any order of adds (W1.229)

The BIM model is valid after every add, so a rule that joins two elements runs on the add of **either** one, whichever
comes last. A storey, a wall type, a wall, an opening and a room never change once held. This shows where each such rule runs.

| Rule joins | Runs when the one comes last | and when the other comes last |
|---|---|---|
| two storeys of a part (`storeys-stack`) | add storey | add storey |
| a wall's foot and a storey below (`wall-foot`) | add wall | add storey |
| an opening, a foot not read, a storey below | add opening (`opening-in-height`) | add storey (`wall-foot`) |
| two walls of one storey (`no-crossing`, `lining-is-wall`) | add wall | add wall |
| two walls of different parts on one floor (the same two) | close storey, when the parts close together | the same |
| two openings of a wall (`openings-overlap`) | add opening | add opening |
| a room and a wall of its storeys (`room-hides-wall`, `room-edge`) | add room | never: `rooms-held` refuses the wall |
| two rooms (`rooms-overlap`, `room-label`) | add room | add room |
| a hole and the rooms or walls of its storey (`hole-in-storey`) | add hole | never broken: a later room only adds floor, and `rooms-held` refuses the wall |
| two holes (`holes-overlap`); a hole and the storey below (`hole-under`) | add hole | the same; never: the storey must be held first |
| what is behind a wall and that wall's windows (`behind-window`) | add backing | add opening, where the storey is not closed; a closed one takes no more windows |
| a hole in a ceiling and its room, and two of them (`ceiling-hole-in-room`, `ceiling-holes-overlap`) | add ceiling hole | never: the room must be held first; the same. A hole added later in the floor above refuses nothing: what both open comes off once |
| a room and a wall or room of another part | close storey, when the parts close together | the same |
| a wall and its storey or type; an opening and its wall | add wall; add opening | never: the storey, type or wall must be held first |

Gaps known: parts of one floor that close apart are not compared with each other (P264); two walls a fraction of a
degree off parallel can pass in one order and be refused in the other (P265); a wall that spans storeys is not
compared with the storey above (P266). Nothing held can be changed or taken out, so a refused add or close may mean
building the BIM model again, and a floor level not read can never be filled in (P267).

### Check 1, walls-close, step by step (level 3)

This shows how `rules.walls_close` walks the wall ends: first each end must meet exactly one other end, then it
follows the joins and counts loops.

```mermaid
flowchart TD
    start["external walls<br/>of the storey"] --> n{"3 or more?"}
    n -- no --> r0["Refused: walls<br/>(a loop needs 3)"]
    n -- yes --> ends["list every axis end<br/>(2 per wall)"]
    ends --> each["for each end: the ends of<br/>other walls within 10 mm"]
    each --> one{"exactly one?"}
    one -- "none" --> r1["Refused: x, y, gap<br/>to the nearest end<br/>(a wall missing or short)"]
    one -- "2 or more" --> r2["Refused: x, y, ends_met<br/>(an extra wall, or read twice)"]
    one -- "yes" --> pair["pair the two ends"]
    pair --> walk["walk: from a wall's far end<br/>to the end it is paired with,<br/>until back at the first wall"]
    walk --> loops{"walls left<br/>not walked?"}
    loops -- "yes: start a new loop" --> walk
    loops -- "no" --> count{"one loop?"}
    count -- no --> r3["Refused: loops, walls<br/>(a garage, a scale bar?)"]
    count -- yes --> ok["the loop's corners,<br/>then check 5 on its area"]
```

### Choices made here (open to the manager)

- **Faces in, not an axis.** Check 6 needs two faces to test; an axis and a thickness would pass it by construction.
- **Footprint on the axes.** Check 5 uses the centreline loop, as the loop check does. The outer-face area is larger
  by about half a thickness times the perimeter; both are far inside 10 to 2,000 m2 for a house.
- **Printed length against the axis.** Check 3 compares the axis length. A printed external dimension is often to the
  outer face; the drawing reader must turn it into an axis length (say so in `source.how`) before it adds. Parking lot P222.
- **Dimension strings are kept** in the BIM model as evidence (ids `D<n>`), not tied to a wall yet. Parking lot P222.
- **One basis for a wall's face points** (part B). The eight coordinates are read together off one drawing, so they
  share one basis and one question; the printed length and every dimension are their own `Value`s. A wall's derived
  numbers (axis length, thickness) take the faces' basis, or `dimensioned` once a printed length matched (check 3).
- **A question id must be asked first.** `basis-unanswered` refuses an id the BIM model does not hold, so a drawing reader
  cannot point at a question nobody can see.
- **A number that is not there waits.** Check 7 runs only when every part has a number; check 3 only when the printed
  length has one. The missing part's question carries it to the estimator.

## Tests

`tests/test_bim_model.py`, default suite, standard library only. Buildings drawn by code: a 10 x 8 m box of four
external walls, 300 mm thick, mitred corners, then broken on purpose. Each rule has a pass test and must-refuse tests
that assert the rule id and its numbers; the contract tests assert the refusal's shape, the unchanged state after
every refusal, and stable ids.

| Rule | Tests (name prefix in `tests/test_bim_model.py`) |
|---|---|
| contract: `source-missing`, `bad-geometry`, `storey-closed`, ids, snapshot | `test_contract_` |
| `basis-unanswered`, value shape (ADR 0097) | `test_basis_` |
| `bad-question`, grouping one per cause and storey | `test_questions_` |
| `faces-parallel` (6), a slightly uneven wall | `test_check6_` |
| `thickness` (2), a wall inside the drawing's noise | `test_check2_` |
| `printed-length` (3) | `test_check3_` |
| `no-crossing` (4) | `test_check4_` |
| `chain-sum` (7) | `test_check7_` |
| `walls-close` (1) | `test_check1_` |
| `footprint-area` (5) | `test_check5_` |
| `storey-unknown`, `storey-twice`, `storey-height`, `storeys-stack` | `test_storey_` |
| `wall-height`, `wall-taller`, a wall's height | `test_height_` |
| `wall-foot`, a wall's foot below the floor level, a garage door below the floor (a made-up 6 m garage wall), the face from foot to head; a storey added below afterwards, with a foot given or missing | `test_foot_` |
| `thickness-judged` | `test_judged_` |
| quantities: face areas, centre line, outer girth | `test_quantity_` |
| the outer face of a closed floor (W1.331) | `tests/test_outer_face.py` |
| parts of a building: `parts-apart`, `floor-levels`, a stack for each part, one floor closed across parts (a 10 x 8 m two-storey block with a 4 x 3 m wing 3.1 m high) | `test_parts_` |
| `lining-is-wall` across parts, at the close, walls added in either order | `test_lining_is_wall_is_judged_across_parts` |
| openings: `wall-unknown`, `size-judged`, `arched-head`, `opening-size`, `opening-in-wall`, `opening-in-height`, `openings-overlap`; net wall areas and opening totals by hand on the block and wing, openings on both storeys; an opening on a face longer than the axis (a made-up bay face, a door near a corner, a wall cut the same way at both ends) | `test_opening_` |
| inside doors (W1.254): `leaf-size`, `status-unanswered` on an opening, the new words and numbers, the hole from the leaf, doors by size | `tests/test_bim_doors.py` |
| inside the building (W1.228): wall types, type, status, own height, `lining-is-wall`, length and gross area by type | `test_type_`, `test_status_`, `test_thickness_`, `test_inside_`, `test_lining_is_wall_`, `test_partitions_by_type_` |
| holes in a floor (W1.272) | `tests/test_bim_holes.py` |
| holes in a ceiling (W1.419) | `tests/test_bim_ceiling_holes.py`; on the list, `tests/test_joblist_holes.py` |
| roofs (W1.330) | `tests/test_bim_roof.py` |
| answers, what is read by eye (W1.272) | `tests/test_bim_answers.py` |
| rooms (W1.232): the room checks, any order of adds, regions, floor and ceiling area, the floor check | `tests/test_bim_rooms.py` |

## Code map

| Box | File |
|---|---|
| inputs and answers: `Source`, `Basis`, `Value`, `Question`, `StoreyIn`, `WallTypeIn`, `WallIn`, `OpeningIn`, `LeafSize`, `DimensionString`, `RoomIn`, `Told`, `HoleIn`, `Under`, `Hole`, `BackingIn`, `Backing`, `CeilingHoleIn`, `CeilingHole`, `Edge`, `WallType`, `Wall`, `Opening`, `Room`, `Accepted`, `Refused` | `bim/bimmodel/elements.py` |
| quantities read from the BIM model: wall height, face height, face areas, centre line, outer girth; opening area and perimeter, a wall's gross, openings and net areas, totals, the outer face of a closed floor; partitions by type, floor and ceiling area by room (`Covered`), whether a room's floor is the sheet's print ([its rule](bim-model-inside.md#a-print-larger-than-its-space), W1.337), inside doors by size | `bim/bimmodel/quantities.py` |
| the hole's height from the leaf's, before the add | `bim/bimmodel/leaf.py` |
| `BimModel`: add calls, `ask`, contract order, ids, snapshot | `bim/bimmodel/bimmodel.py` |
| the checks, one function per rule id | `bim/bimmodel/rules.py`; on rooms `bim/bimmodel/room_rules.py`; on holes in floors and ceilings `bim/bimmodel/hole_rules.py`; on a door by itself `bim/bimmodel/lone_door_rules.py`, tests in `tests/test_lone_doors.py`; on roofs `bim/bimmodel/roof_rules.py` |
| roofs: what is held, and the adds (`RoofAdds`, a part of `BimModel`) | `bim/bimmodel/roof_elements.py`, `bim/bimmodel/roof_adds.py` |
| roofs: slope areas, side lengths, totals | `bim/bimmodel/roof_quantities.py` |
| rooms: the empty regions between walls; the floor check | `bim/bimmodel/regions.py`, `bim/bimmodel/floor_check.py` |
| plain geometry: distances, angles, crossings | `bim/bimmodel/geometry.py` |
| the public names | `bim/bimmodel/__init__.py` |

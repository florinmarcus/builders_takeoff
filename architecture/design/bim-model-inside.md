# BIM model, inside the building: partitions, linings, inside doors, rooms (W1.227)

**What this page is for:** what the BIM model must hold so that code can read partition and lining areas by type,
door counts by size, and floor, ceiling, wall finish and skirting quantities by room. **Built (W1.228): step 1's part**
(wall types; type, status and own height on inside walls; their checks; length and gross area by type). **Built
(W1.232): rooms** between walls, their checks, floor and ceiling area by room, the empty regions and the
[floor check](#the-floor-check). **Built (W1.254): inside doors**, their size, tag and count ([result](../results/inside.md#result-of-inside-doors)). **Built (W1.293): wall areas from a height read on a sheet**, on [the list](quantities.md#wall-areas), with skirting (W1.272). **The rest is designed, not built**: linings, and wall finish split by what is behind it. Both pilot firms need it ([ADR 0112](../../decisions/0112-both-pilot-firms-first.md)): the first
prices whole buildings, the second prices dry lining, partitions and decoration inside existing ones.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim model](bim-model.md) → **this page**.
> The add contract, `Value`, `Basis`, questions and refusals are [bim model](bim-model.md)'s and do not change. The
> reading side extends [a whole job](bim-reader-job.md).

## Where it sits

This shows what each quantity is read from. Partitions and linings come from walls; finishes come from rooms.

```mermaid
flowchart LR
    type["wall type<br/>mark, use, frame, thickness"] --> wall
    type --> lin
    wall["wall (built)<br/>+ type, status,<br/>own height when inside"] --> qa["partition area, one side<br/>by type: gross (built)<br/>by thickness on the list:<br/>gross and net (built)"]
    wall --> lin["lining: a new layer<br/>on one face of a held wall"]:::todo --> ql["lining area by type<br/>gross and net"]:::todo
    wall --> open["opening (built)<br/>+ mark, leaf, status"] --> qd["door count by size"]
    open --> qa
    open --> ql
    wall --> room["room (built, no linings yet):<br/>outline whose edges name<br/>wall faces and linings"]
    lin --> room
    room --> qf["floor and ceiling<br/>area (built)"]
    room --> qr["room wall area less doors;<br/>skirting length<br/>(built, on the list)"]
    open --> qr
    classDef todo stroke-dasharray: 5 5
```

**Reused as built:** `BimModel` and its refusals; `Value`, `Basis`, `ask`; `WallIn` faces, own `height`; `add_opening`
and its checks (it already takes a door in an inside wall); `wall_areas` (gross, deducted and net for each face).

**What the code got wrong inside a building** (each run on 26 Dec against `bim/bimmodel`; the first three are fixed
by W1.228, the fourth for gross area; net waits for step 2):

| Before W1.228 | Why it matters | Here |
|---|---|---|
| a 75 mm wall is refused (`thickness`, 100 to 600 mm) | thin stud partitions are real | the range depends on where the wall is |
| an inside wall with no height takes its storey's floor-to-floor height (3.0 m, not its own 2.7 m) | it runs through the floor above: the area is too big, with no mark | an inside wall must say its height, or say it is missing |
| a lining 120 mm deep, offered as a wall against an existing wall, is accepted as a second wall | the lining would count as a partition | a lining is its own object, never a wall |
| one door with a missing height makes the net total of every wall missing | one unread door would blank a whole list | totals say what they cover (`Covered`, below) |

## The objects and their fields

Every add also has a `Source`. "V" is a `Value`: a number, its basis, its question.

| Object | Fields | Notes |
|---|---|---|
| `WallTypeIn` (built; id `T1` ...) | `mark` (as printed; a legend row with no mark, only a hatch, gets "row 1", "row 2" from code); `use`: partition, lining; `frame`: metal stud, timber stud, twin frame, shaft wall, block or brick, glazed, board on wall, not said; `thickness` V or none (overall, boards included) | one row of the drawing's wall legend or type schedule. Layers and fire rating can wait |
| `WallIn` (built, with its 5 new fields) | `type`: a T id or none; `type_question`; `status`: new, existing or none; `status_question`; `own_wall`: yes when a wall close beside another was looked at twice and is no lining | none means "not said". Outside walls added as today say neither and are listed as "not said" |
| `LiningIn` (new; id `L1` ...) | `wall`: a W id; `face`: a or b; `start` V, `length` V (along the wall's axis, as an opening's `offset`); `height` V (from the floor); `depth` V (host's face to the lining's room face, any gap included); `type`, `type_question` | always new work. `start` and `length` are on the host's face, so at a corner each lining is as long as the face it covers. An old lining is part of the existing wall. The host may be an inside or an outside wall |
| `OpeningIn` (built, its new fields by W1.254) | `kind` gains `opening` (no door in it); `mark` or none; `leaf`: single, pair, sliding, not said; `leaf_size`: width V and height V (a pair: both leaves together), or none; `fire`: the printed rating, none, or not said; `status` and `status_question` as a wall's | `width` and `height` stay the hole in the wall, used for areas. A schedule may print the leaf: that goes in `leaf_size` ([the hole from the leaf](#the-hole-from-the-leaf)) |
| `RoomIn` (built, W1.232; id `R1` ...) | `storey`, `with_parts` (the other parts' storeys on that floor, as in `close_storey`); `names` (one, or more when open plan; none when not read) and `names_question`; `label_at` (where the name is printed: one place or more, as a plan may print one name twice); `loops` (the outline; a second loop round anything standing free inside); `outline_basis`, `outline_question`; `height` V (floor to ceiling); `ceiling`: flat, sloping or stepped, none (a stair or a void), not said; `ceiling_told` (W1.272: basis, source and question, when another sheet or the estimator said it); `printed_area` V or none | each loop is a ring of edges |
| edge of a loop | two points, and what is there: `wall` (W id and face), `lining` (L id), `end` (the end of a wall or lining: its id), `other` (a pier or column drawn but not held: its candidate id), `open` (rooms run into each other), `assumed` (a line code drew across a gap) | `open` and `assumed` edges carry no finish and no skirting; the rest do |

**Choices**

- **"Existing with a new lining" is not a third status.** It is an existing wall that holds a lining. One fact in one
  place, and each face can have its own lining.
- **A wall to be removed is not held.** The BIM model is the finished building. Removals go in the run report with
  their lengths.
- **A partition ends at the face of the wall it meets**, so its axis length is its boarded length. Two partitions that
  cross are offered as three walls (`no-crossing`, built).
- **Linings that meet in a corner.** Lining area is the area of the host's face it covers. The room's edges are the
  linings' room faces, run on or cut back by code to where they meet, at inside and outside corners alike.
- **A blocked-up doorway** is a short new wall between two pieces of the existing one: the existing wall is offered in
  two. It is not an opening, so a lining over it loses nothing. That lining is offered once per piece of wall.
- **Two heights, two uses.** A partition's `height` is its own, often up past the ceiling. A room's `height` is floor
  to ceiling, and wall finish uses that one. A greatest height printed for a wall type is a limit, not any wall's own height.
  **The one assumption (W1.293, W1.295)**: an inside wall with no height of its own printed takes the ceiling height of the rooms on its two sides, `assumed`, when they have one and are
  flat, or those of one side when nothing is known of the other ([ADR 0164](../../decisions/0164-a-wall-with-one-known-side-takes-that-sides-height.md), proposed); it asks whether they stop at the ceiling. Beside two heights or a slope it takes the highest flat ceiling ([ADR 0188](../../decisions/0188-a-wall-between-two-heights-goes-up-to-the-highest-flat-ceiling.md), proposed). A taller door printed in it takes it up to the door's head ([ADR 0177](../../decisions/0177-a-printed-door-wins-over-an-assumed-wall-height.md), proposed). Else that wall has no area ([how](quantities.md#wall-areas), [ADR 0128](../../decisions/0128-an-inside-wall-stops-at-the-ceiling-until-answered.md), [0129](../../decisions/0129-inside-walls-wait-for-a-height-one-by-one.md)).
- **The BIM model names no NRM section.** Type, frame, status, leaf and fire rating are there for the mapping to choose
  an item with.

<a id="the-hole-from-the-leaf"></a>
**The hole from the leaf.** A plan gives a hole's width, never its height. If the schedule prints only the leaf, the
hole's height would be missing, and so would the net area of every partition with a door. So the hole's height is the
leaf's plus 50 mm for the frame, `assumed`, under one question for the job. If 50 mm is wrong by 30 mm, a 0.9 m door
moves by 0.03 m2. With no height printed at all it is missing.
Built (W1.254): `hole_height_from_leaf` in `bim/bimmodel/leaf.py`, called before the add. Two jobs' schedules print both: the
hole is 49 mm taller than the leaf on F-007 and 47 mm on B-004.

## The quantities

Plain code, read only, in `bim/bimmodel/quantities.py`. Built: `partitions_by_type`, length and gross area by storey, type and status (W1.228); `floor_area` and
`rooms_by_storey`, floor and ceiling area (W1.232); `inside_doors_by_size` (W1.254); `wall_areas` and `total_wall_areas`, which can leave openings of no known size in (W1.293). Built in `bim/joblist/lines.py`, for the list: skirting (W1.272), and a room's wall area up to its ceiling (W1.293), not split
by what is behind it. The other rows are not built. Each total is a `Covered`: the sum over the elements with
every number, plus the ids left out and why. It is printed as "at least", never as the total, while anything is left out; with nothing in it (a storey that holds only a stair) the total is missing, never 0, and not whole.

| Quantity | How | Later used for (our item; NRM 1; NRM 2) |
|---|---|---|
| partition by type and status: length; area one side, gross and net; area of both faces, net | axis length; the mean face from `wall_areas`; face a plus face b | `int_wall.*`; 2.7.1; section 20 for framed ones |
| lining by type: length; area gross and net | `length` x `height`; less the host's openings where they fall inside the lining | `wall_finish.stud_lining_finish`, `plasterboard_board`; 3.1.1; section 20 |
| doors by leaf size, leaf, fire rating and status | a count. With no printed leaf size: by printed hole size; with neither, one size group, "not printed", its measured widths beside it. Still split by leaf, fire, status and storey | `int_door.*`; 2.8.1; section 24 |
| floor and ceiling area by room | area inside the outline less inner loops, less [the holes](#a-hole-in-a-floor) in it (floor) or above it (ceiling); the printed area only where the room has no outline ([a print beside its space](#a-print-larger-than-its-space)). Ceiling only when `flat`, its basis no better than that of what told us so; a stair or void has neither; the rest are listed | `floor_finish.*`; 3.2.1; section 28. `ceiling.*`, `false_ceiling.*`; 3.3.1, 3.3.2; sections 20, 28, 29, 30 |
| wall finish by room, split by what is behind it: lining, or wall by status (new, existing, not said) and inside or outside | each edge x the lower of the ceiling and its wall's or lining's head; above a low lining the strip is its host's; less openings on those edges up to that height. An existing wall whose height is missing is taken to reach the ceiling, `assumed`, with its question. Reveals not included, and said | `wall_finish.*`; 3.1.1; sections 28, 29 |
| skirting by room | the same edges' length less the width of every opening that reaches the floor | `floor_finish.*_skirting_m`; 3.2.1; section 22 |

- **Gross and net are both always given.** Our NRM 1 cards for 2.7.1 and 3.1.1 leave door openings in; our finish items
  say net. The mapping picks one per item. What NRM 2 takes off, and where we differ: [how we measure](measuring.md#where-we-differ-from-nrm-2).
- **The map has gaps.** `method/nrm2-map.v1.json` holds no block wall, so a block partition in a trade package is refused
  there (ADR 0107) until its section is added.
- **A wall with no type** is in a group "type not given", never spread over the other types.
- **Scoring** ([evals](evals.md)): a line is an item, storey, unit and quantity, scored in bands. So type and storey
  must be right as well as the area.

**Worked example** (made up; the partition checked in the built code). A room 6.0 x 4.0 m inside existing walls. A new
100 mm partition 2.7 m high splits it across the 4.0 m side; its near face is 3.0 m from the west wall; one door 0.9 x
2.1 m. The west wall gets a lining 50 mm deep, 2.7 m high, round one window 1.2 x 1.2 m. Ceiling at 2.4 m, above
the window's head.

| Read | West room | East room | Both |
|---|---|---|---|
| partition: one side gross, net; both faces net | | | 10.80, 8.91; 17.82 m2 |
| lining: gross, net | | | 10.80, 9.36 m2 |
| doors 0.9 x 2.1 | | | 1 |
| floor (= ceiling) | 2.95 x 4.0 = 11.80 | 2.90 x 4.0 = 11.60 | 23.40 m2 |
| skirting | 13.90 - 0.90 = 13.00 | 13.80 - 0.90 = 12.90 | 25.90 m |
| wall finish to the ceiling | 33.36 - 1.89 - 1.44 = 30.03 | 33.12 - 1.89 = 31.23 | 61.26 m2 |

## What the AI labels, what code measures

The rule stays: code finds, the AI names by id, code measures; no number from the AI. For walls no finder gives whole, today's rough
reading departs from it: [a known exception to principle 3, waiting for Florin](bim-reader-job.md#known-exception). The answer shape is
[the job design's](bim-reader-job.md#labels-one-answer-shape-one-closed-set-for-each-kind-of-id). Changes to its sets:

| Id | The AI says | Code does |
|---|---|---|
| C, wall candidate | a pair. `kind`: outside wall, inside wall, lining, party wall, pier, not a wall. `status`: new, existing, to be removed, cannot tell. **Replaces the one label "existing wall"**, which lost whether the wall is inside or outside | faces, length, thickness. For a lining: host wall, face, start, depth |
| Y, a row of the wall legend or type schedule (new) | `use` and `frame`; as a pick, which row a wall is drawn as | the mark and thickness from the row's text; a tag printed at a wall is matched to its row by code first |
| K, opening candidate | adds: inside door single, pair, sliding; opening with no door | place and width; size by the tag's schedule row |
| G, gap between wall ends | adds: `open between rooms` | the line and its length |
| N, a text item inside the building (new) | room name, or not a room name | the text, its place, a printed area beside it |
| RG, a room's region | its ceiling: flat, sloping or stepped, none, cannot tell | nothing: a word, not a number |
| height of a type or a ceiling | picks which printed height applies (V or L ids) | the number, from the page's text |

Doubtful, so the second labeller sees them: every lining, every new wall beside another (`own_wall`), every "cannot tell", every wall whose measured thickness is
more than 25 mm from its type's.

## Rooms: found by code from what the BIM model holds

This shows how a room gets its outline, and where each failure goes.

Built (W1.232) in `bim/bimmodel/regions.py`: the empty regions, the free wall ends (each G) and the lines that close a
gap. Which line closes which gap is the caller's: the AI's word by id.

```mermaid
flowchart TD
    held["walls (doors do not break them)<br/>and linings of one floor,<br/>all its parts"] --> empty["code: the empty regions<br/>between the wall bodies"]
    empty --> n{"the region?"}
    n -- "closed, one name" --> ok["RoomIn, edges name<br/>their wall, lining or end"]
    n -- "closed, no name" --> q0["held with no name,<br/>a question: cupboard, shaft,<br/>or a name not read?"]
    n -- "closed, two or more names" --> g1{"free wall ends<br/>that could join: G?"}
    n -- "leaks to the outside" --> g2{"free wall ends<br/>that could join: G?"}
    g1 -- "no" --> two["one room, both names,<br/>a question (open plan)"]
    g2 -- "no" --> p{"area printed<br/>by the name?"}
    g1 -- "yes" --> lab{"the AI labels G"}
    g2 -- "yes" --> lab
    lab -- "wall line through<br/>an opening" --> w["a wall, faces assumed<br/>(job design)"] --> empty
    lab -- "open between rooms, or not sure" --> parts{"does the line part anything?<br/>(open lines)"}
    parts -- "yes, open" --> o["edge: open"] --> ok
    parts -- "yes, not sure" --> a["edge: assumed; the whole<br/>outline assumed, a question"] --> ok
    parts -- "no, and no wall or<br/>door seen there" --> goes["the line goes: one space, all its<br/>names, assumed, a question"]
    p -- "yes" --> pa["held with the printed area only:<br/>floor known, the rest<br/>missing, a question"]
    p -- "no" --> no["not held: listed,<br/>'room found, not closed'"]
```

- **Which line parts nothing** is [the reader's rule](bim-reader-job.md#open-lines) (W1.336, W1.349): one the AI calls open, over 2 m; and, whatever the AI calls it, one that stands on nothing beside a nameless space, with no area printed on either side.
- **A gap is never closed silently.** Up to 10 mm is a join, as today. Anything wider is a G for the AI, an `assumed`
  edge with its question, or no outline.
- **An assumed edge has no finish and no skirting.** Its length is listed, since a wall may stand there.
- **Rooms do not wait for `close_storey`.** On real plans many
  storeys do not close (the finders' last run: 0 of 5 jobs; the prototype: 3 of 5), and
  a fit-out may show only part of a floor. A room needs only the walls round it.
- **What a region is.** Code lays every wall body on a 0.1 mm grid, cuts all their sides where they meet, and walks
  round each empty space. A gap of 10 mm or less between two walls is a join; a slit that narrow is no room. A piece
  shorter than one step of that grid, as where two walls' corners meet a hair apart, is no edge, and its neighbours meet, while over three pieces are left (W1.417). Each edge
  names the wall and the face, or the end, it lies on.
- **A pier or a thin glazed screen is not a wall held.** A screen under 50 mm thick would be refused as a wall, so it is
  a line of kind `other`, with its id, and so is a pier's side. An `other`, `open` or `assumed` edge that runs along a face or an end of a wall held is
  refused (`room-edge`).
- **Order of adds on a storey:** types, existing and outside walls, new walls, linings and openings, rooms, then the close where there is one. A wall
  found after the rooms means the whole job is rebuilt, as the job design says.

<a id="a-hole-in-a-floor"></a>
### A hole in a floor (built, W1.272)

A stairwell, a lift or a void cuts the floor of one storey and opens the ceiling of the one below. Without it the landing's floor is far too large.

```mermaid
flowchart LR
    sp["a space with no floor, its word<br/>printed in it: a lift, a void,<br/>a stair on the top storey"] --> h
    eye["read by eye:<br/>two printed sizes"] --> h
    st["a stair as drawn in a room, on any storey,<br/>sure of its outline; assumed and asked,<br/>no storey below named"] --> h
    h["HoleIn: storey, outline,<br/>source, basis, question<br/>under: storey below + shift"] -- "add_hole, after the rooms" --> c{"hole-in-storey<br/>holes-overlap<br/>hole-under"}
    c -- "fails" --> r["Refused"]
    c -- "passes" --> held[("holes, ids H1 ...")]
    held --> f["floor_area of its rooms:<br/>less what they share"]
    held -- "moved by the shift" --> cl["ceiling_area of the rooms below:<br/>less what they share"]
```

- **`under`** says whose ceiling it opens, and `shift`: what to add to a place on the hole's plan to get the same place on that storey's plan, since each
  storey has its own origin. It has a basis of its own. Not known: none, and no ceiling changes.
- **A space with no floor makes a hole itself** (W1.313): `held._open_spaces` offers its outline before the storey closes, so the ceiling under it is open and not asked about. Only where the
  sheet itself says what it is: labelled a lift, a void or a stair, **and that word printed inside its outline**, as its name or as another text (`held.WORDS`). No limit on width or size.
  - **Why the word:** the label "void" means two things, open to below and a dead space between two walls. A strip behind a wall is no opening in the ceiling under it.
  - A stair counts on the top storey read only: one with a storey above may only go up. A shaft may start on its own floor.
  - No word, no place found below, or an outline that is itself a guess (`assumed`): nothing comes off, and the question stays.
  - **Known limit:** a saved reading keeps the texts that look like a room's name: by their words, or written in the same style as the names. "VOID" in another style is not among them, so its question stays.
- **Every hole comes off here, whatever its size.** Which small ones stay in is [the measuring standard's](measuring.md#holes), not the BIM model's.
- **The room's outline stays whole.** So the floor check, a room's sides and its own ceiling do not change; only its floor area does.
- **The basis** of the area is the weakest of the outline's and the hole's (for a ceiling, the shift's too).

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `bad-geometry` | 3 or more corners, finite, the sides cross nowhere, 0.01 m2 or more; no part of it is `missing` | - | a figure of eight |
| `hole-in-storey` | the hole lies in the rooms held on its storey and the inside walls between them; so it is never under or beyond an outside wall, also where the outside walls do not close | 10 mm a side | a stairwell through the front wall; a hole before its rooms |
| `holes-overlap` | two holes of a storey share under 0.01 m2 | - | one hole read from two sheets |
| `hole-under` | the storey below is held, of the same part, and its floor is lower (a level not read waits) | - | the storey above; the storey itself |

<a id="a-hole-in-a-ceiling"></a>
### A hole in a ceiling (built, W1.419)

A roof light opens the ceiling of the room it is in and cuts no floor. It belongs to that **room**, so a flat and a sloping ceiling use the same element ([ADR 0198](../../decisions/0198-a-roof-light-is-a-hole-in-its-own-room-s-ceiling.md)).

```mermaid
flowchart LR
    h["CeilingHoleIn: room, outline,<br/>source, basis, question,<br/>kind: roof light"] -- "add_ceiling_hole, after the room,<br/>before the storey closes" --> c{"ceiling-hole-slope<br/>ceiling-hole-in-room<br/>ceiling-holes-overlap"}
    c -- "fails" --> r["Refused: nothing comes off,<br/>whoever offers it asks"]
    c -- "passes" --> held[("ceiling holes, ids L1 ...")]
    held --> cl["ceiling_area of its room: less its share,<br/>but not what a hole in the<br/>floor above has opened already"]
```

- **Over a wall, or into another room's ceiling: refused, never split.** It may be one light read a little off, or a wall misread; which room it is in is a question.
- **It may run on over a space with no ceiling**, a stair or a void: only its share of its own room comes off.
- **Over a hole in the floor above:** only what is still ceiling comes off, in whatever order the two were added.
- **In a room whose ceiling is in none of the BIM model's storey totals** (`rooms_by_storey`: sloping or stepped, none, not said) it is held and counted, and those totals do not move. The list is wider: it has a line for a
  ceiling not said, taken as flat, and for a sloping or stepped one, by its area on plan and in doubt. Off those lines, and the list's total, the roof light does come.
- **Where the ceiling slopes** the size on plan is less than the true one: held only as `assumed`, with a question. No pitch is guessed.
- **Its whole size comes off here**, whatever it is; which small ones stay in is [the measuring standard's](measuring.md#holes). Count and size stay in the BIM model, also under 1 m2.
- **Not in the IFC file yet**, as holes in a floor are not. **No reading offers one yet**: [roof lights](bim-reader-job.md#roof-lights-w1419-element-built-reader-designed).

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `room-unknown` | its room is held | - | a room not held |
| `bad-geometry` | as a hole in a floor; `kind` is in the closed list | - | a figure of eight |
| `ceiling-hole-slope` | in a sloping or stepped ceiling its outline is `assumed` | - | a size off the plan said to be `scaled` |
| `ceiling-hole-in-room` | it lies in its room, or runs on into a space with no ceiling | 10 mm a side | a box over a partition; a room with no outline |
| `ceiling-holes-overlap` | two on a storey share under 0.01 m2 | - | one light read twice |

<a id="floor-that-a-person-gave"></a>
### Floor that a person gave (built, W1.470)

A space held with no floor may hold some: a hall read as a stair. A person says how much, and not where. So it is an area with no outline of its own, on the room that has one ([ADR 0217](../../decisions/0217-a-person-says-how-much-of-a-space-is-floor.md)).

```mermaid
flowchart LR
    x["FloorSaidIn: room,<br/>floor (said, its question),<br/>has a ceiling: yes, no, not said,<br/>source"] -- "say_floor, after the rooms and<br/>holes, before the storey closes" --> c{"floor-said"}
    c -- "fails" --> r["Refused: nothing is held,<br/>and the list says so"]
    c -- "passes" --> held[("floor_said, by room")]
    held --> f["said_floor_area; said_ceiling_area,<br/>less what is open to the floor above"]
```

- **0 is held too**: a person judged that none of it is floor.
- **The room does not change**: its outline, the floor check and its "no floor" stay. `rooms_by_storey` leaves it out as before; the list adds it, as said.
- **A hole that the space cut by its own outline does not count against it**: it says "no floor here", which is what the person judges.
- **Also in a room with a floor of its own** (W1.498): a person says how much of it has none, and the BIM model holds how much is floor, from 0 to what no hole or other room covers.
  Then `floor_area` is that number, with the weakest basis of all that goes into it: the outline, each hole that comes off, and the m2 said. So "said by the estimator" never covers a guess or something read by eye. Which holes come off is decided in one place, `floor_said.holes_off`. The room's ceiling is not touched, and nothing is said of one here. Where the holes held leave less than 0.25 m2 of floor, the answer is about them, so they do not count against it ([ADR 0233](../../decisions/0233-a-person-says-how-much-of-a-room-has-no-floor.md)).
- In code: `bim/bimmodel/floor_said.py`. Not in the IFC file.

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `room-unknown` | its room is held | - | a room not held |
| `basis-unanswered` | said by the estimator, with a question that holds the answer | - | a number with no question |
| `floor-said` | one a room; 0 or more; no more than the outline less what other rooms and holes cover; a ceiling only in a space with no floor | 0.005 m2 | a second one; more than fits; a ceiling said of a room that has its own |

A stairwell found on a drawing: `bim/reader/job/stair_offer.py` offers it (W1.326, [stairs](bim-reader-job.md#stairs)), built and tested on drawn storeys; no reading calls it, and none may yet, but for one thing the list does by itself: it takes a stair off the room it is drawn in, assumed and asked ([W1.372](quantities.md#stair-opening)). The stairs failed on new houses (W1.340), were mended on those (W1.345), and wait for a new blind test (P430). Not built: code that finds a crossed-through opening on a joist plan (P321).

<a id="which-part-stands"></a>
### Which part of a wall stands (the pieces built, W1.529; no run calls them yet)

On an altered house some walls stand already, and one wall may be old for half its length. The plan of the floor as it is now, laid over the new one, tells them apart ([ADR 0254](../../decisions/0254-a-held-wall-says-which-part-of-it-stands.md)). Code alone does it; the AI is not asked.

```mermaid
flowchart LR
    m[("the walls held,<br/>their ends moved<br/>and joined")] --> l
    n["the lines of<br/>the new plan"] --> l
    o["the lines of the old plan<br/>of this very floor"] --> l{"old_plan.lay: one place where both faces<br/>of a third of the held walls or more<br/>lie on old lines, 50 mm off at most,<br/>and no other place<br/>comes within 90% of it?"}
    l -- "no" --> w["why not, in words;<br/>no wall gets a part"]
    l -- "yes" --> p["each wall from its start:<br/>stands, new, not clear"]
    p -- "add_wall_parts" --> c{"wall-parts"}
    c -- "fails" --> r["Refused"]
    c -- "passes" --> h[("wall_parts, by wall")]
    h --> q["walls_by_state,<br/>centre_line_by_state,<br/>outer_girth_by_state"]
```

- **A record beside the wall.** `status` ("new", "existing") is another thing: it decides how thick a wall may be, and is never written here. No wall, length, room or close changes by a part.
- **After the walls are held**, never on the strips: their ends are moved and joined first, and a part laid before that could lie past its wall.
- **The rule and its numbers are those of the try** ([old or new](evals.md#old-or-new-a-try-w1521)), held together by a test. Eight of 11 floors fitted there, and of what it called 98.7% was right.
- **The three make up the length of today.** Along the middle each side of the ring is split by its own wall. Round the outside a corner goes with the end of its own wall, and the step between two walls in one line with the part at that end of the thicker one. A thickness that is missing leaves the outside unknown by state too.
- **A floor where the old plan does not fit, or that has none, has no parts**: then the three are not given at all, and it is as today. A wall with none among others that have some is "not clear".
- In code: `bim/reader/job/plan_lines.py` (the lines of a sheet, by the way they run), `bim/reader/job/old_plan.py` (where the old plan lies, and what each wall is), `bim/bimmodel/wall_parts.py`. Not in the IFC file.

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `wall-unknown` | its wall is held | - | a wall not held |
| `wall-parts` | once a wall; in the three words; from its start to its end, with no gap and no part twice | 1 mm | a gap; an overlap; parts that end before the wall or past it; another word; a second record |

<a id="it-looks-out"></a>

### An inside wall that looks out (W1.511)

`seen_through.looks_out`, on the same look through a wall as [is it inside](quantities.md#is-it-inside). `bim/joblist/looks_out.py` puts them in words for [the question on an open ring](questions.md#walls-that-look-out). An outside wall that was taken for an inside wall has a room behind one side, and the open air before the other:

```mermaid
flowchart LR
    w["an inside wall,<br/>stretch by stretch"] --> r{"a space held right<br/>behind one side?"}
    r -- no --> n["says nothing"]
    r -- yes --> o{"straight out from<br/>the other side?"}
    o -- "nothing held to the edge of the plan,<br/>or the outer face of an outside wall" --> out["it looks out"]
    o -- "anything else held" --> n
```

- **It gives the part, never the whole wall**: on 3 of the 4 known floors only 0.4 to 0.75 m of a wall of 2 to 4 m stands outside.
- A room we refused does not trip it while its walls stand: the look meets them. With its outside wall missing too, a partition looks out.
- **Known limits.** Two such walls that look at each other over a yard hide each other. A wall before a space held in no room, such as a garage, is named for nothing. Counted on the 36 known floors: 1 of the 4 with such a wall is named, and 2 others in vain.
- A part under 0.05 m is none (`CRUMB_M`): two faces read a hair apart leave it.

<a id="a-ring-by-bodies"></a>
### A ring by the walls' bodies (W1.505)

[ADR 0187](../../decisions/0187-walls-that-touch-all-round-shut-a-floor-under-a-question.md), accepted by Florin. `walls-close` asks for middle lines that end on one point. A drawing asks less: walls that touch all round shut a house, also where one gets thicker, steps, or stops at the side of the next. So a floor that is shut on the sheet stayed open, and nothing round it was measured. This is a second look, asked only where the first refuses. Every join must be drawn, and nothing may stand out of the ring.

```mermaid
flowchart TD
    first{"walls-close,<br/>as ever"} -- accepts --> old["the ring on middle lines:<br/>nothing changes"]
    first -- refuses --> q{"is a question given<br/>(by_bodies)?"}
    q -- no --> refused["Refused, walls-close"]
    q -- yes --> run["two outside walls stop at one inside wall<br/>in their corner: the first runs on, 30 mm or<br/>less; else the inside wall's piece stands in"]
    run --> cut["the bodies as drawn, a gap of 10 mm<br/>or less is a join: which spaces do they shut?"]
    cut --> n{"how many?"}
    n -- none --> refused
    n -- "a second over a tenth<br/>of the first" --> refused
    n -- "a second, 1 m2 or more" --> porch["held as outside, the walls<br/>round it alone with it (beside)"]
    n -- "a smaller one" --> pocket["part of the house: the wall<br/>round it is in no ring (left_out)"]
    n -- one --> look
    porch --> look
    pocket --> look
    look{"one way round, no wall standing out by over 50 mm,<br/>no inside wall showing by over 30 mm,<br/>every two neighbours touching by 50 mm or more?"}
    look -- no --> refused
    look -- yes --> ring["the ring, along the outer faces:<br/>its lengths are assumed, on one question"]
```

- **Who asks.** `BimModel.ring_by_bodies` says whether there is one, and changes nothing. The caller asks a question and gives its id to `close_storey(..., by_bodies=...)`. With none, the floor stays refused by `walls-close`; with an id that is no question, `basis-unanswered`. Where the bodies make none either, the refusal's hint says why. The list asks ([how](questions.md#outside-walls-that-only-touch)); the reading does not.
- **What it says** (`BodyRing`): `outer`, along the outer faces and the ends that show; `middle`, half way between that and the way round inside; `joins`, each place where only the bodies join two walls; `beside`, `left_out` and `corners` by name; `runs_in`, each outside wall that runs on into the house past the ring, with how far. `quantities` reads the lengths, `assumed`; the area of the outside walls names those left out, so it is "at least".
- **`loop`** then has its corners on the outer faces, not on the middle lines. The floor check uses it to say what is inside.
- **How exact.** Joins are closed with a 0.3 mm overlap, so a length may be a few millimetres long.
- **Not told apart.** A false wall that stands in the ring's own line, or a bay left out, shuts as well as the true one. That is why the length is always asked about.

<a id="the-floor-check"></a>
### The floor check: the rooms check the walls (built, W1.232, W1.235)

The outside walls fix the space, and the rooms must fill it ([ADR 0115](../../decisions/0115-rooms-next-inside-the-outside-walls.md)).
This shows what each kind of misfit says about the walls.

```mermaid
flowchart TD
    ring["the floor's outside walls,<br/>closed: the space inside them"] --> cmp{"code: rooms + wall and<br/>lining bodies fill it?"}
    rooms["rooms held on that floor"] --> cmp
    cmp -- "a region leaks out" --> leak["an outside wall is<br/>missed or short"]
    cmp -- "a patch is no room" --> patch["a room or a shaft not held:<br/>listed with its area and place"]
    cmp -- "two names are printed in a room,<br/>or it is larger than printed" --> miss["an inside wall is missed"]
    cmp -- "a room is smaller<br/>than printed" --> less["a wall that is none,<br/>or in the wrong place"]
    cmp -- "a room lies outside<br/>the outside walls" --> out["another building's room, or an<br/>outside wall in the wrong place"]
    cmp -- "rooms along one side all differ<br/>from their printed size the same way" --> off["that outside wall<br/>is in the wrong place"]
    cmp -- "yes" --> ok["the floor's walls and rooms agree"]
    noring["outside walls that<br/>do not close"] --> pull["code: a line pulled tight<br/>round everything held"]
    pull -- "a space inside the building,<br/>held as no room" --> open["a wall is missed, or was<br/>refused: size, place, gap"]
```

- **It asks, it never fixes.** Each misfit is a question naming the walls and the rooms; nothing is moved to make it fit.
- **What makes it a real second check.** Rooms are found from the walls, so their shapes always fit them. Only what the
  drawing prints by itself is a second opinion: room names, room areas, room dimensions. The result says how many rooms
  had one: "9 of 12 rooms checked against a printed area", never just "agrees".
- **What a closed ring does not prove.** Nothing left over inside it means no space was missed, not that the walls are right. A ring can close
  straight across a bay (P303).
- **Where the outside walls do not close**, or the plan shows part of a floor, there is no space to fill: the check is
  "not run", said in the list, and the rooms stand on their own checks.
  Built so: only the space comparison is "not run"; names, areas and sides are still checked, since they need no ring.
- **An open space is asked about, named or not (W1.235).** Where the ring does not close, code pulls a line tight round
  everything held, as a string round pegs. What it closes off and no room holds is asked about: its rough size, its
  place, its gaps, and any refused wall beside it. The size is measured to the shortest straight line that leaves most of the
  space inside. It is in the question only, never in a total. That line runs between two different corners: an open space that goes
  right round a room can pass one corner twice, and from there to there is no line (W1.375).
  - Not asked: a space that meets outside walls only, each with the inside of the building on its other face. That is a
    yard, or a step in the outside face.
  - With no outside wall held, inside and outside cannot be told apart: "not run", said in the result.
  - Limits: one question may cover two rooms open into one another; at the edge of a part plan it may ask about the building
    next door (P275); a room among outside walls only, with rooms behind each, reads as a yard.
- **A closed floor is looked at whole:** all the parts it was closed with, named or not.
- **Every name the reading found is accounted for:** a room holds it, or the check asks. A name inside a held room that
  does not hold it is "two names", or "name left out" when the room is held with none. The result says how many
  names it was given: with 0, no leak and no left-out name can be seen (W1.233).
- **A room with nothing printed to compare it with is "not checked" (W1.240).** It is held, and the result names it (`not_checked`): it agrees
  with nothing. Every list and score says how many rooms were checked and how many were not.
- Built in `bim/bimmodel/floor_check.py`, read only. It answers `Ask`s (leak, patch, open space, two names, name left out, outside,
  larger or smaller than printed, wall out of place); the caller raises them with `ask`. A patch, an open space, or a part of a room
  outside the ring, is asked about from 0.1 m2; a patch with a name in it, however small. A wall is asked about when
  two or more rooms along it are off by 25 mm or more the same way.

## The checks

Contract checks first, as today, on every new object. Numbers are first values with no run behind them; each goes into
the [rules register](rules-register.md) when built. All fits are within 10 mm unless said. Built (W1.228): the first
nine rows down to `wall-taller`, and `lining-is-wall`. Built (W1.232): the last nine rows, `rooms-held` to `room-height`, for walls; an
edge that names a lining is refused until linings are built. Built (W1.254): `status-unanswered` on an opening, `leaf-size`.

| Id | On | Rule | Must refuse |
|---|---|---|---|
| `type-twice` | type | one type per mark and use | the same mark read from two legends |
| `type-unknown` | wall, lining | the T id is held, and its `use` fits: partition for a wall, lining for a lining | a partition given a lining's type |
| `type-unanswered` | a new inside wall, a lining | no type carries a question | a new partition, no type, no question |
| `status-unanswered` | inside wall; an opening in one | no status carries a question | an inside wall offered with neither |
| `thickness` (changed) | wall | new outside 100 to 600 mm; new inside 50 to 600; existing 50 to 1000. Status not said: as new, but up to 1000 when a question held asks it (W1.299); an inside wall with no status always has that question | a new 40 mm partition; a new outside wall 75 mm thick |
| `type-thickness` | wall, lining, when both numbers are there | measured and type thickness within 25 mm (one drawn line at 1:100). A lining's `depth` may be more (a gap), not less | a 200 mm wall tagged as a 100 mm type |
| `inside-height` | inside wall | it gives its own height, or `missing` with a question; never the storey's. The ceiling's, `assumed`, only as [said above](#the-objects-and-their-fields) | an inside wall with no height field |
| `wall-taller` (built) | wall | as today | a 3.4 m partition in a 3.0 m storey |
| `lining-on-wall` | lining | start and length lie on the named face; height above 0 and not over the host's head | a 5 m lining on a 4 m face |
| `lining-depth` | lining | 5 to 400 mm | a 0.9 m "lining": a wall with a space behind it |
| `lining-is-wall` | wall | a new inside wall does not run beside a wall that is existing, outside or not said, along more than half its length, with a gap of 150 mm or less. Over 10 mm it passes with `own_wall`. Runs both ways: also when such a wall is added beside a new inside wall already held | the 120 mm lining offered as a wall, above; a stud lining 40 mm off the wall, no `own_wall`; the same two walls added in the other order |
| `linings-overlap` | lining | no overlap along the same face | one lining read from two drawings |
| `opening-in-wall`, `-height`, `openings-overlap` (built) | opening | as today | as today |
| `leaf-size` | opening, not `sliding` | the leaf is not wider or taller than the hole, within 10 mm, or 25 mm where that side of the hole is `scaled`; its sides are above 0, for a sliding leaf too | a 910 mm leaf in an 810 mm hole |
| `rooms-held` | wall, lining | none added to a storey whose walls a held room uses | a partition added after its rooms: it would cut one in two |
| `room-closed` | room | each loop has 3 or more edges, ends meet, no edge crosses another; inner loops lie inside the first | an outline with a 0.9 m gap; a figure of eight |
| `room-edge` | room | an edge lies on the face, room face or end it names; it may run past a lining's end only to the next lining's room face; where a lining covers the face, the edge names the lining | an edge 50 mm off its wall; an edge naming the wall behind a lining |
| `room-assumed` | room | any `assumed` edge, or no outline, makes the outline `assumed` or `missing`, with a question | an assumed edge on an outline marked `calculated` |
| `room-hides-wall` | room | no held wall or lining body lies inside the outline without an edge naming it | two rooms offered as one across a partition |
| `room-label` | room | `label_at` lies inside the outline; the label is in no other room; two names or none carry `names_question` | a WC's name in the corridor's outline |
| `rooms-overlap` | room | two outlines share under 0.01 m2 | the same room twice |
| `room-area` | room, when printed | outline and printed area within 5%, unless the outline is `assumed` (then the two are [said side by side](#a-print-larger-than-its-space)) | 12.0 m2 measured, 15.2 printed: a wall missed |
| `room-height` | room | 1.8 to 6.0 m, not over its storey's height | a 24.0 m ceiling (a scale or unit slip) |

<a id="a-print-larger-than-its-space"></a>
**A print beside its space (W1.355, [ADR 0160](../../decisions/0160-our-own-measure-is-the-reference-not-the-print.md)).** A printed area is a check and a note, never the number, where the room has an outline:

```mermaid
flowchart TD
    r["a room with a printed area"] --> o{"has it an outline?"}
    o -- "no" --> p["the floor is the print,<br/>assumed, with the room's question"]
    o -- "yes, sure" --> a["the floor is our outline;<br/>room-area holds the two within 5%"]
    o -- "yes, in doubt" --> q["the floor is our outline, assumed,<br/>with its question; the print is said beside it"]
```

- Larger or smaller makes no difference. A print may stop at a head height, or take in the stair or another room; under a sloping roof the whole floor counts, wall to wall.
- **What this costs:** where a false wall cuts a room, the outline is too small and the print may be right. The number is then assumed and asked about, with both areas.
- Before W1.355 the print stood in for an outline in doubt, up to twice its size; one smaller or up to 5% larger did so with no question on the number.
- The reader gives every room an outline today, so the print stands for none of its rooms.

After three refusals on `room-area` alone, the room is held with its outline `assumed` and a question that gives both
areas. So its finishes are kept, marked. An area may be printed to another rule than ours: the first job's refusals are
counted before the 5% is trusted.

How `lining-is-wall` is built, where the row above leaves it open (W1.228): "beside" is within 5 degrees, since a traced
wall is seldom exactly parallel; the gap is measured body to body, halfway along the shared run; an existing wall read in
pieces counts as one, its pieces added up; `own_wall` may stand on either of the two walls. It runs after `no-crossing`.
On add it looks at the wall's own storey; when parts of a floor close together it runs again over all their walls
(W1.229, [any order of adds](bim-model.md#any-order-of-adds)).

How the room checks are built, where the rows leave it open (W1.232). They measure the room against the walls held and do
not use the region finder, so they can catch its slips. `room-closed` also refuses edges that touch: two spaces that meet
in a point are two rooms. `room-hides-wall` lets a body be 10 mm inside. `room-label`: no two rooms use one printed name,
whichever comes first. When parts of a floor close together, `room-hides-wall`, `room-label`, `rooms-overlap`
and "an `open`, `assumed` or `other` edge runs along no wall" run again over all their rooms and walls.

## What is held as a question

One per cause and storey, as built:

- type or status not told by the drawing; height of a partition, a lining or a ceiling not printed; an existing wall's
  height (it only matters where the wall is lined);
- a door with no size, a hole's height taken from the leaf, or a schedule count that differs from the count on the plan;
- a room with no name or two, an assumed edge, a room with no outline;
- a stretch where a lining starts or stops at no wall end.

Listed in the run report and in no total: walls to be removed, rooms not closed, linings refused, window reveals.

<a id="build-order"></a>
## Build order

**A real job from step 1; no sheet generator first.** Must-refuse tests are tiny walls written in code, as in
`tests/test_bim_model.py`. A drawn sheet is added only for a slip seen on a real plan. Every step ends with a list an
estimator can read, and stops and reports at its first failed mark.

**Step 4 was taken before steps 2 and 3** (W1.232, [ADR 0115](../../decisions/0115-rooms-next-inside-the-outside-walls.md)). Floors and ceilings need rooms, and rooms
need neither doors nor linings: a door does not break a wall, and a lining moves a wall's face by about 0.1 m, which the
list says. Wall finish and skirting do need them, so that part of step 4 waits.

| Step | What | What a firm gets | Mark, fixed before the run |
|---|---|---|---|
| **1** | **New partitions by type on one plan of B-002.** BIM model: `WallTypeIn`; type, status and height on inside walls; the `thickness`, `type-*`, `status-*`, `inside-height`, `lining-is-wall` checks; length and gross area by type. Reading: see below | **second firm: partition length and gross area by type**, each wall with its source; length alone where no height is printed | 80% of the partition runs counted by eye beforehand are held, and no lining among them; length by type within 10% of the length measured by hand on that count. Area is compared with our calibrated take-off and reported, not a mark: height is not known to be there |
| 2 (built, [marks met on four of five floors](../results/inside.md#result-of-inside-doors); [not met on five more jobs](../results/inside.md#result-of-inside-doors-on-five-more-jobs), W1.257) | Doors and openings in inside walls, on B-004's known floors and F-007's ground floor first, not on step 1's partitions; the door schedule's sizes | door count by size; partition net area, both faces | fixed by the manager, 27 Dec, in place of "the count equals the count by eye": 80% of counted inside doors found in the right wall; of those with a printed leaf size, 80% with the held leaf's width within 10%; no false door without a flag. Net area is reported, not a mark: every partition with a door has one, or its missing number is named |
| 3 | Linings on the same plan | lining area by type, gross and net | as step 1 |
| **4** (floors and ceilings: done, W1.232) | Rooms, on the same plan: needs its existing walls too; the [floor check](#the-floor-check) | floors, ceilings, wall finish, skirting | 80% of named rooms held with an outline not assumed; the outline's own area, before any printed one is used, within 10% of the printed |
| 5 (rooms run, both marks failed: W1.236; better, not passed: W1.237, W1.239, [W1.242](../results/inside.md#result-of-two-looks), [W1.244](../results/inside.md#result-of-the-open-lines), [W1.245](../results/inside.md#result-of-the-marks), [W1.246](../results/inside.md#result-of-ends-run-on), outside corners [W1.247](../results/inside.md#result-of-outside-corners), [W1.248](../results/inside.md#result-of-one-word-one-slit)) | The same on one storey of B-004 and one work job of the first firm; rooms were run on three ([result](../results/inside.md#result-of-step-5)) | both firms' lists | as above |
| 6 | The drawing reader replaces step 1's rough reading: all finders, labels by id | nothing new; repeatable | the same walls, wall by wall |

**How step 1 reads the plan.** No inside wall has ever been offered from a real plan, and the finders still lose many
outside ones ([results](bim-reader.md#result-w1175-the-two-gates-seeded-and-ai-mode-on-the-duplex-18-dec)). Waiting for
them would repeat the long build. So step 1 is rough, on the same terms as the
[outside-wall prototype](bim-reader.md#where-the-outside-wall-prototype-w1206-to-w1220-stands-against-this-design):

1. A person or a fresh session looks at the plan, counts the partition runs and linings by type, scales their lengths by hand and freezes both. If the plan
   is a picture, or has no types, stop and report before any code.
2. The finders run first, as they are. Every run they found is used and marked "found".
3. For the rest the AI traces each partition and code measures it on the page's own lines, as the prototype did. These
   are marked "traced": outside walls traced twice differed by up to 8 to 10%.
4. An existing wall that a new run lies beside is offered too, so `lining-is-wall` has something to check against. Runs
   it refuses are listed as linings with their lengths; step 3 measures them.
5. Heights are printed numbers confirmed in the page's text, or missing. With no height the list gives length only.
6. The BIM model part is product code with tests. The reading script stays scratch and is not merged as the reader.

The list says "rough" and how much of it is traced. Found against traced is also the first real measure of what step 6 needs.

**Can wait:** fire rating and board layers on a wall type; height, width and girth bands; fair ends, deflection heads, beads;
bulkheads, boxing and suspended ceiling types; reveals; finishes chosen room by room from a finishes schedule; curved walls; picture pages; the IFC file.

<a id="how-a-reading-is-scored"></a>
## How a reading is scored

Against a frozen count, by the scorers in `proto/w1236/` (rooms), `proto/w1254/` (doors) and `proto/w1268/` (walls). How two versions are
compared: [evals](evals.md#reader-compare).

| | Counts as found | Counts as wrong with no flag |
|---|---|---|
| Room | the count's point lies in one held room, and no other counted room's point does (rooms the count says are open to each other may share one). So it is held in its place; its area is not proved | held as sure and over 10% off its printed area; or two counted rooms in one space held as sure under one name. A space with no name or with two is already a question |
| Inside door | within 0.3 m of its counted place, in a held wall with its two counted rooms on its two sides. Sure: found, a printed size held, no question on it. A printed width counts only when it was read off a schedule; one measured on the plan is counted apart | a false door, or a wrong size or tag, with no question |
| Wall | by length on the centre line, doors and windows in: a held wall of the same kind (outside, inside) within 0.3 m and 15 degrees | not counted (P308) |

- **Every length is read from the BIM model, like every area** (principle 2), **and every run saves its walls one by one** (W1.231), so
  two runs, or a run and a table made by hand, can be compared wall by wall.
- **The frozen count decides**, also where a sheet may mean two rooms as one. For outside walls a calibrated length wins over the count where the take-off says how it was
  measured.
- **A sure room that fits its printed area proves little:** one that does not fit is not called sure. Where the printed area chose which line
  stays, it is no second opinion on that room.

## Results

What each run found is on [its own page](../results/inside.md), which nobody has to read. Old links land here:

- <a id="result-of-step-1"></a>[step 1 (W1.228)](../results/inside.md#result-of-step-1)
- <a id="result-of-step-4"></a>[step 4, rooms (W1.232)](../results/inside.md#result-of-step-4)
- <a id="result-of-step-5"></a>[rooms on four jobs not seen before (W1.236)](../results/inside.md#result-of-step-5)
- <a id="result-of-the-settling"></a>[settling pieces and traces first (W1.237)](../results/inside.md#result-of-the-settling)
- <a id="result-of-one-line-faces"></a>[measuring each face on one drawn line (W1.239)](../results/inside.md#result-of-one-line-faces)
- <a id="result-of-room-names"></a>[reading the names and areas a sheet prints (W1.240)](../results/inside.md#result-of-room-names)
- <a id="result-of-two-looks"></a>[asking for whole walls, then looking again once (W1.242)](../results/inside.md#result-of-two-looks)
- <a id="result-of-the-open-lines"></a>[ending open lines at the rooms the sheet prints (W1.244)](../results/inside.md#result-of-the-open-lines)
- <a id="result-of-the-marks"></a>[marking the rooms that rest on an open line (W1.245)](../results/inside.md#result-of-the-marks)
- <a id="result-of-ends-run-on"></a>[running wall ends on over a slit (W1.246)](../results/inside.md#result-of-ends-run-on)
- <a id="result-of-outside-corners"></a>[running outside walls to their corners (W1.247)](../results/inside.md#result-of-outside-corners)
- <a id="result-of-one-word-one-slit"></a>[a word counting only on its own slit, and of scraps in a corner (W1.248)](../results/inside.md#result-of-one-word-one-slit)
- <a id="result-of-the-fresh-run"></a>[fresh run on floors nobody has looked at (W1.249)](../results/inside.md#result-of-the-fresh-run)
- <a id="result-of-no-silent-gap"></a>[scorer that sees merged rooms, and of gaps left open (W1.250)](../results/inside.md#result-of-no-silent-gap)
- <a id="result-of-inside-doors"></a>[inside doors on two jobs (W1.254)](../results/inside.md#result-of-inside-doors)
- <a id="result-of-inside-doors-on-five-more-jobs"></a>[inside doors on five more jobs (W1.257)](../results/inside.md#result-of-inside-doors-on-five-more-jobs)
- <a id="result-of-the-schedule-reader"></a>[schedule read whole, every cell accounted for, on all 13 known floors (W1.258 and W1.259)](../results/inside.md#result-of-the-schedule-reader)
- <a id="result-of-the-dashed-swings"></a>[dashed swings (W1.260)](../results/inside.md#result-of-the-dashed-swings)
- <a id="result-of-the-second-fresh-run"></a>[second fresh run, rooms and inside doors together, on six unread floors (W1.264)](../results/inside.md#result-of-the-second-fresh-run)
- <a id="result-of-a-second-space"></a>[signs of a second space (W1.265)](../results/inside.md#result-of-a-second-space)
- <a id="result-of-layered-walls"></a>[one wall of several layers (W1.266)](../results/inside.md#result-of-layered-walls)
- <a id="result-of-the-walls"></a>[walls, measured (W1.268)](../results/inside.md#result-of-the-walls)

## What the documents in git cannot tell us

The drawing survey covers the first firm's jobs only, one plan each; for the second firm git holds only
[a profile](second-firm-split.md): kind of work, page kinds and counts, paper, scales. B-002 has 11 vector drawing pages
and 1 picture. So these are open, not guessed. **To check on the real drawings of B-002, then B-004** (work jobs; never the holdout):

1. Which B-002 pages are proposed plans, which existing, and which is the 1 picture page, and is the text readable?
2. How are partition types shown: tags, hatch and a legend, a schedule, or not at all?
3. How are new, existing and removed walls told apart: fill, colour, dashes, separate plans?
4. Are linings drawn to size, as one line, or only in a note?
5. Where is a partition's height given: type schedule, section, note? To the ceiling or to the floor above?
6. Is there a door schedule? Does it print the leaf, the frame or the hole?
7. Are rooms named, with areas? Is there a reflected ceiling plan or a finishes schedule?
8. How far do stated scales hold? B-002 is on A3, mostly 1:100 and 1:50.
9. In our calibrated take-offs, which partition, lining and door lines exist, and are they gross or net? Read it after
   step 1's count is frozen.

What NRM 2 section 20 deducts, and its steps of height: read (W1.311), [how we measure](measuring.md#where-we-differ-from-nrm-2).

## Tests

Each check above has a pass test and its must-refuse case in `tests/test_bim_model.py`, with the state unchanged after
the refusal. The worked example is one test, every number. Also: a door shared by two rooms comes off both; a lining
that stops short of a window deducts nothing for it; one wall with no height leaves the total as "at least" and is named;
two linings in an inside and an outside corner; a nib; a room across two parts; a low lining under a high ceiling; a
blocked doorway under a lining.
`tests/test_room_names.py` draws each text layout and the texts that must not be taken (W1.240).
Existing tests that add an inside wall with no height or status gain both (done, W1.228). Built: the tests of step 1's
checks and of `partitions_by_type`; in `tests/test_bim_rooms.py`, the room checks, the regions, floor and ceiling areas and the
floor check (W1.232, W1.233, W1.235). Each room check, and each that runs again at the close, was switched off once, and a test then failed.

## Code map

Built (W1.228): `WallTypeIn`, `WallType`, `add_wall_type`, the wall's new fields and step 1's checks; `Covered`,
`partitions_by_type`. Built (W1.232):

| File | What |
|---|---|
| `bim/bimmodel/elements.py`, `bimmodel.py` | `RoomIn`, `Edge`, `Room`, `add_room`, the order of its checks |
| `bim/bimmodel/room_rules.py` | the room checks, one function each |
| `bim/bimmodel/regions.py` | the empty regions between wall bodies, free wall ends, open spaces; standard library only |
| `bim/bimmodel/floor_check.py` | the floor check |
| `bim/bimmodel/quantities.py` | `floor_area`, `rooms_by_storey` |
| `tests/test_bim_rooms.py` | their tests |
| `bim/bimmodel/wall_parts.py`, and the three `_by_state` of `quantities.py` | which part of a wall stands (W1.529); tests in `tests/test_wall_parts.py`, `tests/test_old_plan.py` |
| `bim/bimmodel/leaf.py`; `LeafSize`, `leaf_size`, `opening_status_unanswered`, `inside_doors_by_size` | inside doors (W1.254); tests in `tests/test_bim_doors.py` |

Planned, not built:

| Planned | What |
|---|---|
| `bim/bimmodel/elements.py`, `bimmodel.py`, `rules.py` | `add_lining` and its checks |
| `bim/bimmodel/quantities.py` | net areas by type, linings, wall finish split by what is behind it |
| `bim/reader/labels.py` | step 6: the closed sets above; one thickness range shared with the BIM model, not its own copy |

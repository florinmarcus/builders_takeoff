# BIM model, inside the building: partitions, linings, inside doors, rooms (W1.227)

**What this page is for:** what the BIM model must hold so that code can read partition and lining areas by type,
door counts by size, and floor, ceiling, wall finish and skirting quantities by room. **Built (W1.228): step 1's part**
(wall types; type, status and own height on inside walls; their checks; length and gross area by type). **Built
(W1.232): rooms** between walls, their checks, floor and ceiling area by room, the empty regions and the
[floor check](#the-floor-check). **Built (W1.254): inside doors**, their size, tag and count ([result](#result-of-inside-doors)). **The rest is designed, not built**: linings, wall finish and skirting. Both pilot firms need it ([ADR 0112](../../decisions/0112-both-pilot-firms-first.md)): the first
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
    wall["wall (built)<br/>+ type, status,<br/>own height when inside"] --> qa["partition area by type<br/>one side, both faces,<br/>gross and net"]
    wall --> lin["lining: a new layer<br/>on one face of a held wall"] --> ql["lining area by type<br/>gross and net"]
    wall --> open["opening (built)<br/>+ mark, leaf, status"] --> qd["door count by size"]
    open --> qa
    open --> ql
    wall --> room["room (built, no linings yet):<br/>outline whose edges name<br/>wall faces and linings"]
    lin --> room
    room --> qf["floor and ceiling<br/>area (built)"]
    room --> qr["wall finish area;<br/>skirting length"]
    open --> qr
```

**Reused as built:** `BimModel` and its refusals; `Value`, `Basis`, `ask`; `WallIn` faces, own `height`; `add_opening`
and its checks (it already takes a door in an inside wall); `wall_areas` (gross, deducted and net for each face).

**What the code got wrong inside a building** (each run on 26 Dec against `bim/bimmodel`; the first three are fixed
by W1.228, the fourth for gross area; net waits for step 2):

| Today | Why it matters | Here |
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
  to ceiling, and wall finish uses that one.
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
`rooms_by_storey`, floor and ceiling area (W1.232); `inside_doors_by_size` (W1.254); the other rows are not. Each total is a `Covered`: the sum over the elements with
every number, plus the ids left out and why. It is printed as "at least", never as the total, while anything is left out; with nothing in it (a storey that holds only a stair) the total is missing, never 0, and not whole.

| Quantity | How | Later used for (our item; NRM 1; NRM 2) |
|---|---|---|
| partition by type and status: length; area one side, gross and net; area of both faces, net | axis length; the mean face from `wall_areas`; face a plus face b | `int_wall.*`; 2.7.1; section 20 for framed ones |
| lining by type: length; area gross and net | `length` x `height`; less the host's openings where they fall inside the lining | `wall_finish.stud_lining_finish`, `plasterboard_board`; 3.1.1; section 20 |
| doors by leaf size, leaf, fire rating and status | a count. With no printed leaf size: by printed hole size; with neither, one size group, "not printed", its measured widths beside it. Still split by leaf, fire, status and storey | `int_door.*`; 2.8.1; section 24 |
| floor and ceiling area by room | area inside the outline less inner loops, less [the holes](#a-hole-in-a-floor) in it (floor) or above it (ceiling); the printed area where the outline is missing or disagrees. Ceiling only when `flat`; a stair or void has neither; the rest are listed | `floor_finish.*`; 3.2.1; section 28. `ceiling.*`, `false_ceiling.*`; 3.3.1, 3.3.2; sections 20, 28, 29, 30 |
| wall finish by room, split by what is behind it: lining, or wall by status (new, existing, not said) and inside or outside | each edge x the lower of the ceiling and its wall's or lining's head; above a low lining the strip is its host's; less openings on those edges up to that height. An existing wall whose height is missing is taken to reach the ceiling, `assumed`, with its question. Reveals not included, and said | `wall_finish.*`; 3.1.1; sections 28, 29 |
| skirting by room | the same edges' length less the width of every opening that reaches the floor | `floor_finish.*_skirting_m`; 3.2.1; section 22 |

- **Gross and net are both always given.** Our NRM 1 cards for 2.7.1 and 3.1.1 leave door openings in; our finish items
  say net. The mapping picks one per item. What NRM 2 section 20 deducts is to be read in the private NRM copy.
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

The rule stays: code finds, the AI names by id, code measures; no number from the AI. The answer shape is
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
    lab -- "open between rooms" --> o["edge: open"] --> ok
    lab -- "not sure" --> a["edge: assumed; the whole<br/>outline assumed, a question"] --> ok
    p -- "yes" --> pa["held with the printed area only:<br/>floor known, the rest<br/>missing, a question"]
    p -- "no" --> no["not held: listed,<br/>'room found, not closed'"]
```

- **A gap is never closed silently.** Up to 10 mm is a join, as today. Anything wider is a G for the AI, an `assumed`
  edge with its question, or no outline.
- **An assumed edge has no finish and no skirting.** Its length is listed, since a wall may stand there.
- **Rooms do not wait for `close_storey`.** On real plans many
  storeys do not close (the finders' last run: 0 of 5 jobs; the prototype: 3 of 5), and
  a fit-out may show only part of a floor. A room needs only the walls round it.
- **What a region is.** Code lays every wall body on a 0.1 mm grid, cuts all their sides where they meet, and walks
  round each empty space. A gap of 10 mm or less between two walls is a join; a slit that narrow is no room. Each edge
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
    h["HoleIn: storey, outline,<br/>source, basis, question<br/>under: storey below + shift"] -- "add_hole, after the rooms" --> c{"hole-in-storey<br/>holes-overlap<br/>hole-under"}
    c -- "fails" --> r["Refused"]
    c -- "passes" --> held[("holes, ids H1 ...")]
    held --> f["floor_area of its rooms:<br/>less what they share"]
    held -- "moved by the shift" --> cl["ceiling_area of the rooms below:<br/>less what they share"]
```

- **`under`** says whose ceiling it opens, and `shift`: what to add to a place on the hole's plan to get the same place on that storey's plan, since each
  storey has its own origin. It has a basis of its own. Not known: none, and no ceiling changes.
- **The room's outline stays whole.** So the floor check, a room's sides and its own ceiling do not change; only its floor area does.
- **The basis** of the area is the weakest of the outline's and the hole's (for a ceiling, the shift's too).
- **A printed room area** is not used where a hole lies in the room: the print does not say whether the hole is counted.

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `bad-geometry` | 3 or more corners, finite, the sides cross nowhere, 0.01 m2 or more; no part of it is `missing` | - | a figure of eight |
| `hole-in-storey` | the hole lies in the rooms held on its storey and the inside walls between them; so it is never under or beyond an outside wall, also where the outside walls do not close | 10 mm a side | a stairwell through the front wall; a hole before its rooms |
| `holes-overlap` | two holes of a storey share under 0.01 m2 | - | one hole read from two sheets |
| `hole-under` | the storey below is held, of the same part, and its floor is lower (a level not read waits) | - | the storey above; the storey itself |

Not built: code that finds a hole on a drawing (P321).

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
- **Where the outside walls do not close**, or the plan shows part of a floor, there is no space to fill: the check is
  "not run", said in the list, and the rooms stand on their own checks.
  Built so: only the space comparison is "not run"; names, areas and sides are still checked, since they need no ring.
- **An open space is asked about, named or not (W1.235).** Where the ring does not close, code pulls a line tight round
  everything held, as a string round pegs. What it closes off and no room holds is asked about: its rough size, its
  place, its gaps, and any refused wall beside it. The size is measured to the shortest straight line that leaves most of the
  space inside. It is in the question only, never in a total.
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
| `thickness` (changed) | wall | new outside 100 to 600 mm, as today (also when status is not said); new inside, or inside not said, 50 to 600; existing 50 to 1000 | a new 40 mm partition; a new outside wall 75 mm thick |
| `type-thickness` | wall, lining, when both numbers are there | measured and type thickness within 25 mm (one drawn line at 1:100). A lining's `depth` may be more (a gap), not less | a 200 mm wall tagged as a 100 mm type |
| `inside-height` | inside wall | it gives its own height, or `missing` with a question; never the storey's | an inside wall with no height field |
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
| `room-area` | room, when printed | outline and printed area within 5%, unless the outline is `assumed` (then the printed area is the floor's) | 12.0 m2 measured, 15.2 printed: a wall missed |
| `room-height` | room | 1.8 to 6.0 m, not over its storey's height | a 24.0 m ceiling (a scale or unit slip) |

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
| 2 (built, [marks met on four of five floors](#result-of-inside-doors); [not met on five more jobs](#result-of-inside-doors-on-five-more-jobs), W1.257) | Doors and openings in inside walls, on B-004's known floors and F-007's ground floor first, not on step 1's partitions; the door schedule's sizes | door count by size; partition net area, both faces | fixed by the manager, 27 Dec, in place of "the count equals the count by eye": 80% of counted inside doors found in the right wall; of those with a printed leaf size, 80% with the held leaf's width within 10%; no false door without a flag. Net area is reported, not a mark: every partition with a door has one, or its missing number is named |
| 3 | Linings on the same plan | lining area by type, gross and net | as step 1 |
| **4** (floors and ceilings: done, W1.232) | Rooms, on the same plan: needs its existing walls too; the [floor check](#the-floor-check) | floors, ceilings, wall finish, skirting | 80% of named rooms held with an outline not assumed; the outline's own area, before any printed one is used, within 10% of the printed |
| 5 (rooms run, both marks failed: W1.236; better, not passed: W1.237, W1.239, [W1.242](#result-of-two-looks), [W1.244](#result-of-the-open-lines), [W1.245](#result-of-the-marks), [W1.246](#result-of-ends-run-on), outside corners [W1.247](#result-of-outside-corners), [W1.248](#result-of-one-word-one-slit)) | The same on one storey of B-004 and one work job of the first firm; rooms were run on three ([result](#result-of-step-5)) | both firms' lists | as above |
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
bulkheads, boxing and suspended ceiling types; reveals; finishes chosen room by room from a finishes schedule; status by
laying the existing plan over the proposed one; curved walls; picture pages; the IFC file.

<a id="result-of-step-1"></a>
### Result of step 1 (W1.228, 26 Dec 2026)

One wall types plan of B-002, vector, 1:50. Both marks passed. The count is an AI count (a fresh session that saw only
the plan), frozen first; a first count was set aside unread because its prompt let a door end a run.

| | Count | BIM model | Off |
|---|---|---|---|
| partition runs | 17 | 17 held, no lining among them | mark 1: 100% |
| type 1, length | 20.58 m | 20.55 m | 0.1% |
| type 2, length | 1.91 m | 1.90 m | 1.0% |
| type 3, length | 0.98 m | 0.95 m | 2.9% (mark 2: all within 10%) |
| linings | 1 | 1, refused by `lining-is-wall` and listed | |

- **All found, none traced.** The fill finder found every new run: this plan paints each type in its own solid colour. It
  says little about plans that do not.
- **Refusals:** `type-thickness` 11 (the finder gave the stud layer without the boards; code looked again at the
  touching board strips and all 11 were then held), `lining-is-wall` 1.
- **Heights:** printed on the sections for 3 of the 17 runs, all of type 1, so its gross area is "at least" 22.91 m2.
  Our calibrated take-off has one partition line for the whole job, all floors (103.34 m2), so the two do not compare.
- **Two runs of the AI labels gave the same totals**, wall by wall.
- **What step 6 needs, seen here:** the reader ignores clip paths, so one strip ran on through its glazed screens (P255);
  it takes the stud layer for the wall (P256). **What this design needs:** one mark can mean two build-ups on two
  drawings of one job, which `type-twice` would refuse (P257).

<a id="result-of-step-4"></a>
### Result of step 4, rooms (W1.232, 26 Dec 2026)

The same plan as step 1. It prints a name and an area in 9 rooms, and no room dimensions. Both marks passed. The count is an
AI count (a fresh session that saw only the plan's picture), frozen with a hash before any reading by code.

**Read this with the pass:**

- **The floor check did not run on the whole floor.** The outside walls do not close on this plan, so nobody compared the
  rooms with the space inside them. Only names, areas and sides were checked.
- **A large room is not held.** Its thin outside wall was refused (`faces-parallel`, 0.68 degrees) and the plan prints no
  name in it. The floor check was silent about it; since W1.235 it asks: about 46 m2, naming the refused wall.
- **Both fix rounds used the printed areas.** The code was mended while they were in view, on this one plan. So 9 of 9 is
  not a blind result and says nothing yet about another drawing.
- **The repeat reading held 8 of 9**, not 9.

| | Reading 1 (the list) | Reading 2 (a repeat, same code) |
|---|---|---|
| named rooms held, outline not assumed (mark: 80%) | 9 of 9 | 8 of 9; the ninth refused by `room-area`, then held as assumed |
| outline against printed area (mark: within 10%) | all 9 within 3.6%; 8 within 2.0% | 8 of 8 within 2.0%; the ninth is 5.8% off |
| rooms held with no name (corridor, cupboards, shafts, stair) | 8 | 9 |
| floor area, stair and shafts left out | 154.4 m2 | not used |
| ceiling area, flat ceilings only | "at least" 87.8 m2, 7 of 14 rooms | not used |

This shows how the walls round the rooms were read (54 walls, 143.7 m).

```mermaid
flowchart LR
    new["17 new walls, 23.4 m<br/>found in step 1"] --> held["54 walls held"]
    hatch["4 outside walls, 39.3 m<br/>found: hatched strips"] --> held
    ai["33 existing walls, 81.0 m (56%)<br/>+ 16 piers: traced by the AI,<br/>measured on drawn lines"] --> held
    held --> rooms["code: 17 empty spaces<br/>closed, 17 rooms held"]
    gaps["3 glazed screens and<br/>1 open side, named by the AI"] --> rooms
```

- **The floor check led both fix rounds.** The first pass held 4 of the 9 named rooms. The check named 6 places where a name ran out
  between the walls and one empty patch. The causes were three walls refused or not measured, and four gaps not yet
  named. Every slip became a small failing case first (`proto/w1232/cases.py`): a face
  drawn in pieces, a wall that is nearly all door, a strip run into another, a slit beside a pier, an end on a hatch line.
- **On the final readings the check asked 0 times in reading 1 and once in reading 2:** one room larger than printed. No wall was
  missed there; one traced wall stood about 0.1 m off.
- **Open spaces (W1.235) add the same 4 questions on both readings, and move no area.** Two are real spaces no room holds: the
  large room (46 m2), and the space past the corridor's end doors (10 to 11 m2). Two are no missed room (7 m2 and 0.7 m2):
  strips at the right edge, where the plan cuts the building next door off (P275).
- **Not in the totals:** the lobby floor beside the stair (P274), linings, the screens themselves (P272), 7 ceilings (6 with nothing
  printed, 1 stepped).

What the next plan needs: found walls in place of traced ones (P255, P256). Reading 2 shows that a traced wall can move by 0.1 m from one
session to the next.

<a id="result-of-step-5"></a>
### Result of the rooms on four jobs not seen before (W1.236, 26 Dec 2026)

The rooms reading of W1.232, code, prompts and tolerances unchanged (commit a96d9a5, before W1.235), on one plan of each of four jobs.
Both marks failed on every job, in both readings. It works on the plan it was built on, and not yet on others.

**Read this with the numbers:**

- **The count is an AI count** (W1.234), frozen before. The reading sessions did not see it. The tester had read its totals by plan,
  to choose the sheet.
- **A room counts as held by its place:** the count's point lies in one held room and no other counted room's does. On F-007 and
  F-009 nothing printed checks the shape, so "held" there is flattered: at least one room of each has a wrong outline by eye.
- **The outside walls closed on none of the four**, so the floor check never compared rooms with the whole floor. The reading's script
  never asks for the close either; the scorer did, and was refused.
- **The causes were judged by one tester, by eye.** Where a room has more than one fault, the first wall that lets it out was taken.
- **Two inputs were empty:** no plan has a wall legend that code can read, and there is no ceiling plan. The prompt still speaks of
  the B-002 plan's coloured walls and screens. No code was changed.

Each cell is reading 1 / reading 2, the same plan read by fresh sessions. Rooms are the named inside rooms; stairs, shafts and
outside spaces are apart.

| | B-004 | F-012 | F-007 | F-009 |
|---|---|---|---|---|
| named rooms scored | 39 | 13 | 11 | 18 |
| held, outline not assumed | 10 / 9 | 1 / 1 | 1 / 1 | 3 / 12 |
| mark 1 (80%) | 26% / 23% | 8% / 8% | 9% / 9% | 17% / 67% |
| held, assumed | 5 / 3 | 1 / 1 | 1 / 2 | 6 / 1 |
| not held | 24 / 27 | 11 / 11 | 9 / 8 | 9 / 5 |
| held rooms within 10% of the printed area (mark 2: all) | 7 of 10 / 8 of 9 | 1 of 1 / 1 of 1 | no area printed | no area printed |
| the rest of them | 2 within 25%, 1 worse / 1 worse | - | - | - |
| second way: plain rectangles held, of those asked | - | - | 0 of 6 / 1 of 6 | 2 of 6 / 6 of 6 |
| wall length found by code, the rest traced | 60% / 60% | 59% / 54% | 84% / 83% | 39% / 30% |
| walls refused | 38 / 33 | 12 / 5 | 8 / 9 | 16 / 10 |
| room names code could read | 48 of 48 | 0 of 17 | 0 of 13 | 0 of 22 |
| questions from the floor check | 30 / 25 | 0 / 0 | 0 / 0 | 0 / 0 |

- **Areas are good where a room is right:** all 7 / 8 within 10% on B-004 are within 5%, and the one on F-012. All plain
  rectangles that were held are within 1.5% of the printed sizes.
- **Noise is large.** Held in both readings: 4 rooms on B-004, 1 on F-012, 0 on F-007, 1 on F-009. Held in either: 15, 1, 2, 14.
- **Cost:** 3 AI calls a reading, none repeated; 2.6 to 6.8 minutes a reading.

**The causes.** Every named room not held, held as assumed, or more than 10% out has one cause.

| Cause | B-004 | F-012 | F-007 | F-009 | All |
|---|---|---|---|---|---|
| wall refused by `no-crossing` (P277, since settled: [W1.237](#result-of-the-settling)) | 11 / 9 | 9 / 0 | 7 / 9 | 13 / 3 | **40 / 21** |
| wall refused by `faces-parallel` (P278) | 12 / 12 | 0 / 0 | 0 / 0 | 0 / 0 | **12 / 12** |
| wall not found, or read short (P279) | 5 / 5 | 1 / 10 | 2 / 0 | 1 / 3 | **9 / 18** |
| wrong split: an open line across one room (P280) | 3 / 0 | 1 / 1 | 1 / 1 | 0 / 0 | **5 / 2** |
| other: 4 rooms refused by `room-edge` (P280), a wall held out of place | 1 / 5 | 0 / 0 | 0 / 0 | 0 / 0 | **1 / 5** |
| wall refused by `thickness` (P272) | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 | **1 / 1** |
| a gap's label wrong | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 0 | **1 / 0** |
| all | 32 / 31 | 12 / 12 | 10 / 10 | 15 / 6 | **69 / 59** |

None was put down to the scale, to a gap left without a label, or to the count.

This shows how the biggest cause works.

```mermaid
flowchart LR
    strip["code finds a piece of a wall:<br/>one leaf, or up to a door"] --> first["the piece is<br/>held first"]
    trace["the AI traces the whole wall,<br/>through its doors"] --> refused["refused: no-crossing,<br/>it lies on the piece"]
    first --> refused --> open["the doors, corners and other leaf<br/>stay open: the room runs out"]
```

- **It also explains most of the noise.** On F-009 the first session traced whole walls and 11 were refused; the second traced only
  the missing pieces, none was refused for lying on a piece, and 12 of 18 rooms were held. On F-012 the second session did the same, but left
  the other leaf of the cavity walls out: the same rooms ran out with no refusal.
- **The floor check asks well, when it has names.** On B-004, by eye, 27 of 30 and 24 of 25 questions point at something wrong. The false
  ones: two open-plan spaces, and one wall blamed in each reading for rooms that were merged. On the other three it was silent with most
  rooms missing, since code read no names (P281).

<a id="result-of-the-settling"></a>
### Result of settling pieces and traces first (W1.237, 26 Dec 2026)

One change: a found piece and a trace that are one wall are [settled into one set](bim-reader-job.md#pieces-and-traces-settled) before any
wall is offered. No check, tolerance or prompt changed. Same scorer and same frozen counts as above.

**Read this with the numbers:**

- **The fix was shaped on these four plans**, in two rounds. So the gain is not a blind result; the next plan is.
- **The mark (80%) is met on one job of four**, F-009, in both fresh readings and one of the two replayed. It prints no areas, so a room there is held by its place;
  the 6 plain rectangles with printed sizes are all within 1.3%.
- **The outside walls still close on none of the four.**
- **B-002 did not move:** 9 of 9 and 8 of 9 from its two saved readings.

**Before and after, from the saved readings** (no new AI call): named rooms held with an outline not assumed, reading 1 / reading 2. Round 1
settles what lies on one another; round 2 also stops a trace's end at the face of the wall it runs into.

| | B-004 (39) | F-012 (13) | F-007 (11) | F-009 (18) | All (81) |
|---|---|---|---|---|---|
| before (W1.236) | 10 / 9 | 1 / 1 | 1 / 1 | 3 / 12 | 15 / 23 |
| round 1 | 11 / 9 | 2 / 1 | 1 / 2 | 9 / 12 | 23 / 24 |
| **round 2 (kept)** | **14 / 14** | **8 / 2** | **2 / 2** | **12 / 15** | **36 / 33** |
| held rooms within 10% of the printed area | 14 of 14 / 14 of 14 | 6 of 8 / 2 of 2 | none printed | none printed | |
| gaps with no word in the replay, of all gaps | 13 of 39 / 4 of 39 | 0 of 2 / 0 of 11 | 4 of 22 / 5 of 18 | 2 of 6 / 0 of 6 | 19 of 69 / 9 of 74 |
| wall length found by code, the rest traced | 25% / 35% | 16% / 54% | 79% / 78% | 30% / 30% | |

- **Rooms lost:** one, on F-009 in reading 1. Before, it was held with a badly wrong outline; now it runs into the room beside it, since the
  glazed partition between them is not traced.
- **A gap with no word closes nothing.** The AI's word for an old gap was used only where the same gap is still there. At least 3 missed rooms
  wait on such a gap.
- **Less length counts as "found".** A found leaf gives way to the whole wall, and that wall is a trace.

**Two fresh readings of each job**, new AI sessions, same prompts, reported apart since the noise is large.

| | B-004 (39) | F-012 (13) | F-007 (11) | F-009 (18) | All (81) |
|---|---|---|---|---|---|
| held, not assumed | 15 / 13 | 5 / 2 | 2 / 1 | 16 / 15 | 38 / 31 |
| mark 1 (80%) | 38% / 33% | 38% / 15% | 18% / 9% | 89% / 83% | 47% / 38% |
| held, assumed | 3 / 9 | 1 / 1 | 1 / 0 | 2 / 1 | 7 / 11 |
| not held | 21 / 17 | 7 / 10 | 8 / 10 | 0 / 2 | 36 / 39 |
| held rooms within 10% of the printed area | 15 of 15 / 13 of 13 | 3 of 5 / 2 of 2 | none printed | none printed | |

**The causes left**, judged as before, by one tester by eye. Each cell is reading 1 / reading 2.

| Cause | Before | Replay | Fresh |
|---|---|---|---|
| wall refused by `no-crossing` | 40 / 21 | 5 / 4 | 9 / 4 |
| wall refused by `faces-parallel` (P278; all B-004) | 12 / 12 | 18 / 12 | **14 / 17** |
| wall not found, or read short (P279) | 9 / 18 | 12 / 24 | **13 / 24** |
| wrong split (P280) | 5 / 2 | 4 / 2 | 4 / 2 |
| other | 1 / 5 | 2 / 5 | 2 / 2 |
| wall refused by `thickness` (P272) | 1 / 1 | 1 / 1 | 1 / 1 |
| label wrong | 1 / 0 | 2 / 0 | 2 / 0 |
| gap with no word (replay only) | - | 3 / 0 | - |
| all | 69 / 59 | 47 / 48 | 45 / 50 |

- **The biggest cause has fallen; the next two stand behind it.** A room with two faults now shows its second one, so `faces-parallel` and "not
  found" rose while the total fell.
- **What is left of `no-crossing`:** on F-007 two found leaves lie on each other, once each is moved out to its plaster line (3 rooms in every
  reading, P283). On B-004 a trace is refused at a corner after the pieces under it gave way, so neither is held (P282).

<a id="result-of-one-line-faces"></a>
### Result of measuring each face on one drawn line (W1.239, 26 Dec 2026)

One change: [each face is measured on one drawn line](bim-reader-job.md#faces-on-one-drawn-line), and a wall is cut where a face steps. No check,
tolerance or prompt changed. Same scorer, same frozen counts. The code was frozen before the fresh readings and the unseen floors.

**Read this with the numbers:**

- **The unseen floors are the same two jobs**, by the same architects. They are no proof on another job.
- **The gain is one job's.** Nearly all of it is on B-004, where the fault was found. F-012 and F-007 stand where they stood.
- **The mark (80%) is met on 2 of 12 readings:** one of F-009, one of the unseen floor of B-004. The two readings of one floor differ by up to twofold.
- **A wrong area can stand with no flag.** 3 rooms of 15 and 5 of 28 on the unseen floors are held, not assumed, and are 11% to 52% off the printed
  area. The reading took no name and no area off those sheets (P281), so there was nothing to check them against.
- **The outside walls close on none of the readings.**
- **The first review of the push found three slips in `faces.py`**: a cut past a wall's end, a dot read as a line, and plaster pieces up to 10 mm apart
  added together. They were repaired after the runs, so the numbers here are the frozen code's. The repaired code on all 30 readings gives every
  room the same result. A few B-004 walls move 2 mm, one on the F-012 first floor 15 mm, and one per reading of the B-004 ground floor loses
  a cut at its very end.

**Unseen floors**, chosen by rule after the freeze: the ground floor of B-004 (the next number of rooms below its middle plan) and the first
floor of F-012. Two readings each, nothing changed after. Each cell is reading 1 / reading 2.

| | B-004 ground (31) | F-012 first (12) | Both (43) |
|---|---|---|---|
| held, not assumed | 13 / 26 | 2 / 2 | 15 / 28 |
| mark 1 (80%) | 42% / 84% | 17% / 17% | 35% / 65% |
| held, assumed | 5 / 0 | 0 / 0 | 5 / 0 |
| held rooms within 10% of the printed area | 11 of 13 / 21 of 25 | 0 of 1 / 0 of 1 | 11 of 14 / 21 of 26 |

- **F-012, first floor: one cause for all 10 rooms not held.** The outside wall is held as its outer leaf and its insulation. The inner block leaf is
  neither found nor traced, so every partition stops short of a wall (P279).
- **B-004, ground floor:** in reading 1 one wall between two flats and the lobbies was not read, and the back wall is broken at one place; in
  reading 2 both were.

**Before and after, from the 18 saved readings** (no new AI call). Three rounds: two as briefed, the third allowed by the manager for the B-002
loss only.

| | B-004 (39) | F-012 (13) | F-007 (11) | F-009 (18) | All (81) | B-002 (9) |
|---|---|---|---|---|---|---|
| readings of W1.236, before | 14 / 14 | 8 / 2 | 2 / 2 | 12 / 15 | 36 / 33 | 9 / 8 |
| round 1: cuts at steps up to 120 mm | 18 / 18 | 8 / 2 | 2 / 2 | 12 / 15 | 40 / 37 | 4 / 4 |
| round 2: steps of 5 to 25 mm only | 22 / 25 | 9 / 3 | 2 / 2 | 12 / 15 | 45 / 45 | 4 / 4 |
| **round 3: plaster drawn in pieces (kept)** | **22 / 25** | **9 / 3** | **2 / 2** | **12 / 15** | **45 / 45** | **9 / 8** |
| fresh readings of W1.237, before | 15 / 13 | 5 / 2 | 2 / 1 | 16 / 15 | 38 / 31 | |
| rounds 2 and 3 on them | 25 / 24 | 5 / 2 | 2 / 1 | 16 / 15 | 48 / 42 | |

- **`faces-parallel` refusals in the 16 readings: 48 before, 0 after.** Every B-004 room held is within 5% of its printed area.
- **Rooms lost: 5, all on B-004.** Four in replay only: `r20` (two readings), `r22` and `r24`. In each, the doorway now starts at a wall that was
  refused before, so the AI's saved word for the old gap does not fit and the two rooms run together. One, `r26`: a pier stands along a wall
  that is now held, and `room-edge` refuses the outline (P280).

**Two fresh readings of the four sheets**, new AI sessions, same prompts.

| | B-004 (39) | F-012 (13) | F-007 (11) | F-009 (18) | All (81) |
|---|---|---|---|---|---|
| held, not assumed | 25 / 20 | 2 / 1 | 2 / 2 | 18 / 13 | 47 / 36 |
| mark 1 (80%) | 64% / 51% | 15% / 8% | 18% / 18% | 100% / 72% | 58% / 44% |
| held, assumed | 4 / 3 | 0 / 0 | 1 / 1 | 0 / 5 | 5 / 9 |
| held rooms within 10% of the printed area | 25 of 25 / 20 of 20 | 1 of 1 / 1 of 1 | none printed | none printed | |

The fresh readings of W1.237 held 38 / 31. F-012 fell from 5 / 2 to 2 / 1: its replay did not move, so that is the reading, not the change.

**The causes left**, by one tester by eye, reading 1 / reading 2. Rooms held but more than 10% out are counted here too.

| Cause | Fresh, four sheets | Unseen floors |
|---|---|---|
| wall not found, or read short (P279) | **23 / 29** | **25 / 12** |
| wrong split (P280) | 3 / 5 | 3 / 5 |
| wall refused by `no-crossing` (P282, P283) | 4 / 3 | 0 / 0 |
| a pier or an end along a held wall, refused by `room-edge` (P280) | 2 / 2 | 3 / 3 |
| the AI's word for a doorway makes the outline assumed | 0 / 5 | 0 / 0 |
| other | 2 / 1 | 0 / 0 |
| wall refused by `faces-parallel` (P278) | 0 / 0 | 0 / 0 |
| all | 34 / 45 | 31 / 20 |

- **Two traces were still refused by `faces-parallel`**, in 12 new readings: one side of a bay (F-007) and a door drawn across a skew front
  (B-004, ground). No room hangs on either (P278, narrowed).
- **Next: P279.** It is over half of what is left, on both the known and the unseen floors.

<a id="result-of-room-names"></a>
### Result of reading the names and areas a sheet prints (W1.240, 26 Dec 2026)

One change: [names, areas, sizes and the room list](bim-reader-job.md#room-names) are read from the page's text, and a held room with nothing
printed to check it is listed as "not checked". No check, tolerance or prompt changed. All 30 saved readings were built again; no new AI call. Two rounds:
the second mended a list row that gave a bare count as a room's number.

**Read this with the numbers:**

- **The fairer number is 91%.** On 24 counted plans with readable text that were not used to build it, code read 421 of 465 names, under the 95% mark, and
  0 of 286 areas wrong. Looked at once; nothing was tuned on them. W1.241 then mended two faults that also occur there (a strength read as a
  room number, "open plan" refused): 434 of 465 (93%), which is no longer a blind number. Most misses left are short forms (P284). Three
  more plans have no readable text: 0 of 93.
- **Fewer rooms are held, and that is right.** 18 room results went from held to assumed, each with its question: 12 were 11% to 52% out, 6 were
  6% to 8% out.
- **About two in five held rooms are still not checked:** 103 of 288. F-007 and F-009 print no area at all. They are listed so.
- **One tiny riser is still more than 10% from its print**, in both readings of one floor: 0.08 m2 against a printed 0.1, which is rounding. Its label
  stands outside it, so it is listed as not checked and its name is asked about. It is a shaft, so it is in no score.

| Mark | Result |
|---|---|
| names read, the seven plans of the 30 readings, 95% | **154 of 161 (95.7%)**: met, with little to spare |
| numbers read wrong, 0 | **0** of 116 areas the count also holds |
| rooms scored, held, not flagged, more than 10% from a printed area, 0 | **0** (12 before) |

Held, not assumed, before and after; then checked and not checked. Each row adds up its readings.

| Saved readings | Before | After | Checked | Not checked |
|---|---|---|---|---|
| W1.236, 8 readings (162) | 90 | 87 | 56 | 31 |
| W1.237, 8 readings (162) | 90 | 87 | 53 | 34 |
| W1.239, 8 readings (162) | 83 | 83 | 48 | 35 |
| unseen floors, 4 readings (86) | 43 | 31 | 28 | 3 |
| all (572) | 306 | 288 | 185 | 103 |
| B-002, 2 readings (18) | 17 | 17 | 17 | 0 |

- **The first review of the push found three layouts not drawn before**: the number under the name, "area" as a word of the name, and an odd name on one line
  with its area. Repaired after the runs; the repaired code reads the very same names, areas and list off all seven plans, so no room result moves.
- **The names missed:** three lifts whose text runs on into a product's name or size; three printed only on outside dimension strings; one in a note's style.
- **W1.241 settled the second review:** no line with an area vanishes, each area names its source, a strength is no room number. The 30 readings
  were built again: every room result and every number above is the same. In them 18 areas on the seven sheets are tied to no name, none of them on a
  plan: seven subtotals and totals each on the two sheets with a room list, and four storey areas on another.

<a id="result-of-two-looks"></a>
### Result of asking for whole walls, then looking again once (W1.242, 26 Dec 2026)

One change: [how the AI is asked](bim-reader-job.md#two-looks). No check, tolerance, finder or measuring code changed. Written on two trial readings of
the F-012 ground floor, then prompts and code were frozen with hashes and committed before any reading below. Two fresh readings a floor.

**Read this with the numbers:**

- **The new jobs are three jobs of the first firm, vector sheets at 1:50.** They say nothing of picture pages or other scales. The tester saw
  the three pages, small, to set the plan box before the prompt was written.
- **"Held" is a room in its place, not a proven area.** F-005 and F-011 print no areas, so nothing on them is checked: of the 75 rooms held on the new jobs
  8 have a printed area to agree with, all within 2%.
- **The mark "no wrong area without a flag" is NOT met.** One room breaks it, in both readings: an en-suite on the F-012 first floor is held at 5.2 m2, printed 9.2. An
  "open" line cuts it in two (P280). Code tied the name to the other half, so this half has no name and is listed only as "not checked".
  It was not held at all before, so the fault did not show.
- **The outside walls still close on none of the 18 readings.**
- **One new check of ours failed after the freeze.** It refused a first look that left strip ids out. On the two B-004 floors 34 to 49 of 108 and 123 ids lie
  hidden under each other (P285), so it refused all four readings twice. The first answer of each was then used as given, a strip with no label counted as no wall, as in
  every earlier run. The check now lists them instead. No prompt, measuring or scoring changed.

**New jobs, ground floors, never run before.** Each cell is reading 1 / reading 2.

| | F-005 (14) | F-008 (20) | F-011 (14) | All (48) |
|---|---|---|---|---|
| held, not assumed, after the first look | 11 / 11 | 13 / 13 | 12 / 14 | 36 / 38 |
| **after the look again** | **11 / 11** | **14 / 14** | **11 / 14** | **36 / 39** |
| mark 1 (80%) | 79% / 79% | 70% / 70% | 79% / 100% | 75% / 81% |
| held in both readings; in either | 11; 11 | 13; 15 | 11; 14 | 35; 40 |
| held, assumed | 0 / 0 | 5 / 6 | 1 / 0 | 6 / 6 |
| of the rooms held, with a printed area to check against | **0** / **0** | 4 / 4 | **0** / **0** | **4 of 36 / 4 of 39** |
| held, over 10% off its printed area, no flag (mark: 0) | none to compare | 0 / 0 | none to compare | 0 / 0 |
| two counted rooms held as one, no flag (added in W1.250, [corrected](#result-of-no-silent-gap)) | 0 / 0 | 0 / 2 | 1 / 0 | **1 / 2** |

So 8 of the 75 rooms held here were checked against a printed area; the other 67 were not. The tester had seen these three pages before the prompt was written.

**The six floors run before.** "Before" is the last fresh and unseen readings with today's code.

| | B-004 middle (39) | F-012 ground (13) | F-007 (11) | F-009 (18) | B-004 ground (31) | F-012 first (12) | All (124) |
|---|---|---|---|---|---|---|---|
| before | 25 / 20 | 2 / 1 | 2 / 2 | 18 / 13 | 9 / 20 | 1 / 1 | 57 / 57 |
| after the first look | 24 / 24 | 10 / 10 | 7 / 11 | 15 / 15 | 15 / 15 | 10 / 8 | 81 / 83 |
| **after the look again** | **27 / 26** | **10 / 10** | **11 / 10** | **15 / 15** | **17 / 18** | **10 / 8** | **90 / 87** |
| mark 1 (80%) | 69% / 67% | 77% / 77% | 100% / 91% | 83% / 83% | 55% / 58% | 83% / 67% | 73% / 70% |
| held in both; in either, before | 19; 26 | 1; 2 | 2; 2 | 13; 18 | 8; 21 | 1; 1 | 44; 70 |
| after the first look | 22; 26 | 10; 10 | 7; 11 | 15; 15 | 14; 16 | 7; 9 | 75; 87 |
| after the look again | 25; 28 | 10; 10 | 10; 11 | 15; 15 | 16; 19 | 7; 9 | 83; 92 |
| held, assumed, after the look again | 6 / 6 | 0 / 0 | 0 / 0 | 1 / 1 | 3 / 5 | 2 / 2 | 12 / 14 |
| held, over 10% off its printed area, no flag (mark: 0) | 0 / 0 | 0 / 0 | none printed | none printed | 0 / 0 | **1 / 1** | **1 / 1: not met** |
| two counted rooms held as one, no flag (added in W1.250, [corrected](#result-of-no-silent-gap)) | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | **1 / 1** |

**F-009 went down in reading 1, from 18 to 15** (13 to 15 in reading 2). **Both B-004 floors stand on first looks our own new check had refused;** it was skipped for them.
The en-suite above is counted as held on the F-012 first floor, and left out of its "in both" and "in either".

- **The first look does most of it, and the readings agree more.** Rooms held in one reading and not in the other: 26 before, 12 after the first look, 9 after
  the look again. The F-012 ground floor is the trial floor; without it the six go from 55 / 56 to 80 / 77 of 111.
- **The look again gains 17 rooms and loses 3,** over all 18 readings. It gains where a wall was refused or missed (B-004, F-007, F-008) and gains
  nothing on five floors. Lost: an entrance wall traced again and refused by `no-crossing`; a label rightly changed that opened a corner; a room that now runs into
  its neighbours (B-004 ground).
- **It answers "open by design" or "nothing there" where that is so.** 6 of the 18 looks traced no wall; none was seen to add a wall just to close a space.
- **False walls, looked at on the picture of each of the 18 final readings:** no traced wall stands where none is drawn. Two found strips are held wrongly: a neighbour's
  wall below the plan (both B-004 ground readings, new) and a stretch across an open fireplace (F-007 reading 1; there before too). The thin front of the lift is held as a
  wall on the F-012 first floor.
- **What it costs:** 84 answers used in 18 readings, 4.7 a reading against 3 before; with the 5 refused ones 89 calls and 97 minutes of the AI. A reading takes 3 to 29 minutes, code
  included.
- **Something was lost.** F-009 held 18 of 18 in one reading before. The glass screen between its hall and dining room used to be traced; the new wording says not to trace
  thin glass screens, for any drawing, and the gap question then cannot name it. Two rooms run together in both readings. The same on F-005.

**The causes left,** after the look again, by one tester, by eye and from what code said of each space, reading 1 / reading 2. A room held but more than 10% out is counted here too.

| Cause | New jobs | Six floors |
|---|---|---|
| wall not traced, or a corner or an end left open (P279) | 3 / 0 | 10 / 16 |
| split by an "open" line, or open plan cut in the wrong place (P280) | 0 / 0 | **13 / 13** |
| a pier or an end along a held wall, refused by `room-edge` (P280) | 0 / 0 | 5 / 3 |
| glass screen nobody holds (P279) | 2 / 2 | 4 / 3 |
| curved wall (P279) | 1 / 1 | 1 / 1 |
| walls right by eye; the printed area takes in more than the room, or is a slip (P286) | **5 / 5** | 1 / 1 |
| wall refused by `no-crossing` | 1 / 0 | 0 / 0 |
| other: an assumed edge, a small room over 5% off | 0 / 1 | 1 / 1 |
| all | 12 / 9 | 35 / 38 |

- **Walls not found were 48 / 41 rooms on the six floors before, now 15 / 20** with the glass and curved ones. Most of a cavity wall's second leaf is gone from the list.
- **P279 and P280 are now about level.** On the six floors P280 is 18 rooms against 15 in reading 1, and 16 against 20 in reading 2; on the new jobs P279 is 6 / 3 and P280 none.
  **Next, proposed: P280,** because it also holds a wrong area with no flag. The manager decides.

<a id="result-of-the-open-lines"></a>
### Result of ending open lines at the rooms the sheet prints (W1.244, 26 Dec 2026)

One change: [open lines and edges along a wall](bim-reader-job.md#open-lines). The 18 readings above were built again from the AI's saved answers: no new look at a drawing,
and nothing in `bim/bimmodel` changed. One round.

**Read this with the numbers:**

- **The mark "no wrong area without a flag" was called met here. It is not** ([corrected](#result-of-no-silent-gap)): 2 / 2 spaces hold two counted rooms as one, with no flag. No counted room with a printed area is over 10% off it. Rooms with nothing printed prove nothing: the plans of F-005,
  F-007, F-009 and F-011 print no area.
- **The rule was written with these readings known.** The tester had listed the open lines, the names and the printed areas on them before writing it. So this is no blind test, and
  the three new jobs show no gain.
- **Where a line was taken away, the printed area chose it.** It is not a second opinion on those spaces any more: 4 / 2 on the B-004 middle floor, 1 / 1 on its ground floor,
  2 / 2 on the F-012 first floor. All fit within 2.3%.

Held, not assumed, reading 1 / reading 2:

| | Before | After | Won | Lost |
|---|---|---|---|---|
| F-005 (14), new job | 11 / 11 | 11 / 11 | 0 / 0 | 0 / 0 |
| F-008 (20), new job | 14 / 14 | 14 / 14 | 0 / 0 | 0 / 0 |
| F-011 (14), new job | 11 / 14 | 11 / 14 | 0 / 0 | 0 / 0 |
| **new jobs (48)** | **36 / 39** | **36 / 39** | 0 / 0 | 0 / 0 |
| B-004 middle (39) | 27 / 26 | 28 / 26 | 1 / 0 | 0 / 0 |
| F-012 ground (13) | 10 / 10 | 10 / 10 | 0 / 0 | 0 / 0 |
| F-007 (11) | 11 / 10 | 11 / 10 | 0 / 0 | 0 / 0 |
| F-009 (18) | 15 / 15 | 15 / 15 | 0 / 0 | 0 / 0 |
| B-004 ground (31) | 17 / 18 | 19 / 21 | 2 / 3 | 0 / 0 |
| F-012 first (12) | 10 / 8 | 11 / 9 | 1 / 1 | 0 / 0 |
| **six floors (124)** | **90 / 87** | **94 / 91** | 4 / 4 | 0 / 0 |
| held, over 10% off its printed area, no flag (mark: 0) | 1 / 1 | **0 / 0** | | |
| two counted rooms held as one, no flag, all 18 readings (added in W1.250) | 2 / 3 | **2 / 2** | | |

On the six floors 88 rooms are held in both readings and 97 in either (before: 83 and 92). Held as assumed: 13 / 13 (before 12 / 14); on the new jobs 6 / 6, as before.

- **The en-suite is one room again,** 9.0 m2 against 9.2 printed, in both readings. It was in the "before" count with its wrong area, so it is not in "won".
- **`room-edge` refuses no room any more** (it refused 5 / 3 on the six floors). 2 / 2 of them are won; the others are held as assumed, since their open line is in the wrong place.
- **A line taken away can show another fault.** On the B-004 middle floor 2 / 1 spaces now hold two rooms each, with a question about the two names: a wall between them was never held.
- **A space with no name beside a room that does not fit is now marked:** one on B-004's middle floor and one on F-008 in both readings, one on B-004's ground floor in reading 1.

**The causes left,** reading 1 / reading 2, counted as before:

| Cause | New jobs | Six floors |
|---|---|---|
| wall not traced, or a corner or an end left open (P279) | 3 / 0 | 14 / 18 |
| an open line in the wrong place, most between two named rooms (P280) | 0 / 0 | **9 / 9** |
| an edge along a held wall, refused by `room-edge` | 0 / 0 | **0 / 0** |
| glass screen nobody holds (P279) | 2 / 2 | 4 / 3 |
| curved wall (P279) | 1 / 1 | 1 / 1 |
| walls right by eye; the printed area takes in more than the room, or is a slip (P286) | 5 / 5 | 1 / 1 |
| wall refused by `no-crossing` | 1 / 0 | 0 / 0 |
| other | 0 / 1 | 1 / 1 |
| all | 12 / 9 | 30 / 33 |

The first row is up by 4 / 2: rooms counted under P280 before, whose missing wall now shows.

**Then W1.245** marked the rooms that rest on an open line: the next result.

<a id="result-of-the-marks"></a>
### Result of marking the rooms that rest on an open line (W1.245, 26 Dec 2026)

One change: [a room beside an open line, with nothing printed to check it, is held as assumed](bim-reader-job.md#open-lines), not as sure. The same 18 readings, built again from the saved
answers. Nothing in `bim/bimmodel` changed.

**No room was lost: "found" is the same for every floor and reading.** What moved is from sure to assumed. Reading 1 / reading 2:

| | Found (sure + assumed) | Sure, before | **Sure, after** | Assumed, before | Assumed, after | Questions for open lines |
|---|---|---|---|---|---|---|
| F-005 (14), new job | 11 / 11 | 11 / 11 | **7 / 7** | 0 / 0 | 4 / 4 | 7 / 7 |
| F-008 (20), new job | 19 / 20 | 14 / 14 | **12 / 12** | 5 / 6 | 7 / 8 | 4 / 4 |
| F-011 (14), new job | 12 / 14 | 11 / 14 | **11 / 14** | 1 / 0 | 1 / 0 | 0 / 0 |
| **new jobs (48)** | 42 / 45 | 36 / 39 | **30 / 33** | 6 / 6 | 12 / 12 | 11 / 11 |
| B-004 middle (39) | 35 / 33 | 28 / 26 | **28 / 26** | 7 / 7 | 7 / 7 | 1 / 1 |
| F-012 ground (13) | 10 / 10 | 10 / 10 | **10 / 10** | 0 / 0 | 0 / 0 | 0 / 0 |
| F-007 (11) | 11 / 10 | 11 / 10 | **9 / 8** | 0 / 0 | 2 / 2 | 2 / 2 |
| F-009 (18) | 16 / 16 | 15 / 15 | **15 / 15** | 1 / 1 | 1 / 1 | 1 / 1 |
| B-004 ground (31) | 23 / 25 | 19 / 21 | **19 / 20** | 4 / 4 | 4 / 5 | 3 / 1 |
| F-012 first (12) | 12 / 10 | 11 / 9 | **11 / 9** | 1 / 1 | 1 / 1 | 0 / 0 |
| **six floors (124)** | 107 / 104 | 94 / 91 | **92 / 88** | 13 / 13 | 15 / 16 | 7 / 5 |

- **It fixes no wrong area that is known.** It says of 6 / 6 and 2 / 3 rooms that nobody checked where they end.
- **It falls on sheets that print no areas:** F-005 and F-007 most. The question then gives the area of the joined rooms together, sure, so the floor's total does not hang on the split.
- **The share held as sure on the new jobs is now 30 / 33 of 48.** The marks of [step 5](#build-order) are for rooms not assumed, so they fall with it.
- The causes left are those of [W1.244](#result-of-the-open-lines), plus these rooms.

<a id="result-of-ends-run-on"></a>
### Result of running wall ends on over a slit (W1.246, 26 Dec 2026)

One change: [a wall's end that stops under 50 mm short of the wall it meets is run on to it](bim-reader-job.md#ends-run-on), where the AI had said the gap is already closed. The same 18 readings,
built again from the saved answers. Nothing in `bim/bimmodel` changed. One round.

**This is no blind test.** The tester had looked at these 18 readings first, room by room, and knew which slits cost rooms before the rule was written. It shows what the rule repairs, not
what it does on a floor nobody has looked at.

Reading 1 / reading 2. "Found" is sure and assumed together:

| | Found, before | **Found, after** | Sure, before | **Sure, after** | Ends run on | Length added, m |
|---|---|---|---|---|---|---|
| F-005 (14), new job | 11 / 11 | 11 / 11 | 7 / 7 | **7 / 7** | 2 / 2 | 0.054 / 0.054 |
| F-008 (20), new job | 19 / 20 | 20 / 20 | 12 / 12 | **13 / 12** | 1 / 1 | 0.014 / 0.014 |
| F-011 (14), new job | 12 / 14 | 14 / 14 | 11 / 14 | **13 / 14** | 1 / 0 | 0.011 / 0 |
| **new jobs (48)** | 42 / 45 | **45 / 45** | 30 / 33 | **33 / 33** | 4 / 3 | 0.079 / 0.068 |
| B-004 middle (39) | 35 / 33 | 37 / 39 | 28 / 26 | **33 / 31** | 4 / 6 | 0.051 / 0.074 |
| B-004 ground (31) | 23 / 25 | 26 / 28 | 19 / 20 | **22 / 23** | 5 / 5 | 0.124 / 0.128 |
| F-012 ground (13) | 10 / 10 | 10 / 10 | 10 / 10 | **10 / 10** | 0 / 0 | 0 / 0 |
| F-007 (11) | 11 / 10 | 11 / 11 | 9 / 8 | **9 / 9** | 0 / 1 | 0 / 0.025 |
| F-009 (18) | 16 / 16 | 16 / 16 | 15 / 15 | **15 / 15** | 1 / 0 | 0.038 / 0 |
| F-012 first (12) | 12 / 10 | 12 / 12 | 11 / 9 | **11 / 11** | 0 / 2 | 0 / 0.024 |
| **six floors (124)** | 107 / 104 | **112 / 116** | 92 / 88 | **100 / 99** | 10 / 14 | 0.213 / 0.251 |

- **No room was lost. Wrong areas with no flag: 2 / 2 before, 1 / 1 after** ([corrected](#result-of-no-silent-gap): it said 0 / 0).
- **The rule that both ends must agree costs 6 / 6 rooms held as sure, and 3 / 0 found, all on B-004.** Five and four ends were asked about, all because two words disagree; none for a missing word. In each, the second word was given for
  the gap ahead of its own end, which leads elsewhere (P288). Tried apart, with a second word counted only where its gap is this one, they are held (one of them as assumed) and no wrong area appears. So decided, and built: [W1.248](#result-of-one-word-one-slit).
- **The longest run is 63 mm,** at a sloped corner on B-004's ground floor (both readings): the slit is under 50 mm, the middle of the end has further to go. Every other is under 40 mm.
- **What is left of P279** is what no slit explains: a wall refused because of a scrap of found strip, a pier and a block not held, and a cupboard front that is no wall.

<a id="result-of-outside-corners"></a>
### Result of running outside walls to their corners (W1.247, 26 Dec 2026)

One change: [two outside walls that meet at a corner end where their middle lines cross, and a scrap a longer one covers is not offered](bim-reader-job.md#outside-corners). After its rooms, the
storey is closed. The same 18 readings, built again from the saved answers. Nothing in `bim/bimmodel` changed. **No blind test:** the tester knew these readings and their outside walls first.

- **Rooms do not move.** Found, reading 1 / 2: new jobs 45 / 45 of 48, six floors 112 / 116 of 124, as before. Sure: 33 / 33 and 100 / 99, as before. No room lost. Wrong areas with no flag 1 / 1, as before ([corrected](#result-of-no-silent-gap): it said none).
- **The outside ring closes in 3 of 18 readings,** on 2 of 9 plans, the first ever to close from a drawing: F-012 ground (both readings) and F-012 first (reading 2). Before: none.
- 218 corners were made and 38 scraps left out (37 found strips, one traced jamb), over the 18 readings. 268 ends stay open.

**The first double check,** where the ring closes:

| | Inside the ring | Rooms | Inside walls | Not held | Rooms with a printed area: outline against printed |
|---|---|---|---|---|---|
| F-012 ground, both readings | 244.73 m2 | 229.48 m2 | 15.24 m2 | 0.01 m2, 0.0% | 9 of 11: 198.59 against 200.90 m2, 1.1% under |
| F-012 first, reading 2 | 141.89 m2 | 135.05 m2 | 6.84 m2 | 0.00 m2, 0.0% | 11 of 12: 132.67 against 132.88 m2, 0.2% under |

"Not held" near 0 proves that no space inside the ring was left out. It does not prove the walls are right: rooms are the empty space between the walls held, so the sum fits by the way it is made.
The last column is the independent one: areas the architect printed.

**Why the other 15 stay open.** `walls-close` did not change, and this is the case for the manager:

- **Steps, 145 of the 268 open ends.** An outside wall gets thicker, often with one face straight on. Its middle line then jogs by half the change (31, 55 and 57 mm seen) and the ends are more than 10 mm apart,
  though the drawing is right and nothing is missing. No reading can pass such a floor as the check stands.
- **What the check protects:** a wall missing, or read too short; one read twice; a garage or a key plan as a second ring; a wall read on the wrong line.
- **Smallest change:** two ends also count as met where the walls run the same way (0.5 degrees), their ends touch, and one face runs straight on (both within 10 mm). The ring steps across the thickness there.
- **What it would lose:** a wall read too thick or too thin on one side, next to one read right, would no longer keep the ring open. The step would be listed instead. A wall missing, short, or read twice is still refused.
- **What it would bring, tried apart on these readings:** one more, B-004 middle, reading 1. With any step allowed, also one where neither face runs on, F-009 reading 2 closes too (one step of 224 mm); that gives up far more.
- **So steps are not the only cause.** The rest: a glass screen or a door frame marked outside that stops inside a thicker jamb, two leaves of one wall held apart, short lengths of wall with nothing held between them,
  an outside wall that carries on as an inside one.

<a id="result-of-one-word-one-slit"></a>
### Result of a word counting only on its own slit, and of scraps in a corner (W1.248, 26 Dec 2026)

Two changes, scored one after the other on the same 18 readings, built again from the saved answers. **No blind test:** both were chosen from these readings. Reading 1 / 2:

| | Found | Sure | Ends asked about |
|---|---|---|---|
| before (W1.247): new jobs (48) | 45 / 45 | 33 / 33 | 0 / 0 |
| before: six floors (124) | 112 / 116 | 100 / 99 | 5 / 4 |
| [a word counts only on its own slit](bim-reader-job.md#ends-run-on): new jobs | 45 / 45 | 33 / 33 | 0 / 0 |
| the same: six floors | 115 / 116 | **106 / 105** | 0 / 0 |
| then [a scrap in a corner gives way](bim-reader-job.md#pieces-and-traces-settled): new jobs | 45 / 45 | 33 / 33 | 0 / 0 |
| the same: six floors | 116 / 116 | **107 / 105** | 1 / 0 |

- All of the gain is on B-004's two floors. No room lost. Wrong areas with no flag 1 / 1, before and after ([corrected](#result-of-no-silent-gap): it said none). Length added by the words on the six floors 0.213 / 0.251 m to 0.346 / 0.353 m.
- The scrap rule wins one room, in one reading: the wall that was refused whole is held. It takes scraps away in 7 of the 18 readings, on 4 plans.

<a id="result-of-the-fresh-run"></a>
### Result of the fresh run on floors nobody has looked at (W1.249, 26 Dec 2026)

Four floors nobody had read or tuned on, chosen by a rule written first: B-004's basement and fifth floor, the first floors of F-008 and F-011. Prompts and code were frozen in a commit before the first reading
([hashes](../../requirements/briefs/W1.249.md)); two readings each, none run again, nothing changed after. The jobs themselves were known: other floors of all three had been used before. The tester had read totals by plan in earlier work, and saw the four pages once, small, to set the plan box.

| Unseen floors, reading 1 / 2 | B-004 basement | B-004 fifth | F-008 first | F-011 first | All |
|---|---|---|---|---|---|
| rooms counted | 14 | 27 | 33 | 11 | 85 |
| found | 14 / 14 | 27 / 27 | 31 / 33 | 10 / 10 | **82 / 84** (96% / 99%) |
| sure | 12 / 12 | 23 / 24 | 17 / 16 | 8 / 8 | **60 / 60** (71% / 71%; mark 80%) |
| sure in both / in either | 12 / 12 | 23 / 24 | 15 / 18 | 8 / 8 | 58 / 62 |
| sure and checked against a printed area | 7 / 7 | 23 / 24 | 10 / 10 | none printed | 40 / 41 |
| wrong area with no flag (mark: 0) | 0 / 0 | 0 / 0 | **1 / 0** | 0 / 0 | **1 / 0: not met** |
| outside ring closed | no / no | no / no | no / no | no / no | **0 of 8** |

- **Areas.** Of all rooms found with a printed area (51 / 52), 40 / 42 are within 5% and 44 / 45 within 10%. That every *sure* room fits its printed area proves little: a room that does not fit is not called sure. The other 20 / 19 sure rooms have nothing printed; they
  were looked at by eye only.
- **The wrong area with no flag** was found by eye, not by the scorer, which lists the room as "not held". A bathroom on F-008 runs into the hall beside it through a gap of 174 mm. The AI said "already closed", code runs a wall on over 50 mm at most, left the gap
  open and asked nobody (P290). On the 18 saved readings of W1.248 the same check finds one space of F-012 in both, [corrected](#result-of-no-silent-gap) since.
- **Glass gave nothing on the unseen floors, and did no harm.** No screen is drawn in the spaces code looked at: 25 / 30 lines asked, all "not a screen", right by eye.

| Known floors, reading 1 / 2, for the glass | F-009 ground | F-005 ground |
|---|---|---|
| rooms counted | 18 | 14 |
| found, without the glass answers, then with | 16 / 16, then **18 / 18** | 11 / 11, then **13 / 13** |
| sure, without, then with | 15 / 15, then 15 / 15 | 7 / 7, then **9 / 9** |
| outside ring closed | no / no | no / no |

Nothing is printed to check on either. F-009's two new rooms also rest on an open line, so they are held as assumed.

**Why a room of the unseen floors is not sure** (25 / 25):

| Cause | Reading 1 / 2 |
|---|---|
| an "open between rooms" line beside it (P280) | 12 / 13 |
| does not fit its printed area; on F-008 three bedrooms fit within 5% once the cupboard inside is added, so the sheet seems to count it (P286) | 10 / 8 |
| a side that code drew, where no wall was held | 1 / 4 |
| a slit or a refused wall | 2 / 0 |

- **False edges by eye:** of the open lines and the sides code drew, 14 of 16 and 15 of 20 stand where nothing parts two rooms, most of them across one open-plan room or office. Each room beside one is marked, so no area is called sure because of it. They are the largest cause left.
- **The outside ring closes on none of the 12 readings** (6 to 30 loose ends each), so the floor's own sum is not checked anywhere here (P279, P289).
- **Cost:** unseen floors 26 / 24 AI calls, 26 / 23 minutes of AI, 57 / 51 minutes in all for four floors; known floors 12 / 12 calls, 8 / 8 minutes. One answer was refused and asked once more.

<a id="result-of-no-silent-gap"></a>
### Result of the scorer that sees merged rooms, and of gaps left open (W1.250, 26 Dec 2026)

**The scorer.** Two counted rooms in one space were only "not held", even when the space was held as sure under one name. Nobody was told, so that is a wrong area with no flag, and it is now counted as one
(`proto/w1236/merged.py`). A space with no name or two names is always a question, and an assumed one is marked: those are not counted. On the four unseen floors of W1.249, as they were run, it says **1 / 0**, as found by eye.

**Published counts corrected,** all 18 readings, wrong areas with no flag, reading 1 / 2:

| | Said | Now | What |
|---|---|---|---|
| W1.242, after the look again | 1 / 1 | **3 / 4** | F-012 ground 1 / 1, F-011 1 / 0, F-008 0 / 2, F-012 first 1 / 1 (known then) |
| W1.244 and W1.245 | 0 / 0 | **2 / 2** | F-012 ground 1 / 1, F-011 1 / 0, F-008 0 / 1 |
| W1.246, W1.247, W1.248 | 0 / 0 | **1 / 1** | F-012 ground 1 / 1 |

In the older runs of W1.240 it finds 3 more in 30 readings (F-012 twice, F-009 once), where none was said. **The F-012 one** is a room and the cupboard in it, whose front nobody traced (P279). The two together are 4% under the area
printed for the room, so the sheet may count the cupboard in; the frozen count parts them, and the count decides.

**Gaps said "already closed" that stand open** are [asked about by id](bim-reader-job.md#gaps-left-open), and a room they touch is assumed unless its printed area fits. All 30 saved readings built again, **all of them known floors now**:

| Reading 1 / 2 | Found, before and after | Sure, before and after | Rooms lost | Wrong with no flag, before | **After** |
|---|---|---|---|---|---|
| new jobs of W1.242 (48) | 45 / 45 | 33 / 33 | 0 / 0 | 0 / 0 | 0 / 0 |
| six floors (124) | 116 / 116 | 107 / 105 | 0 / 0 | 1 / 1 | **1 / 1** (F-012) |
| four floors of W1.249 (85) | 82 / 84 | 60 / 60 | 0 / 0 | 1 / 0 | **0 / 0** |
| F-009 and F-005 with the glass (32) | 31 / 31 | 24 / 24 | 0 / 0 | 0 / 0 | 0 / 0 |

- **94 gaps were called "already closed" and closed by no code step.** 37 are filled from end to end by a held wall or pier. **57 stand open and are asked about now,** in 16 of 30 readings: 36 outside every room, 21 inside one.
- **One room moved from sure to assumed: the F-008 bathroom.** The other rooms touched fit their printed area, or were assumed already.
- **The F-012 one is not of this kind.** No gap was seen there, so there is no word to doubt.

**Lines that may be a glass screen, joined with no rounded keys** (P291, found by the review of W1.249). No line is lost on the 30 readings. The 12 of W1.249 ask about the very same lines, so their answers stand. On B-004's middle floor one more line is found, in both
readings; those 18 readings never had the glass question, so no AI was asked about it. Built again, every number in the table above is the same.

<a id="result-of-inside-doors"></a>
### Result of the inside doors on two jobs (W1.254, 27 Dec 2026)

[How a door is read](bim-reader-job.md#inside-doors). Saved walls and rooms, two readings, a fresh AI session for each floor and reading (10 calls). Scored on the frozen count and a list of printed widths frozen before any code. **Not a blind run:** the finder was
built on these five floors, and code was fitted while the count of doors was in view. The widths and tags were opened only after code and prompt were committed. Reading 1 / 2:

| Floor | Doors | At the right place | **Found, in the right wall** | Sure | With a printed width | **Held within 10%** |
|---|---|---|---|---|---|---|
| B-004 basement | 19 | 17 / 17 | **10 / 10 (53%)** | 10 / 10 | 16 | **11 / 11 (69%)** |
| B-004 ground | 30 | 29 / 29 | 29 / 28 (97% / 93%) | 20 / 19 | 26 | 26 / 26 (100%) |
| B-004 first | 35 | 33 / 33 | 33 / 33 (94%) | 31 / 31 | 35 | 31 / 31 (89%) |
| B-004 fifth | 25 | 23 / 23 | 23 / 23 (92%) | 23 / 23 | 25 | 23 / 23 (92%) |
| F-007 ground | 9 | 9 / 9 | 9 / 9 (100%) | 8 / 8 | 9 | 9 / 9 (100%) |
| **All** | **118** | **111 / 111** | **104 / 103 (88% / 87%)** | **92 / 91 (78% / 77%)** | **111** | **100 / 100 (90%)** |

- **No false door, wrong size or wrong tag without a flag,** in either reading. One place that is no inside door was held in reading 1, with three questions on it. No size was wrong, flagged or not.
- **91 of the 100 sizes came through the second sheet** (B-004's setting-out plans), in each reading. All 91 tags are the listed ones.
- **The basement fails both marks.** At most 11 of its 19 doors have a held wall between the right two rooms (known before the build). Of the 9 not found, the same in both readings, **none is for want of the door's own wall**: that wall is held each time.
  - 7 stand at the right place, but a counted room beside them is held in pieces, split at open stretches, and the door opens on a piece that is not matched to the room. For 6 of them it is one and the same big room.
  - 2 are drawn closed with no swing (P292). One of the two opens on that same split room, so it would have failed too.
  - Of its 16 printed widths 5 are not held: 4 doors print no tag on any sheet we read, 1 is a door drawn closed.
- **Doors missed, 7:** 6 are drawn closed with no swing, so code marks no place (P292); 1 has no wall held.
- **Widths missed, 11:** 5 of those closed doors; 4 with no tag printed; 2 tags too near to two doors.
- **Found, not sure, 12 / 12:** the schedule names a room by another name than the plan, 6; no tag stands by it, 3; its tag stands as near to another door, 2; the wall is drawn right through, 1.
- **Net areas: none has a number.** Each partition with a door names what is missing: its height, which these readings do not have. This is the next gap for a firm's list (P294).
  - On the five floors all 321 / 337 inside walls held lack a height, the 98 / 96 with a door in them included.
  - The sheets we hold do print heights, but no step reads them (looked up as text, 27 Dec, a count only). B-004: 3 wall type sheets print a greatest height by type and floor, for all four floors; 8 ceiling plans print some floor to ceiling heights; 3 sections print floor levels.
    F-007: 2 section sheets name floor to ceiling and floor to floor heights. A type's greatest height is a limit, not each wall's own height.
- **After W1.256** (the schedule reader's rules made strict) the ten saved answers were run again: the same doors, tags, sizes and doubts, so the table stands. **Since W1.259 only 8 / 8 of these doors are sure, not 92 / 91;** found doors and widths are the same ([why](#result-of-the-schedule-reader)).
- **Widths counted apart since W1.258:** all 100 / 100 were read off a schedule. 6 / 6 more doors with a printed width are held with one measured on the plan; 3 / 3 of those are within 10%. They were never in the 100.
- Lift doors (6) are not in the numbers; none was held as a door.

<a id="result-of-inside-doors-on-five-more-jobs"></a>
### Result of the inside doors on five more jobs (W1.257, 27 Dec 2026)

**The marks are not met.** Code, prompt and words as merged; rules and hashes were pushed before the first reading ([brief](../../requirements/briefs/W1.257.md)). These floors are known from the rooms work and the door count, and the door finder saw them for the first time: **a first run, not a blind one.**
Two readings, reading 1 / 2. The ceiling: doors with a held wall between the right two rooms.

| Floor | Doors | Ceiling | At the right place | **Found, in the right wall** | Sure | With a printed width | **Held within 10%** |
|---|---|---|---|---|---|---|---|
| F-005 ground | 12 | 9 / 9 | 2 / 2 | **2 / 2 (17%)** | 0 / 0 | 11 | 0 / 0 |
| F-008 ground | 25 | 25 / 25 | 21 / 21 | 21 / 21 (84%) | 1 / 1 | 25 | 2 / 2 |
| F-008 first | 40 | 32 / 36 | 19 / 20 | **14 / 19 (35% / 48%)** | 1 / 1 | 40 | 3 / 3 |
| F-009 ground | 16 | 12 / 12 | 15 / 15 | **12 / 12 (75%)** | 0 / 0 | no schedule | - |
| F-011 ground | 12 | 12 / 12 | 2 / 5 | **2 / 5 (17% / 42%)** | 2 / 4 | 12 | 0 / 0 |
| F-011 first | 9 | 7 / 7 | 4 / 4 | **3 / 3 (33%)** | 2 / 2 | 9 | 0 / 0 |
| F-012 ground | 10 | 9 / 9 | 9 / 9 | 9 / 9 (90%) | 0 / 0 | 8 | 0 / 0 |
| F-012 first | 9 | 9 / 9 | 8 / 8 | 8 / 8 (89%) | 0 / 0 | no schedule | - |
| **All** | **133** | **115 / 119** | **80 / 84** | **71 / 79 (53% / 59%)** | **6 / 8 (5% / 6%)** | **105** | **5 / 5 (5%)** |

- **Mark 1 (80% found):** met on 3 of 8 floors. F-009 finds every door its walls allow; its ceiling is 75%.
- **Mark 2 (80% of printed widths):** failed on all 6 floors with a schedule. It is worse than it looks: only 2 of the 5 widths were read off a schedule. The other 3 were measured on the plan, with a question, and the scorer's rule counts them because the door has a tag.
- **Mark 3: met.** No false door, wrong size or wrong tag without a flag. Two places on F-005 are no counted door, both with questions; by eye they are the two ends of one wide sliding door. One width on F-012 is wrong, measured and flagged.
- **Every sure door looked at on its sheet:** 8 different doors, all right in place, wall, kind, tag and hole. But 6 of the 8 hold only the hole though the schedule prints the leaf too, and no question says so.
- 16 AI calls, 15 minutes of running (0.5 to 1.7 a reading), none refused. No door was missed for a wrong answer of the AI.

**Why doors were missed** (62 / 54), one cause each, by eye on the sheet:

| Cause | Over the ceiling: no wall or room to stand in | Under it: the finder's own |
|---|---|---|
| **the swing is drawn dashed**, so its pieces do not touch and no curve is seen; a label or frame lines hide the break | 5 / 5 | **34 / 30** |
| a sliding or pocket door: no swing, and the wall's faces or the panel are drawn through | 1 / 1 | 8 / 8 |
| the wall at the door is not held | 3 / 3 | 1 / 1 |
| a room beside it is not held as counted | 9 / 5 | - |
| a door drawn shut, no swing | - | 1 / 1 |
| **All** | **18 / 14** | **44 / 40** |

**Why no printed width was read** (103 / 103 of 105). The first cause that stops it; many doors have two:

| Cause | Doors | Of these, also with no place |
|---|---|---|
| F-008: its row is on a later page; the reader opens the first page of a schedule only (they have 3 and 4) | 50 / 50 | 19 / 18 |
| F-011: the leaf's heading holds no word we take for a leaf | 21 / 21 | 15 / 12 |
| F-005: the size's heading has words we do not know; and the tags stand on two lines, which are not joined | 11 / 11 | 9 / 9 |
| F-012: the plan prints no tag at the door | 7 / 7 | - |
| F-012: a heading word we do not know | 1 / 1 | - |
| F-008: no place for the door | 6 / 6 | 6 / 6 |
| F-008: two tags as near, or the row's own size not readable | 7 / 7 | - |

**The biggest cause is the dashed swing.** A finder that joins the dashes of one circle would win at most 34 / 30 doors: found 105 / 109 of 133 (79% / 82%), and five floors at 80% or more in place of three. It would not lift the widths: at most 6 more, all on F-008. That needs the schedule read to its last page (31 / 32 doors have
nothing else known in their way, up to 50 with the dashes; [done since](#result-of-the-schedule-reader): 28 / 29 won), then heading words for three jobs. These are upper limits, counted and not tried. Nothing was changed after the result was seen (P296, P297, P298).

What this says of the first run: B-004 and F-007 draw their swings as whole lines, and each of their schedule sheets is one page. The finder was right for those two offices and had met no other.

<a id="result-of-the-schedule-reader"></a>
### Result of the schedule read whole, every cell accounted for, on all 13 known floors (W1.258 and W1.259, 27 Dec 2026)

[The rule](bim-reader-job.md#inside-doors). The 26 saved readings run again with their saved AI answers: no AI call, the same places and the same doors. **Not blind:** these schedules were seen. From here on mark 2 counts only widths **read off a schedule**; a width measured on the plan is counted apart. Reading 1 / 2:

| Step, each on top of the one above | Five floors built on (118 doors, 111 widths): sure | widths read, within 10% | Eight floors of five more jobs (133 doors, 105 widths): sure | widths read, within 10% |
|---|---|---|---|---|
| before | 92 / 91 | 100 / 100 (90%) | 6 / 8 | 2 / 2 (2%) |
| a size not understood is a question (W1.258) | 92 / 91 | 100 / 100 | 0 / 0 | 2 / 2 |
| every page, two-line tags, plain heading words (W1.258) | 92 / 91 | 100 / 100 | 0 / 0 | 22 / 23 (21% / 22%) |
| **every cell accounted for (W1.259)** | **8 / 8 (7%)** | 100 / 100 | 0 / 0 | 22 / 23 |
| half millimetres read (W1.259) | 8 / 8 | **100 / 100 (90%)** | 0 / 0 | **30 / 31 (29% / 30%)** |

- Found doors do not move: 104 / 103 and 71 / 79. No wrong size, wrong tag or false door without a flag at any step.
- Widths measured on the plan, apart: 6 / 6 on the five floors, 3 / 3 of them within 10%; on the eight 48 / 49 before, 16 / 17 within 10%, and 20 / 20 now, 5 / 5 within 10%.
- **Mark 2 is still failed on the eight floors.** Read off a schedule: F-008 ground 15 / 15 of 25, F-008 first 14 / 15 of 40, F-012 ground 1 / 1 of 8, F-005 and F-011 none of 11 and 21. All are questions.

**What the rule costs, and which column did it.** All 84 / 83 doors that stopped being sure are B-004's; F-007 keeps its 8. Their sizes are held as before, now as questions. A door has more than one such column:

| Job | Columns with a number we do not read | Doors held by it |
|---|---|---|
| B-004 | the door's type; the specification clause; the gap under the leaf; the finish; the ironmongery set: all five on every door | 91 / 91, of which 84 / 83 were sure |
| B-004 | the sound rating | 14 / 14, all were sure |
| F-008 | the leaf's size, still to follow; a sentence on hinges with their places in mm | 29 / 30 |
| F-008 | the fire rating, with letters after it that we do not know | 12 / 12 |
| F-008 | a wall's thickness over 300 mm | 1 / 1 |
| F-011 | the door's width and height, under headings that do not say leaf | 6 / 9 |
| F-005 | the size's heading with words of its own; the drawing's number | 2 / 2 |
| F-012 | the size, whose is not said; the material; the fire rating's heading | 1 / 1 |
| F-012 | the hole, said in words | 1 / 1 |

- **To win B-004's 84 / 83 back, all five columns must be taught;** four of the five win none. 14 of the doors need the sound rating too.
- For 8 / 11 found doors of F-008 the leaf's size and the hinge sentence are the only doubts.

**Why a printed width is not read off the schedule** (75 / 74 of 105), the first cause:

| Cause | Doors |
|---|---|
| no place held for the door (mostly dashed swings, P296) | 49 / 45 |
| two tags as near to one door, or one to two (F-008) | 11 / 11 |
| the plan prints no tag at the door (F-012) | 7 / 7 |
| the leaf's heading does not say leaf (F-011) | 6 / 9 |
| the size's heading has words of its own (F-005) | 2 / 2 |

<a id="result-of-the-dashed-swings"></a>
### Result of the dashed swings (W1.260, 27 Dec 2026)

[The rule](bim-reader-job.md#inside-doors): dashes on one circle with even gaps are joined, then the tests of a whole curve. All 13 known floors, two saved readings. The saved answers of the AI stand; it was asked, with the same prompt, only about places that are new or changed. **Not blind:** these floors were seen. Reading 1 / 2:

| | Five floors built on, before | now | Eight floors of five more jobs, before | now |
|---|---|---|---|---|
| **Found, in the right wall** | 104 / 103 of 118 | same | 71 / 79 of 133 (53% / 59%) | **102 / 106 (77% / 80%)** |
| Most that could be (a wall held between the right rooms) | | | 115 / 119 | 115 / 119 |
| Sure | 8 / 8 | same | 0 / 0 | 0 / 0 |
| **Widths read off a schedule, within 10%** | 100 / 100 of 111 | same | 30 / 31 of 105 (29% / 30%) | **61 / 61 (58%)** |
| Widths measured on the plan, within 10% | 3 / 3 of 6 / 6 | same | 5 / 5 of 20 / 20 | 10 / 10 of 19 / 19 |
| Wrong size or wrong tag, flagged or not | 0 / 0 | same | 0 / 0 | 0 / 0 |
| Places the AI is asked about | 117 / 116 | same | 111 / 119 | 141 / 146 |
| of these, at no counted door | 6 / 5 | same | 16 / 20 | 18 / 23 |
| False doors held, all with a question | 1 / 0 | same | 2 / 2 | 3 / 3 |
| Refused by the BIM model validator, over another door | 0 / 0 | same | 15 / 15 | 5 / 5 |

By floor:

| Floor | Doors | Found before | **Found now** | Widths read off a schedule, now |
|---|---|---|---|---|
| F-005 ground | 12 | 2 / 2 | 5 / 5 (42%) | 0 / 0 of 11 |
| F-008 ground | 25 | 21 / 21 | **25 / 25 (100%)** | 23 / 23 of 25 |
| F-008 first | 40 | 14 / 19 | 30 / 34 (75% / 85%) | 37 / 37 of 40 |
| F-009 ground | 16 | 12 / 12 | 12 / 12 (75%, its ceiling) | no schedule |
| F-011 ground | 12 | 2 / 5 | 9 / 9 (75%) | 0 / 0 of 12 |
| F-011 first | 9 | 3 / 3 | 4 / 4 (44%) | 0 / 0 of 9 |
| F-012 ground | 10 | 9 / 9 | 9 / 9 (90%) | 1 / 1 of 8 |
| F-012 first | 9 | 8 / 8 | 8 / 8 (89%) | no schedule |

- **The dashes are nearly all won:** 31 / 27 of the 34 / 30 doors missed for them. The mark of 80% over all eight floors is just missed: 76.7% and 79.7%.
- **No false curve is held as a door.** The one new false door is a real door held twice, in the two walls that stand face to face there, with a question on it. New places at no counted door are mostly outside doors drawn dashed: code leaves out 6 / 6 more of them by itself, and the AI was asked about 2 / 3 more.
- **Two rounds.** The first gave the numbers above. The second changed one thing: a single long dash was also read as a curve of its own, so one door was offered two or three times (F-012, and there before this work). Found and widths off a schedule did not move; refused adds fell from 18 / 18 to 5 / 5. The rule was then made shorter and given more drawn cases, with the same numbers.
- **16 AI calls,** 12 and then 4, for 165 and 10 places. The floors built on needed none.

Why the doors still missed are missed (31 / 27), and why a printed width is not read (44 / 44 of 105):

| Missed door | Doors | | Width not read | Doors |
|---|---|---|---|---|
| a room beside it is not held as counted | 14 / 10 | | no place held for the door | 13 / 13 |
| a sliding or pocket door (P298) | 9 / 9 | | the leaf's heading does not say leaf (F-011, P297) | 12 / 12 |
| the wall at the door is not held | 4 / 4 | | the size's heading has words of its own (F-005, P297) | 7 / 7 |
| the curve is found, and goes to another wall or to none (P299) | 3 / 3 | | the plan prints no tag at the door (F-012) | 7 / 7 |
| drawn shut, no swing (P292) | 1 / 1 | | two tags as near (F-008, F-011) | 5 / 5 |

<a id="result-of-the-second-fresh-run"></a>
### Result of the second fresh run, rooms and inside doors together, on six unread floors (W1.264, 27 Dec 2026)

**The marks are not met.** Two areas are wrong with no flag, both on F-009, the same two in both readings. No door is wrong with no flag.
**No job here is wholly new to the reader, except F-002, and F-002 gave nothing:** its plan is a picture. The other four floors have a sister floor scored before, which is a softer test. Doors were built on F-007 and B-004.

Code as merged at `3ff9694`; marks, rules and hashes [written and pushed first](../../requirements/briefs/W1.264.md); nothing changed after. The count is W1.234's of 26 Dec: an AI count, not a human one, made blind. Reading 1 / 2:

| | Mark | **All six floors** | The four floors with lines |
|---|---|---|---|
| Rooms counted | | 98 | 81 |
| Rooms found | - | 61 / 64 (62% / 65%) | 61 / 64 (75% / 79%) |
| **Rooms sure** | 80% | **47 / 49 (48% / 50%)** | 47 / 49 (58% / 60%) |
| **Wrong area with no flag** | 0 | **2 / 2** | 2 / 2 |
| Doors counted | | 93 | 76 |
| **Doors found, in the right wall** | 80% | **62 / 59 (67% / 63%)** | 62 / 59 (82% / 78%) |
| Doors sure | - | 10 / 10 | 10 / 10 |
| **Printed widths within 10%, read off a schedule** | 80% | **47 / 47 of 59 (79.7%)** | the same |
| Doors, sizes and tags wrong with no flag | 0 | **0 / 0: met** | 0 / 0 |

| Floor | Rooms | Found | Sure | Doors | Found | Sure | Widths off a schedule |
|---|---|---|---|---|---|---|---|
| F-002 ground (new job, a picture) | 8 | 0 / 0 | 0 / 0 | 9 | 0 / 0 | 0 / 0 | no schedule |
| F-002 first (new job, a picture) | 9 | 0 / 0 | 0 / 0 | 8 | 0 / 0 | 0 / 0 | no schedule |
| F-009 first | 17 | 15 / 15 | 9 / 9 | 17 | 13 / 13 | 0 / 0 | no schedule |
| F-005 first | 11 | 9 / 9 | 4 / 4 | 10 | 2 / 2 | 0 / 0 | 0 / 0 of 10; 6 / 6 of 8 measured on the plan fit |
| F-007 first (doors built on this job) | 11 | 11 / 11 | 11 / 11 | 10 | 10 / 10 | 10 / 10 | 10 / 10 of 10 |
| B-004 fourth (doors built on this job) | 42 | 26 / 29 | 23 / 25 | 39 | 37 / 34 | 0 / 0 | 37 / 37 of 39 |

- **By group.** On the two jobs doors were built on: 47 / 44 of 49 doors, 47 / 47 of 49 widths. On the other two with lines: **15 / 15 of 27 doors (56%), and 0 of 10 widths.** So nearly all that is good about doors here is on jobs we built on.
- **B-004's fourth floor** stood by the rule: 46% of its drawn line length lies on the third floor's lines, 10% on the fifth's.
- Sure in both readings: 44 rooms; in either: 52. All 23 / 25 sure rooms with a printed area are within 5% of it, which proves little: one that does not fit is not called sure.
- The outside ring closes on one floor, F-005, in both readings.

**The two areas wrong with no flag,** seen on the drawing; the count is right in both:

| What | Why nobody was told |
|---|---|
| An en-suite holds the WC in it, behind a thin screen with a door | No wall is held there and the finder of glass screens saw no line to ask about. The WC has no name on the sheet, so one name stands in one closed space. The sheet's own length runs through both, so its author may count them as one; the frozen count parts them, and the count decides |
| A store holds the stair above it | Between them the sheet draws only a stair's break line, no wall. The stair has a door of its own and no name |

**Seen by eye beside the scores,** none over the 10% mark: the sure outline of one F-007 bedroom stops at the wall line and leaves out its bay window, about 6% of the room, with no flag. The other sure rooms are right by eye. All 10 sure doors have the right tag, leaf and hole.

**Why a room is not sure,** the 34 / 32 on floors with lines (F-002's 17 / 17 are the picture page):

| Cause | Reading 1 / 2 | Where |
|---|---|---|
| An outside wall made of several layers is held by one of them, or read wrong, so rooms run into each other through its thickness | **11 / 12** | B-004. **One wall, 28.7 m long and held 157 mm thick, costs 10 / 9 rooms** |
| A line of our own across a room where nothing parts it (P280) | 6 / 9 | F-009 2 / 2 (one is a landing whose edge to a void is really open), F-005 3 / 3, B-004 1 / 4 |
| A curved wall, which nothing can hold | 6 / 6 | F-009 4, F-005 2 |
| A gap said to be closed, or a wall not held, between two rooms (P279) | 8 / 2 | B-004 6 / 0, F-005 2 / 2: all asked about |
| Merged with no flag, above | 2 / 2 | F-009 |
| A cupboard 9% off its printed area | 1 / 1 | B-004 |

**Why a door is not found,** the 31 / 34:

| Cause | Reading 1 / 2 |
|---|---|
| The page is a picture: F-002 | 17 / 17 |
| Found at its place, but a room beside it is split or merged, so the wall is not between its two rooms | 9 / 12 |
| The wall there is not held | 2 / 2 |
| No swing drawn: doors of risers, drawn shut (P292) | 2 / 2 |
| Held as an opening with no door; its tag is asked about | 1 / 1 |

- **Rooms are what holds doors back.** On floors with lines, 71 / 71 of 76 doors (93%) are held at the right place. All but five of the misses come from the room beside the door.
- **The 12 / 12 widths not read:** F-005's ten wait on a heading for size that is not understood, as on its ground floor; B-004's two are the doors with no swing.
- **F-002.** Its page is 81 pictures side by side, with only sizes and notes as lines. Code held 4 walls on the ground floor in the one reading made, 13 / 13 on the first, and no room; it asked. One reading of the ground floor was not made: the second look was refused twice. This is the gap for picture pages (P219): the route promises them, and the pixel finder made for them (W1.174) is not joined to this reading.
- **Cost:** 33 / 34 AI calls for six floors, 26 / 25 minutes of AI. Width lists: 3 calls.

**Floors left that no run has read,** from file facts only, no plan opened for this:

| Job of the work set | Floors left | Pages |
|---|---|---|
| F-013, rooms and doors never scored | ground, first, attic | lines, 260,000 to 513,000 a page, no picture and **no readable word**: names and sizes are drawn as strokes, so code would find no name |
| B-002, one floor used to build on | two, each another building | lines and words; one has pictures under part of it |
| F-002 | second | the same picture page |
| F-005, F-008, F-009, F-011, F-012 | the second or attic floor of each | sister floors |
| B-004 | second and third | sister floors |

**So no wholly new job with lines and words is left in the work set.** A true blind test of rooms and doors needs a new job.

<a id="result-of-a-second-space"></a>
### Result of the signs of a second space (W1.265, 27 Dec 2026)

**No area is wrong with no flag any more on the floors read so far. The cost is one sure room in each reading.** [What the signs are](bim-reader-job.md#second-space). All 19 floors are known floors, the six of W1.264 now too: **nothing here is blind**, and a rule made after seeing two cases will catch those two.

The 37 saved readings built again by code, no AI call. Reading 1 / 2; F-002 ground has one reading only:

| | Rooms | Sure, before | Sure, after | Wrong with no flag, before | **After** |
|---|---|---|---|---|---|
| the 13 door floors | 257 | 202 / 200 | 201 / 199 | 1 / 1 | **0 / 0** |
| the six floors of W1.264 | 98 | 47 / 49 | 47 / 49 | 2 / 2 | **0 / 0** |
| all | 355 | 249 / 249 | 248 / 248 | 3 / 3 | **0 / 0** |

| Room no longer sure, both readings | Sign | Right to ask? |
|---|---|---|
| F-009 first: the en-suite with a WC in it | a door in a thin wall | yes, one of the two cases |
| F-009 first: the store with the stair in it | a flight | yes, the other |
| F-012 ground: a room with a cupboard in it | a door in a thin wall | yes, the one silent case of the older floors. No rule was made for it. Its printed area fits the two together, so the area may be meant so; the count parts them |
| F-011 first: an en-suite with two framed cubicles, a WC and a shower | two doors in one thin wall | **the cost:** the count holds it as one room, and its area was right |

- **A held door with the same space on both sides,** looked at first, catches none of the three: at each, no wall is held. It fires on no room that was sure under one name. It is kept, tested on drawn cases.
- **Doors:** all 37 readings the same, door by door: places, tags, sizes and doubts. No wall and no outline moved.
- **The first version cost 2 / 3 rooms.** It also asked about B-004's hallway on two floors, where a door that has its held wall was taken for one in a thin line beside it. A door that has its wall now keeps it; drawn case added.
- **The bay window** of F-007's first floor is not asked about. The wall is held right across the bay, as one of its layers (P300), and other lines cross the opening there, so "nothing is drawn where the wall should be" does not tell a bay from a window. Parked (P303).

<a id="result-of-layered-walls"></a>
### Result of one wall of several layers (W1.266, 27 Dec 2026)

**7 more rooms are sure in each reading, all on one floor of one job, B-004's fourth, and it is not blind. No room changes on any other job, so for rooms the rule is not proved on a second job.** [What the rule is](bim-reader-job.md#one-wall-of-layers). All 19 floors are known floors: **nothing here is blind.**

The 37 saved readings built again by code; the AI was asked only about gaps and spaces that are new or changed. Reading 1 / 2; F-002 ground has one reading only:

| | Rooms | Found, before | **Found, after** | Sure, before | **Sure, after** | Wrong with no flag, before and after |
|---|---|---|---|---|---|---|
| B-004, fourth floor | 42 | 26 / 29 | **34 / 38** | 23 / 25 | **30 / 32** | 0 / 0 |
| B-004, the four other floors | 111 | 108 / 108 | 108 / 108 | 97 / 96 | 97 / 96 | 0 / 0 |
| every other job | 194 / 202 | 174 / 176 | 174 / 176 | 128 / 127 | 128 / 127 | 0 / 0 |
| all | 347 / 355 | 308 / 313 | **316 / 322** | 248 / 248 | **255 / 255** | 0 / 0 |

| Where | What changed | Shows |
|---|---|---|
| B-004 fourth, both readings | the wall 28.7 m long, held 157 mm thick, is held by its three layers, 569 mm; the space of 122 m2 with 9 or 10 names in it is parted into its rooms | the case the rule was made for |
| F-007 first, both readings | a wall held by one layer, 127 mm, is held 326 mm, as the AI traced that floor's other outside walls; the outside walls now close, and two open wall ends are gone. No area changes | the walls are better on a second job; its rooms were sure already |
| F-007 ground, reading 1 | two short pieces, 1.2 m together, held whole at 326 mm; another outside wall ends 0.1 m shorter. No area changes | the same |
| the other 32 readings | no wall changes | the AI had traced the whole walls, or the layers are asked about |

- **Doors:** places, sizes and tags are the same. One fewer counts as found, on B-004's fourth floor in reading 1: the count wants the door's wall between the door's two rooms. One of them was part of the space of 122 m2, which touched the wall; it is now a room of its own, and a scrap of 0.6 m2 stands between it and the door. Sure 18 / 18, sizes right 208 / 208, wrong with no flag 0 / 0, before and after.
- **Signs of a second space** (W1.265): the same 6 / 6, in the same rooms. None fires because a wall changed.
- **One fault found by looking, and mended.** The first version joined four strips on B-004's fourth floor that lie half on each other: pieces of one wall that leans a little, read several times. The joined wall was then moved about 100 mm on to the AI's trace beside it, and one sure room was lost. Such strips are now a question, and no joined wall is moved by more than a drawn line. Drawn cases added.
- **A second fault, found in review and mended.** Pieces of the longest layer were not counted together, so a wall cut by a window could be joined on one side of it only, with nothing said. Pieces of every layer are now counted together, one unbroken stretch at a time. No score changed.
- **A third fault, found in the second review and mended in W1.267.** While a joined wall was settled, no trace of the AI's gave way to another, anywhere on the floor: a thin trace could stay where a later one had the whole wall. The floor now settles first, as if it had no layers, and only the joined walls after it. Drawn case, both orders. All 37 readings built again, each column added up by code: no wall, no room, no door and no score changed. At one corner of F-007's ground floor the joined wall now stops at the trace, not the trace at it; both are then run to the same corner.
- **Questions:** 376 / 369 to 374 / 369 in all. B-004's basement has 4 / 4 more for no gain: its strips run only part of the way beside each other, lie on each other, or make too thick a wall.
- **The bay window** of F-007's first floor is still not asked about (P303): its wall is now held whole, right across the bay.
- **AI calls** in the final readings: 4 for gaps and spaces, none for doors.

## Result of the walls, measured (W1.268)
<a id="result-of-the-walls"></a>

27 Dec 2026. Measuring only, the reader unchanged. [Brief](../../requirements/briefs/W1.268.md): the rule of measuring and the marks were fixed before any count. The 37 saved readings; two readings of each floor, shown as first / second. **None of this is blind for the reader:** every floor was known. Thirteen were worked on; the six of W1.264 (four here, marked *) were read fresh once, and the code changed after it.

**Truth.** Centre line length in metres, doors and windows in. `C`: from our calibrated take-offs, by printed dimensions or scaled round the building. `A`: a blind **AI count, not a human one**; every inside figure is one. Counted twice in separate sessions, frozen before our figures were worked out: at most 1% apart outside and 3% inside. Both are the same AI, so a mistake it makes twice does not show. On the six floors with a calibrated outside length the count is within 0.5%, but for F-011's ground floor: 3.7% short of the printed dimensions, which win.

| Floor | Outside: truth | Ours | Off | Found | Ring closes | Inside: count | Ours | Off | Found |
|---|---|---|---|---|---|---|---|---|---|
| F-005 ground | 83.5 C | 82.6 / 82.6 | -1.1% / -1.1% | 100% / 100% | no / no | 74.7 | 71.3 / 70.9 | -4.6% / -5.1% | 95% / 95% |
| F-005 first * | 64.7 C | 64.5 / 64.5 | -0.3% / -0.3% | 100% / 100% | yes / yes | 77.7 | 71.4 / 68.7 | -8.1% / **-12%** | 93% / 89% |
| F-007 ground | 49.4 C | 48.9 / 48.4 | -1.0% / -2.1% | 94% / 94% | no / no | 39.4 | 40.7 / 41.0 | +3.2% / +3.9% | 100% / 100% |
| F-007 first * | 46.9 A | 45.5 / 45.5 | -3.1% / -3.1% | 91% / 91% | yes / yes | 46.1 | 45.7 / 45.7 | -0.8% / -0.9% | 100% / 100% |
| F-008 ground | 104.6 A | 108.4 / 105.9 | +3.7% / +1.3% | 100% / 97% | no / no | 122.4 | 123.3 / 123.4 | +0.7% / +0.8% | 100% / 100% |
| F-008 first | 104.7 A | 101.4 / 103.1 | -3.1% / -1.5% | 99% / 99% | no / no | 184.7 | 183.4 / 184.2 | -0.7% / -0.3% | 100% / 100% |
| F-009 ground | 103.4 A | 98.2 / 98.7 | -5.0% / -4.5% | 96% / 94% | no / no | 99.0 | 95.4 / 94.8 | -3.7% / -4.3% | 95% / 95% |
| F-009 first * | 75.9 A | 74.7 / 74.7 | -1.6% / -1.6% | 97% / 97% | no / no | 121.9 | 110.7 / 110.7 | -9.2% / -9.2% | 91% / 91% |
| F-011 ground | 85.7 C | 85.1 / 89.4 | -0.6% / +4.4% | 96% / 100% | no / no | 57.2 | 56.4 / 59.9 | -1.4% / +4.8% | 100% / 100% |
| F-011 first | 56.9 A | 63.3 / 63.3 | **+11%** / **+11%** | 100% / 100% | no / no | 60.9 | 61.8 / 61.8 | +1.4% / +1.4% | 100% / 100% |
| F-012 ground | 80.2 C | 80.1 / 80.1 | -0.1% / -0.1% | 100% / 100% | yes / yes | 62.9 | 62.3 / 62.3 | -0.8% / -0.8% | 100% / 100% |
| F-012 first | 62.7 C | 62.6 / 62.6 | -0.2% / -0.2% | 100% / 100% | no / yes | 53.4 | 53.9 / 55.0 | +1.0% / +3.1% | 99% / 100% |
| B-004 basement | 107.1 A | 132.2 / 363.3 | **+23%** / **+239%** | 82% / 88% | no / no | 140.7 | 143.2 / 143.6 | +1.7% / +2.0% | 97% / 97% |
| B-004 ground | 110.8 A | 116.8 / 116.3 | +5.4% / +5.0% | 99% / 99% | no / no | 199.7 | 199.1 / 197.9 | -0.3% / -0.9% | 100% / 100% |
| B-004 first | 109.5 A | 109.6 / 109.5 | +0.1% / -0.0% | 100% / 97% | no / no | 198.0 | 197.1 / 200.0 | -0.5% / +1.0% | 98% / 98% |
| B-004 fourth * | 109.9 A | 109.6 / 109.3 | -0.2% / -0.5% | 98% / 97% | no / no | 217.3 | 202.9 / 202.0 | -6.6% / -7.0% | 95% / 95% |
| B-004 fifth | 86.1 A | 107.0 / 106.9 | **+24%** / **+24%** | 96% / 98% | no / no | 117.7 | 119.3 / 122.3 | +1.4% / +4.0% | 100% / 100% |

"Found": counted wall with a held wall of the same kind beside it, within 0.3 m.

| Mark | First firm, 12 floors | Second firm (B-004), 5 floors |
|---|---|---|
| 1. Outside length within 10% | 11 / 11 | 3 / 3 |
| 2. Inside length within 10% | 12 / 11 | 5 / 5 |
| 3. Outside ring closes | **3 / 4** | **0 / 0** |
| Outside bands: 10%, 25%, 50%, over | 11, 1, 0, 0 / 11, 1, 0, 0 | 3, 2, 0, 0 / 3, 1, 0, 1 |
| Inside bands: 10%, 25%, 50%, over | 12, 0, 0, 0 / 11, 1, 0, 0 | 5, 0, 0, 0 / 5, 0, 0, 0 |
| Outside found, by length | 98% / 98% | 95% / 96% |
| Inside found, by length | 97% / 97% | 98% / 98% |

| Job | Outside, off | Inside, off |
|---|---|---|
| F-005 | -0.7% / -0.7% | -6.4% / -8.4% |
| F-007 | -2.0% / -2.6% | +1.0% / +1.3% |
| F-008 | +0.3% / -0.1% | -0.2% / +0.2% |
| F-009 | -3.6% / -3.3% | -6.7% / -7.0% |
| F-011 | +4.1% / +7.2% | +0.0% / +3.1% |
| F-012 | -0.1% / -0.1% | +0.0% / +1.0% |
| B-004 | +9.9% / **+54%** | -1.3% / -0.9% |

A job's figure can hide a bad floor: read it with the table above.

**Not scored.** F-002 (two floors, three readings): a picture, not readable. F-013: its drawings have no text the reader can use, so rooms and walls were never run by this reader. B-002: one floor was used to build the rooms step on (W1.232) and not read again since, so it is not among the saved readings, and no new reading was made. **No area is scored:** no wall has a height with a source.

**What it says**
- **Lengths are good, the outside line is not finished.** Walls are where they should be, but the ring closes on 3 / 4 of 17 floors, so on the others the outside line has a hole or a wall too many, and is asked about.
- **A closed ring can still be wrong.** F-007's first floor closes, straight across its bay and its chimney (P303).
- **One held wall is 220 m long.** In the second reading of B-004's basement a strip that runs off the sheet is held as an outside wall. No check refused it; only the open ring is asked about (P307). Without it that floor is 34% over.

**Held, but not a wall of the count** (metres, first / second reading)

| | First firm | B-004 |
|---|---|---|
| Outside | 22.8 / 23.2: about half are low walls outside the building | 77.5 / 298.4: basement 40.4 / 260.3 (the wall held in slices, and the 220 m one); fifth floor 24.1 / 21.6, mostly walls round an outside area; ground 9.0 / 9.0 |
| Inside | 3.9 / 5.2 | 19.2 / 23.5: mostly linings and boxings |

No glass screen and no furniture was found held as a wall.

**Misses by cause, by length lost** (90.9 / 89.2 m on 17 floors)

| Cause | Metres | Where |
|---|---|---|
| Curved inside walls: the AI traces them in short straight pieces, none is held (P302) | 21.9 / 21.9 | F-009, F-005 |
| A solid wall about 0.7 m thick, held as thin strips along its sides | 19.2 / 12.4 | B-004 basement |
| Short steps under 2 m in the outside line: chimneys, bays, piers | 16.9 / 18.5 | F-009, F-007; on F-009's ground floor part of it may be the count going round piers |
| Whole inside walls, mostly under 1 m, by the shafts and stores | 13.4 / 15.3 | B-004 fourth 7.8 / 7.8; F-005 first |
| Part of an inside wall | 10.2 / 11.3 | B-004 |
| Other outside lengths | 9.3 / 9.9 | B-004, F-008, F-011 |

By what the reader had there: nothing at all 53.8 / 54.3 m; traced or found but not held 29.5 / 29.7; called no wall by the AI 5.2 / 2.7; held as the other kind 2.4 / 2.5.
**Few misses are asked about at their place:** 17.0 / 12.4 m have an open wall end with a question within 1 m; on the first firm's inside walls, none. The rooms beside a curved wall are marked not sure.

**How far to trust it.** One floor turns on its truth: F-011's first is +11% on the count and +9% on the calibrated figure whose line is not said. **The scorer was mended after the first scores were seen**: it took half a thickness off at each corner where two held walls stop at each other's centre line, about 3% of the outside. Mended by the brief's rule, with drawn cases; it made most floors closer and moved F-011's first floor over the mark (outside marks 12 / 12 before, 11 / 11 after, first firm). Inside figures did not move. F-009's inside lengths have a calibrated check: ground 110.8 against 99.0 counted (low confidence, other rules), first 121.0 against 121.9.

Scorer and count: `proto/w1268/`; tests: `tests/test_score_walls.py`.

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

And in the private NRM copy: what section 20 deducts, and its height bands.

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
| `bim/bimmodel/leaf.py`; `LeafSize`, `leaf_size`, `opening_status_unanswered`, `inside_doors_by_size` | inside doors (W1.254); tests in `tests/test_bim_doors.py` |

Planned, not built:

| Planned | What |
|---|---|
| `bim/bimmodel/elements.py`, `bimmodel.py`, `rules.py` | `add_lining` and its checks |
| `bim/bimmodel/quantities.py` | net areas by type, linings, wall finish and skirting |
| `bim/reader/labels.py` | step 6: the closed sets above; one thickness range shared with the BIM model, not its own copy |

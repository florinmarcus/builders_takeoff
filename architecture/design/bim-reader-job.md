# Drawing reader, a whole job: outside walls on every storey, parts, heights, openings (W1.222)

**What this page is for:** the design for reading one job's drawings (every floor plan, elevation, section and
schedule) into the BIM model: the outside walls of every storey, the parts of the building, the heights and the
openings. **Designed, not built, but for fifteen pieces: the level finders
of step 5** ([as built](reader-heights.md#level-finders-as-built-w1230), W1.230) and, in step 3, **a wall's faces measured on one drawn line each**
([as built](reader-walls.md#faces-on-one-drawn-line), W1.239), **a curved wall as short straight ones** ([as built](reader-walls.md#curved-walls), W1.336), **found pieces and traces settled into one set**
([as built](reader-walls.md#pieces-and-traces-settled), W1.237), **an outside wall found in several layers made one** ([as built](reader-walls.md#one-wall-of-layers), W1.266), **a wall's end run on over a slit** ([as built](reader-walls.md#ends-run-on), W1.246), **outside walls run to
their corners** ([as built](reader-walls.md#outside-corners), W1.247), **the ring shut** ([as built](reader-walls.md#the-ring-shut), W1.331), **how far an open line goes** ([as built](reader-rooms.md#open-lines), W1.244, W1.245, W1.336), **the two looks of the AI** ([as built](reader-walls.md#two-looks), W1.242, prototype)
**a gap said closed that is not, asked about** ([as built](reader-walls.md#gaps-left-open), W1.250), **a sign of a second space in a room, asked about** ([as built](reader-rooms.md#second-space), W1.265), **thin glass screens as edges** ([as built](reader-rooms.md#glass-screens), W1.249)
**the room names, areas and sizes a sheet prints** ([as built](reader-rooms.md#room-names), W1.240), **inside doors** ([as built](reader-doors.md#inside-doors), W1.254, prototype step), **windows and outside doors** ([as built](reader-windows.md#outside-openings), W1.318, prototype step) and **roofs** ([as built](reader-heights.md#roofs), W1.330, prototype step). **Stairs and their openings** ([as built](reader-rooms.md#stairs), W1.326) are built too, but failed on new houses (W1.340) and were mended on them (W1.345): do not join them to a reading before a new blind test. It is written from what the outside-wall prototype proved on
5 work jobs (W1.206 to W1.217), and it fits the designed flow, not the prototype's shortcuts. Two red teams read the
first version; their fixes are in.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → **this page**.
> Code: `bim/reader/job/` (the level finders, `faces.py`, `curved.py`, `boxed.py`, `hatched.py`, `meets.py`, `layers.py`, `settle.py`, `ends.py`, `corners.py`, `ring.py`, `open_lines.py`, `screens.py`, `second_space.py`, `room_names.py`, `stairs.py` and `stair_*.py`, for inside doors `doors.py`, `door_*.py` and `sheet_fit.py`, for windows and outside doors `openings.py` and `opening_*.py`, and for roofs `roof_*.py` and `pitches.py` only; the rest is planned there). The one-sheet flow this page builds on:
> [finders and the resolver](bim-reader.md#design-for-variation-finders-and-the-resolver-w1170),
> [the drawing expert labels every candidate](bim-reader.md#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie).
> What it answers: [where the prototype stands against the design](bim-reader.md#where-the-outside-wall-prototype-w1206-to-w1220-stands-against-this-design).
> Where the adds land: [bim model](bim-model.md).

Three rules hold in every step. They are the route's rules ([bim.md](bim.md#variation-stage-by-stage)), said again
because the prototype broke the first one.

1. **Code finds, the AI labels, code measures.** Code proposes candidates, each with an id. The drawing expert (the
   AI) answers per id from a closed set. It never returns a position, a length, a level, a size or a count: no digit
   anywhere in its answer outside an id. Where the AI traced points (the prototype's walls) two runs differed by up
   to 8 to 10%; where it only chose, under 1%. This is the design; what runs today for rooms departs from it (below).
2. **One flow, two ways in.** Every finder runs on every page: the vector finders read lines, the pixel finder reads
   pictures. There is no fork ([vector pages and picture pages](bim-reader.md#vector-pages-and-picture-pages-scans-image-pdfs-one-flow)).
3. **Every number has a basis, and the reader never guesses one.** A number is printed (`dimensioned`, `schedule`),
   measured by code off the drawing at its scale (`scaled`), worked out by code from other numbers (`calculated`),
   or `missing` with a question ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)).
   A number is never borrowed from another part of the building. The reader sets `assumed` only on
   what code worked out and marks with a question: the faces of a wall nobody drew ([a wall no finder
   offers](reader-walls.md#a-wall-no-finder-offers), not built); the outline of a room with a side code drew across a gap, one that rests on an
   [open line](reader-rooms.md#open-lines) or was made one space where such a line stood, a gap left open or a glass screen with no name on one side, or one the printed area disagrees with; a printed door size under a doubt, and a door's foot on the floor
   ([inside doors](reader-doors.md#inside-doors)). It never sets `size_judged` or
   `thickness_judged`: those flags mark a number the AI judged, and here the AI judges none.

<a id="known-exception"></a>
**What runs today: a known exception to principle 3, waiting for Florin.** The rough rooms reading (`proto/w1232/`) also asks the AI
for positions. No finder gives every wall, so the AI traces the walls and piers no strip gives whole, in rough sheet units
([prompt](../../bim/reader/floor/prompts/trace_walls.v2.md)). Code then looks for the drawn lines near each trace and measures those.

| Of a trace | Where the number comes from |
|---|---|
| a wall's two faces, so its thickness | drawn lines or [arcs](reader-walls.md#curved-walls), one kind or one of each ([curved on one face](reader-walls.md#walls-curved-on-one-face)); where no line is drawn, [the straight edge of its hatch](reader-walls.md#walls-with-a-hatch-and-no-line-behind-it), assumed and asked about; with none of these the wall is `not measured` and not offered |
| a wall's end | a line drawn across there, or the face of the wall it meets, or the corner [a slanted neighbour](reader-walls.md#slanted-walls-meet) shares with it; with neither, **the AI's own end is kept**, and the wall's source says "as traced" |
| a pier's side | the nearest drawn line; with none, the AI's own; at a held wall, run just into that wall |

<a id="the-pages"></a>
## The parts that have a page of their own

Who works on one part opens its page and not this one (W1.545). `flows.md` says which page a file of the code has.

| Page | What it holds |
|---|---|
| [The scale of a drawing](reader-scale.md) | Which scale a drawing is measured at, how it is proved, and when it is asked about. |
| [The walls of every storey](reader-walls.md) | How the walls of a floor are found, labelled, measured and joined, from the extent of the drawing to the ring of outside walls shut. |
| [What makes a room](reader-rooms.md) | What shuts a space or leaves it open, what it is called, and what comes off its floor: open lines, glass screens, names, a second space, stairs. |
| [Heights and roofs](reader-heights.md) | Levels and heights read off elevations and sections, and roofs. |
| [Openings, and the inside doors](reader-doors.md) | How an opening is found, and how inside doors are found, told and sized. |
| [Windows, outside doors and roof lights](reader-windows.md) | How windows and outside doors are found, which sheets print the sizes, and roof lights. |

Old briefs and decision records name these headings of this page; they stand there now:

- <a id="2-the-scale-of-every-drawing"></a>2. The scale of every drawing: [reader-scale.md](reader-scale.md#2-the-scale-of-every-drawing)
- <a id="page-scale"></a>A scale is a drawing's, and is proved on its lines: [reader-scale.md](reader-scale.md#page-scale)
- <a id="curved-walls"></a>Curved walls: [reader-walls.md](reader-walls.md#curved-walls)
- <a id="drawings-extent"></a>The drawing's own extent: [reader-walls.md](reader-walls.md#drawings-extent)
- <a id="ends-run-on"></a>Ends run on: [reader-walls.md](reader-walls.md#ends-run-on)
- <a id="faces-on-one-drawn-line"></a>Faces on one drawn line: [reader-walls.md](reader-walls.md#faces-on-one-drawn-line)
- <a id="gaps-left-open"></a>Gaps left open: [reader-walls.md](reader-walls.md#gaps-left-open)
- <a id="on-through-an-opening"></a>A wall runs on through its opening: [reader-walls.md](reader-walls.md#on-through-an-opening)
- <a id="outside-corners"></a>Outside corners: [reader-walls.md](reader-walls.md#outside-corners)
- <a id="slanted-walls-meet"></a>Slanted walls meet: [reader-walls.md](reader-walls.md#slanted-walls-meet)
- <a id="the-ring-shut"></a>The ring shut: [reader-walls.md](reader-walls.md#the-ring-shut)
- <a id="two-looks"></a>The AI is asked for whole walls, then looks again once: [reader-walls.md](reader-walls.md#two-looks)
- <a id="walls-curved-on-one-face"></a>Walls curved on one face: [reader-walls.md](reader-walls.md#walls-curved-on-one-face)
- <a id="walls-with-a-hatch-and-no-line-behind-it"></a>Walls with a hatch and no line behind it: [reader-walls.md](reader-walls.md#walls-with-a-hatch-and-no-line-behind-it)
- <a id="open-lines"></a>Open lines and edges along a wall: [reader-rooms.md](reader-rooms.md#open-lines)
- <a id="room-names"></a>Room names, areas and sizes: [reader-rooms.md](reader-rooms.md#room-names)
- <a id="second-space"></a>Signs of a second space, and of a void: [reader-rooms.md](reader-rooms.md#second-space)
- <a id="stairs"></a>Stairs and their openings: [reader-rooms.md](reader-rooms.md#stairs)
- <a id="up-to-the-break-line"></a>Up to the break line: [reader-rooms.md](reader-rooms.md#up-to-the-break-line)
- <a id="5-heights"></a>5. Heights: [reader-heights.md](reader-heights.md#5-heights)
- <a id="roofs"></a>7. Roofs: [reader-heights.md](reader-heights.md#roofs)
- <a id="a-door-with-no-wall"></a>A door with no wall: [reader-doors.md](reader-doors.md#a-door-with-no-wall)
- <a id="between-two-jambs"></a>An opening between two jambs: [reader-doors.md](reader-doors.md#between-two-jambs)
- <a id="inside-doors"></a>Inside doors: [reader-doors.md](reader-doors.md#inside-doors)
- <a id="inside-doors-built-w1254"></a>Inside doors: [reader-doors.md](reader-doors.md#inside-doors-built-w1254)
- <a id="one-question-per-schedule-column"></a>One question per schedule column: [reader-doors.md](reader-doors.md#one-question-per-schedule-column)
- <a id="three-things-agree"></a>Rejected: sure when leaf, hole and plan agree: [reader-doors.md](reader-doors.md#three-things-agree)
- <a id="two-doors-side-by-side"></a>Two doors side by side: [reader-doors.md](reader-doors.md#two-doors-side-by-side)
- <a id="unseen-tables"></a>Unseen tables: [reader-doors.md](reader-doors.md#unseen-tables)
- <a id="outside-openings"></a>Windows and outside doors: [reader-windows.md](reader-windows.md#outside-openings)
- <a id="roof-lights-w1419-element-built-reader-designed"></a>Roof lights: [reader-windows.md](reader-windows.md#roof-lights-w1419-element-built-reader-designed)
- <a id="which-sheets-print-the-sizes"></a>Which sheets print the sizes: [reader-windows.md](reader-windows.md#which-sheets-print-the-sizes)

## The flow

This shows the whole job flow: six steps, what each hands on, and where the drawing expert (the AI) labels.

```mermaid
flowchart TB
    job[("the job's PDFs")] --> s1["1. drawing list (code)<br/>each drawing: its box on the page, kind,<br/>storey, page kind; title-block readers"]
    s1 -. "boxes D code cannot name" .-> a1["the AI labels the box:<br/>kind, storey (closed sets)"]
    a1 -.-> s1
    s1 --> s2["2. scale of every drawing (code)<br/>stated scale checked against printed<br/>dimensions or a scale bar, or taken<br/>from the plan's width (not built)"]
    s2 --> s3["3. walls of every storey<br/>each floor plan through the SAME front half:<br/>all finders, resolver, labels by id, code measures;<br/>upper plans put in the ground plan's frame"]
    s3 -. "candidates C, gap candidates G" .-> a3["the AI labels by id<br/>(wall labels; gap labels)"]
    a3 -.-> s3
    s3 --> s4["4. parts (code)<br/>patches of the footprint with the same<br/>storeys over them; each wall gets its part"]
    s4 -. "part candidates P" .-> a4["the AI names each part<br/>(closed set; code numbers them)"]
    a4 -.-> s4
    s4 --> s5["5. heights (code)<br/>level marks, vertical dimensions and level lines<br/>on every elevation and section"]
    s5 -. "candidates L, V, H; sides S" .-> a5["the AI picks by id: this part's<br/>floor, wall head, foot;<br/>one split of a part at most"]
    a5 -.-> s5
    s5 --> s6["6. openings (code)<br/>gaps and symbols in each outside wall on the plan:<br/>place and width; schedule rows and elevation<br/>boxes: size, height and sill"]
    s6 -. "candidates K, rows R, boxes E" .-> a6["the AI labels by id: window, outside door,<br/>garage door, not an opening;<br/>rectangle or arched; pairs"]
    a6 -.-> s6
    s6 --> add["adds, in order: storeys (per part), walls,<br/>openings, then close each floor<br/>BIM model validator: accepts or refuses with a reason;<br/>look again: the whole job rebuilt, at most 3 rounds"]
    add --> bim[("the BIM model<br/>+ the questions<br/>+ the run report: what was found<br/>and not held or not measured")]
```

**Out of scope here**, and said in every run report so nobody reads a wall area as more than it is:

- **The leaves of a cavity wall.** Every wall here is the whole wall, and every area is one face of the whole wall.
  An item that counts each leaf (a block leaf, cavity insulation) is not answered: on a cavity wall it is about
  twice or half of what this page measures. The run report says "not measured: inner leaf, insulation, inside
  cavity walls". Pairing leaves is the resolver's job in the one-sheet design; carrying leaves into the BIM model is
  not designed.
- Inside walls, rooms, floors, inside doors and roofs (steps of their own: [doors](reader-doors.md#inside-doors), [roofs](reader-heights.md#roofs)), NRM quantities, the draft take-off. Curved walls, as in the
  one-sheet reader.

## What each step hands to the next

A step hands on only these shapes. A new drawing style adds a plug-in inside a step; it never changes a shape.

| From step | Shape | Fields (every number a `Value`: number, basis, question) |
|---|---|---|
| 1 | drawing list row | drawing id (D1 ...); file and page; box on the page (paper mm); kind; storey (for a floor plan); building (where a job holds more than one); page kind (vector, vector with no readable text, picture, mixed); stated scale (text id, or none); how the row was known (title block, text rule, the AI's label); revision; question |
| 2 | drawing scale | drawing id; scale; how it was known (`checked`, `by the bar only`, `given`, `stated`, `from the plan`, `none`); the stated scale where it differs; question |
| 3 | storey walls | storey; frame (the shift that puts this plan in the ground plan's frame, or "not placed"); walls as the one-sheet reader hands them (faces in sheet metres, evidence, candidate ids); per wall: its label, and which lower wall it stands on and for how much of its length; walls from a gap candidate, marked; candidates not offered (pier, refused gap), with their lengths; tiles with a missed wall |
| 4 | parts | part id, name and number; its patch of the footprint; the storeys over it; per wall of every storey: its part; the junctions a patch could be split at (ids) |
| 5 | heights | per part and storey: floor level, storey height, wall head, each with the candidate ids and the drawing id it came from; per wall on a lowest storey: `foot_below`, or none; the split made, if any; picks that disagreed between drawings; sides of the building with no elevation |
| 6 | openings | per opening: host wall id; kind and the label behind it; offset and width; height and sill; shape; the candidate ids matched; openings found but matched to no wall or no size, with what is known |
| adds | run report | accepted and refused adds (rule, numbers, hint); the questions, grouped; and the lists in [the run report](#the-run-report) |

## Labels: one answer shape, one closed set for each kind of id

The drawing expert answers every step in one shape. Code checks it before anything is measured.

```json
{
  "labels": {"C4": "outside wall", "G1": "open side", "D3": {"kind": "floor plan", "storey": "first"}, "P2": "wing"},
  "picks": {
    "PS5": {"floor": "L2", "head": "H7", "foot": "none here"},
    "P2": {"split at": "J4"},
    "D9": {"shows": "S3"},
    "K12": {"size": "R6"}
  },
  "missed_here": ["t04"]
}
```

- **`labels`** maps an id to one label of its kind's closed set. A drawing box D has two closed sets, so its value is
  the pair `kind` and `storey` (`storey` only for a floor plan).
- **`picks`** maps an id to its slots; a slot's value is an id, or the words `none here`. The slot names are fixed
  words with no digit.
- **A storey of a part has its own id, PS**, made by code (`PS5` is one part's one storey; the tile shows its name).
  So the expert picks a floor and a head for a storey without writing which storey: the id says it.
- **`missed_here`** lists tile ids, as today.

| Id | What code proposed | Closed set, or what a pick may name | Step |
|---|---|---|---|
| D | a drawing box on a page | kind: floor plan, elevation, section, schedule, sketch not to scale, other. Storey (a floor plan only): basement, ground, first, second, third, attic, roof. Also `more than one drawing here` | 1 |
| C | a wall candidate | outside wall, inside wall, not a wall, pier, party wall, existing wall | 3 |
| G | a gap candidate | wall line through an opening, open side, not sure | 3 |
| P | a part candidate | name: main block, wing, bay, porch, garage, store, link, chimney, oversail, other. Pick (step 5): `split at` naming one J id | 4, 5 |
| PS | one storey of one part | picks (step 5): `floor`, `head`, `foot`, each naming an L, V or H id of one drawing, or `none here` | 5 |
| J | a junction a patch may be split at | named only inside a pick | 5 |
| L, V, H | a level mark, a vertical dimension, a level line | named only inside a pick | 5 |
| S | a side of the building (a stretch of the footprint's outline) | named only inside a pick: an elevation's D id picks `shows`, naming the S id, where code's own match is a tie | 5 |
| K | an opening candidate on a plan | window, outside door, garage door, not an opening. Picks: `size` naming an R or E id, where code's match is not one to one | 6 |
| L | a line at a place where a stair may stand | tread, side, handrail, cut line, arrow, not of the stair, cannot tell ([stairs](reader-rooms.md#stairs)). Not the L of step 5: this step runs by itself | stairs |
| R | a schedule row | named only inside a pick | 6 |
| E | a box on an elevation | rectangle, arched | 6 |

- **Inside the building (W1.227) adds to these sets** and replaces the one C label "existing wall" by a pair, kind and
  status: [what the AI labels there](bim-model-inside.md#what-the-ai-labels-what-code-measures).
- **Code's check, for every kind:** valid JSON; every id known and of the right kind; every label from that kind's
  set; every id of the step answered once; a slot holds an id of the kind it allows, or `none here`; the ids in one
  PS pick are of one drawing; no digit anywhere outside an id or a tile id. A refused answer is asked again, at most 2 times, as today.
- **What must change in code:** `bim/reader/labels.py` accepts only C ids and three labels today. It gets the id
  kinds and their sets as data, and the `picks` block. The three old labels keep their meaning.
- **The drawing checker applies to every kind.** The blind second labeller re-labels every fifth id of each kind and
  every doubtful one, and a disagreement is settled as designed (code tries both; the expert looks again; else a
  question).

  | Kind | Doubtful (code decides) |
  |---|---|
  | C | as today; and every candidate labelled pier, party wall or existing wall |
  | G | every one (there are few, and each makes or leaves out a wall) |
  | PS and P picks | a pick that gives a storey height outside 2.0 to 6.0 m; a pick that disagrees with another drawing's; every `split at` |
  | K | labelled an opening and wider than its wall; labelled not an opening and carrying a tag; every pair pick |
  | D, E, P names | the fifth-id sample only: a wrong name moves no number, and a wrong kind fails the drawing list's checks |

## 1. The drawing list of a job

**Purpose:** know which drawing is which before anything is measured. The prototype used a hand-made list per job.

This shows how one page gets its rows.

```mermaid
flowchart LR
    page["one PDF page"] --> kind["code: page kind<br/>(vector, vector with no readable text,<br/>picture, mixed)"]
    kind --> boxes["code: drawing boxes on the page<br/>(frames and title lines; a sheet may hold<br/>two sections, or a plan and a schedule)"]
    boxes --> tb["title-block readers (plug-ins), per box:<br/>title, sheet number, revision, stated scale"]
    tb --> rules{"code: the box's title words<br/>give kind and storey?"}
    rules -- "yes" --> row["drawing list rows"]
    rules -- "no, or no text" --> ai["the AI labels the box D:<br/>kind and storey, closed sets"]
    ai --> row
    row --> chk{"code checks the list"}
    chk -- "fails" --> q["a question"]
```

- **Kind and storey are read per box, not per page.** One sheet can hold two sections, or a plan and a schedule.
  Each drawing on a sheet is its own row with its own box and its own title.
- **How a box crops a `Drawing`.** Today the reader reads a whole page, so two drawings on one page merge. The job
  layer adds one pure function before a `Drawing` is made: it keeps the page's lines, fills and text items that lie
  inside the box (a line that crosses the box edge is cut at it), and the box's part of the page's pixels. Ids stay
  the page's own, so a text id means the same thing in every step. The one-sheet reader then sees one drawing. If
  this needs a change in the closed data types, that change is Florin's to merge.
- **Code first.** Title-block readers are plug-ins, as stage 1 of the route says. Rules on the title's words give
  the kind and the storey.
- **The AI only where code cannot.** A box with no readable text, or a title that fits no rule, goes to the drawing
  expert as a picture. It answers from the two closed sets. It gives no scale and no number.
- **Boxes on a picture page.** Code cannot find boxes in a picture today. The whole page is one box. The expert may
  label it `more than one drawing here`: then the page is a question and is not read, never split by the AI.
- **A sketch, not to scale.** A hand sketch or a drawing marked "not to scale" is kind `sketch not to scale`. It
  never competes with a floor plan for a storey and nothing on it is measured; it is listed. A "do not scale" note on a
  drawing that has a scale is not this: [it is measured](measuring.md#do-not-scale).
- **Revisions and copies.** Of two rows with the same sheet number, the later revision is kept; the other is listed
  as superseded and not read. A combined set and its single sheets are one set, not two.
- **Checks (code).** At most one floor plan per storey and building: two is a question, and neither is read until it
  is answered. A gap in the storeys is allowed (a basement may not be drawn). A job with no floor plan stops here
  with a question.
- **More than one building.** The row names its building where the titles do. See question 2 for Florin.

## 4. Parts of a building

**Purpose:** a building is a main block, a wing, a bay, a store. Each has its own storeys and heights. One height
for the whole building overstated wings by 30 to 40%; a height for each part brought 12 of 26 scores within 10%, from
8. The BIM model holds parts since W1.211 ([bim model](bim-model.md#parts-of-a-building-w1211)).

This shows how parts are found: code proposes from every storey's ring, the AI names.

```mermaid
flowchart LR
    rings["the ring of every placed storey,<br/>each a closed outline in the<br/>ground plan's frame"] --> over["code: lay the outlines over each other;<br/>their edges cut the whole footprint into cells;<br/>each cell knows which storeys cover it"]
    over --> patch["code: join neighbouring cells covered by<br/>the same storeys: one patch = one part candidate P"]
    patch --> name["the drawing expert names each P<br/>from the closed set"]
    name --> num["code numbers same-named parts<br/>in the order the ring is walked<br/>(wing 1, wing 2)"]
    num --> walls["code: a wall of a storey gets the part<br/>of the patch on its inner side;<br/>a wall along two patches is cut at the junction"]
```

- **The patch, defined.** The footprint is the union of the outlines of all placed storeys, not the ground one only:
  an upper storey may reach further than the ground storey. Every outline's edges cut that footprint into cells. Two
  cells that share an edge and are covered by the same set of storeys are one patch. A sliver under 0.5 m wide is
  joined to its longest neighbour (a drawing slip, not a part).
- **An upper wall over no ground wall, and no ground floor under it** (an oversail, a room over a passage): its cell
  is covered by the upper storey only. It is its own patch, a part whose lowest storey is not the ground one. The
  BIM model allows a gap below a storey.
- **Who names:** the drawing expert, from the closed set. Code numbers two parts of the same name; the AI writes no
  digit. A name is a label; it moves no number.
- **How a wall gets its part:** by geometry. So no wall of a placed storey is without a part. In the prototype the
  AI linked walls to parts and 3 to 12 walls a job had none.
- **A storey that is not placed** cannot be laid over the others. If every placed storey shows one patch only, its
  walls take that one part. Otherwise its walls have no part: the storey is added to the part with the most
  storeys, every wall on it carries its own `height` as `missing`, with the placement question, and so has no area.
  It is never given another part's height.
- **Storey names** are code's and unique in the BIM model: the part's name and number, then the storey's index
  (`main block 00`, `wing 1 00`, `main block 01`). A building of one part uses no part name, as before W1.211.
- **Into the BIM model:** each part's storeys are added with `StoreyIn.part`. A floor closes across its parts
  (`close_storey`, `with_parts`).
- **Parts whose floors are a step apart** (seen on one work job: two blocks): the BIM model validator refuses the
  close (`floor-levels`, parking lot P247). The walls are held and give face areas; that floor has no centre line
  and no outer girth; one question. See question 4 for Florin.

## The run report

**Purpose:** a number from the BIM model is only as good as what is not in it. In the prototype a refused opening
took nothing off, and two lines looked better than they were. The report makes every such thing visible, with its
size where code has one.

| List | Each entry carries |
|---|---|
| walls not offered: piers; gap candidates labelled open side or not sure, or refused for thickness; walls the BIM model validator refused after 3 rounds | id, storey, length, the reason |
| walls held but not an outside face: party walls, existing walls | id, storey, length |
| walls with no area: a missing height; a storey not placed | id, storey, length, the question |
| not measured: gables (the wall's length under each); chimney stacks; inner leaves, insulation and inside cavity walls (always) | what, where |
| missed stretches: tiles where the expert saw a wall code did not propose | tile id, storey (no length: code measured nothing) |
| openings found but not held | id, kind, its wall and whether that wall is held, the read area where width and height are known, the reason |
| sides of the building with no elevation; drawings not read (superseded, sketch, no scale, two plans for one storey) | drawing id, the reason |
| every question, grouped by cause and storey | as the BIM model groups them |

## Look again: the whole job is rebuilt

The BIM model validator has no remove. So a look-again round does not patch the BIM model: it starts a new, empty
one and offers the whole job again, from the same candidates with the changed labels or the repaired walls. Adds are
plain code and cheap. One budget of 3 rounds for the job, as the one-sheet design says: a refused close on any
storey, a refused opening and a disagreement between expert and checker share the same rounds. Round 3 is final;
what is unsettled is a question. Each round is traced.

## Picture pages, and pages whose text code cannot read

One flow, both ways in. This says what changes in each step. Two kinds of page differ from a perfect vector page:
a **picture** page (a scan, an image PDF), and a **vector page with no readable text** (lines are there; the
lettering is drawn as outlines, so code finds no number). Text inside a picture or drawn as outlines cannot be read
today (no OCR).

| Step | A picture page | A vector page with no readable text |
|---|---|---|
| 1. drawing list | the whole page is one box; the AI labels kind and storey | boxes by code; the AI labels kind and storey |
| 2. scale | `from the plan`, if the ratio lands on a standard scale; else `none` | the same |
| 3. walls | candidates from pixels (hatched and filled walls; not two thin lines, P233); the same resolver, labels and measuring | candidates from lines, as usual |
| 3. frame | the wall-line fit, or "not placed" | the wall-line fit; grid tags cannot be read |
| 4. parts | from the rings | from the rings |
| 5. heights | no level finder reads pixels yet: every height on it is `missing` | level lines only: a height is code's measure between picked lines (`scaled`), or `missing`. Printed levels are out of reach |
| 6. openings | a gap in a pixel wall at best: place and width from the plan; height and sill `missing` | place and width from the plan; no tags and no schedule rows; height and sill from elevation boxes (`scaled`), or `missing` |

In neither case does the AI read a number off the page, and in neither case is a number `assumed`. A page that is
both (a picture with vector text over it) is read both ways, row by row.

## Build order

Each step is testable alone, on small cases drawn by code, before the next begins. The first steps need no AI: labels are
given as fixed files, as the one-sheet reader's tests do.

**A small drawn case comes first in every step, never a new sheet generator** (the same rule as [inside the
building](bim-model-inside.md#build-order)): a tiny made-up page drawn in the test itself, failing before the code. The third column says
what the small cases must hold. A real job follows in the same step ([the five steps](evals-standard.md)).

| Order | Step | The small cases hold | Tested alone by |
|---|---|---|---|
| 1 | walls of two storeys: a hand-given drawing list, fixed labels, no heights (every height `missing`, with its question); the frame; which wall stands on which | a second storey's plan of the same building, in its own box, shifted on its page | both storeys offered and closed; the upper plan placed; a set-back stretch found; an upper plan that cannot be placed ends as a question |
| 2 | parts from the rings; storey names; fixed names | a block with a one-storey wing; an oversail | the patches; every wall's part; a wall cut at a junction |
| 3 | the run report | nothing new | every list above filled by a made-up job with a pier, a party wall, a missing height |
| 4 (the finders built ahead, W1.230) | heights from level marks and level lines, fixed picks; the datum; disagreeing drawings; the one split | an elevation and a section of the building: outline, level lines, level marks | storeys with heights per part; a wing taller than the block's ground storey accepted after one split; two printed heights that disagree end as missing |
| 5 (built ahead in part, W1.318, W1.325: [as built](reader-windows.md#outside-openings); not the elevation boxes) | openings: plan gaps and schedule rows, fixed labels | window and door symbols in the walls, tags, a schedule table; boxes on the elevation | every opening on its wall with its size; the "found but not held" cases |
| 6 | gap candidates | a wall that is all sliding door; an open car port side | the gap wall offered with assumed faces and its opening; the open side listed |
| 7 | the drawing list by code: boxes, title blocks, the crop | title blocks; two drawings on one sheet; a later revision | the list equals the hand-given one of step 1 |
| 8 | the answer shape for every id kind in `labels.py`; the checker's doubtful rules | nothing new | refused answers: a digit, an unknown id, a label from another kind's set |
| 9 | the scale check: **built** for one drawing in its box ([as built](reader-scale.md#page-scale), W1.335); `from the plan` is not | printed dimensions; a sheet printed at twice its stated scale | the wrong stated scale caught; a scale from the plan's width accepted only on a standard scale |
| 10 | the AI in the loop (`tools/expert_run.py`, prepare and apply), then picture pages and pages with no readable text | the same sheets printed as pictures, and with lettering as outlines | two runs give the same accepted ids |
| 11 | the same real jobs the prototype ran | | the reader's walls against the walls the prototype accepted, wall by wall; a wall the finders miss is a finder gap with a real case |

## Tests

The rule is the reader's: no fix without a failing flavour, drawn by code ([testing.md](testing.md)). Pass marks are
written before the code. Every case is a made-up building; no firm's name, title, sheet number or number is in git.

| Step | Named cases from the real jobs, in made-up form |
|---|---|
| 1. drawing list | a sheet with two drawings; a combined set beside its single sheets; a later revision of one sheet; a box with no text; two plans that both say "first floor"; a hand sketch not to scale beside the real plan (must not compete) |
| 2. scale | "stated one scale, drawn at twice the size"; an elevation with no text, scaled from the plan's width; the same where the ratio lands on no standard scale (must be no scale); a printed scale with no mark to check it (must be `stated`, with no question, and said to be not checked); a job where no plan has a scale (must measure nothing and ask for one dimension) |
| 3. walls | "first floor set back over a garage"; "upper outline longer than the ground one"; "a wall that is all sliding door" (faces must be assumed, with a question; one opening over the whole wall); "the same between a thick and a thin wall" (must not be offered; its length listed); "an open car port side"; "an open corner" (two gap walls); "pier nibs on the ring"; "a party wall on the ring" (held, listed); "an existing wall kept"; an upper plan that cannot be placed |
| 4. parts | "a wing taller than the block's ground storey"; "a store beside a three-storey block"; "a wall that runs along two parts"; "a room over a passage" (a part with no ground storey); "two wings" (code numbers them); "two blocks, floors a step apart" (must end as a question) |
| 5. heights | "levels printed to another datum on one sheet"; "lettering drawn as outlines"; "the elevation is a picture" (heights must be missing); "a roof storey with no outside wall"; "a part with no height on any sheet" (must be missing, never a stand-in); "a wing whose floor is tied to the block's on no drawing" (floor level missing; walls keep their areas; the floor still closes); "two printed heights that disagree" (must be missing); "a printed height against a measured one" (the printed one, with a question); "a flat-roofed part with a parapet" (accepted); "rooms in the roof behind a low knee wall"; "a masonry gable through a roof storey" (listed, not measured); "a garage door foot below the floor"; a second `split at` on one part (must be a question) |
| 6. openings | "a window that fills a bay face" (width from the plan, never the elevation); "an arched head"; "in the schedule, not on the plan"; "on the plan, no size anywhere"; "a schedule row whose numbers disagree"; "plan gap and printed width far apart"; "an opening on a set-back upper wall"; "an opening in a wall that was refused" (must take nothing off any held wall); "a side with no elevation" |
| whole job | the Duplex, every storey, both ways in; the run report must list every opening found but not held, every wall not offered with its length, every wall with no height |

- **Must-refuse and must-question cases count as much as the passes.**
- **Two runs, the same labels, the same numbers.** With labels fixed, every number is byte-identical. With the AI in
  the loop the pass mark is on labels: the accepted ids of two runs.

## Decided here (the design's own job)

The first version put these to Florin. Both red teams said they are the design's to settle.

| Was a question | Decided |
|---|---|
| labels for a gap candidate; a label for piers | in the closed sets above. A pier is listed with its length and not offered |
| a height code measures between lines the AI picked | `scaled`, by what `Basis` means. Never `assumed` |
| a drawing scaled from another drawing | allowed only when the ratio lands on a standard scale within 2%; else no scale |
| printed size against the plan gap | the printed size wins, centred on the gap; with nothing printed the width is the plan's; an elevation never gives a width |
| naming parts | a closed set; code numbers same-named parts |

## Questions for Florin

Only choices that are an owner's. Each has both sides where the reviewers disagreed.

1. **A wall nobody drew.** A gap wall has a measured length and faces drawn from the wall beside it, marked assumed
   with a question. Offer it, so the floor closes and its opening is held? Or leave the floor open and list its
   length? **Recommended: offer it.** One such wall otherwise costs a whole floor its centre line and girth.
2. **Several buildings on one job.** One BIM model with parts, or a BIM model each? **Recommended:** buildings that
   touch are parts of one; buildings that stand apart get one each, and the drawing list says which drawing shows
   which.
3. **Openings found but not held, against the net wall area.** Two readings:
   - **One net, plus the list.** The net wall area is the BIM model's alone. The list of openings found but not
     held stands beside it with their read areas. This keeps the BIM model's rule: never a deduction from nothing.
   - **Two nets.** Also show the net less the read area of those openings whose wall is held, marked assumed. This
     is the number an estimator would trust more, but it is a quantity made beside the BIM model.

   **Recommended: one net, plus the list, with the list's total area printed on the same line**, so the wall area
   cannot be read without it. An opening whose wall is not held is never taken off in either reading.
4. **Floors a step apart** (parking lot P247). One of the 5 jobs has it. Two readings:
   - **Build it first,** because parts on real jobs will meet it at once.
   - **Design it first, and do not block parts on it.** It has no design: which loop closes, at which level. Until
     then such a floor is held open with one question, and its walls still give areas.

   **Recommended: the second.** Raise P247's design to `ship`; build parts meanwhile.
5. **Gables.** Build eaves and ridge in the BIM model next, so a gable has an area? Until then every gable is listed
   as not measured. **Recommended: yes, next after openings.**
6. **Party walls and existing walls.** They are held so the floor closes, and listed so a quantity can leave them
   out. Marking them in the BIM model needs wall type and status: built since (W1.228), for inside and outside walls.
   What is left to decide: which quantities leave them out.

## What could not be designed from the evidence

- **Windows and outside doors on plans.** Both inside doors ([as built](reader-doors.md#inside-doors)) and, since W1.318, windows and outside doors ([as built](reader-windows.md#outside-openings)) are found by code and named by the AI. There is no survey of how the work jobs draw windows and doors, so code looks for
  jambs, not for window symbols, and the AI says by id what stands between them. It has run on five known houses only.
- **Window schedules.** The door schedule reader is built ([inside doors](reader-doors.md#inside-doors), `door_schedule.py`). Tables and cards of windows
  and outside doors are read by `opening_schedule.py` ([as built](reader-windows.md#outside-openings)), built on the sheets of four known houses.
- **Drawing boxes on a sheet.** "Frames and title lines" is a first rule; how real sheets separate two drawings was
  not studied.
- **Tying an elevation to a side of the building.** Title words and a width match are a first rule. Two sides of
  the same width, or an elevation of a turned wing, end as a pick for the AI or a question.
- **Title blocks.** Nothing beyond the drawing survey's file-name rules is known about how title blocks vary.
- **A roof storey's height.** The BIM model's 2.0 to 6.0 m range was written for full storeys. A top storey with a
  low wall head goes in with its height missing. A better rule belongs to the BIM model and has no evidence yet.
- **The leaves of a cavity wall in the BIM model.** Out of scope above; no evidence yet on how to hold them.
- **Text in pictures and lettering drawn as outlines.** No OCR is designed. All 3 F-013 sheets read for W1.230 have no
  text item at all, so every level and dimension on them is out of reach until it is.
- **Every tolerance on this page** (50 mm, 60%, 10 percentage points, 0.5 m, 1.0 m, 2%) is a first value with no run
  behind it.

## Code map (planned, not built, but for the level finders, `faces.py`, `curved.py`, `boxed.py`, `hatched.py`, `meets.py`, `layers.py`, `settle.py`, `ends.py`, `corners.py`, `ring.py`, `open_lines.py`, `screens.py`, `second_space.py`, `room_names.py`, the stairs, the inside doors, the windows and outside doors, and the roofs)

| Planned | What |
|---|---|
| `bim/reader/job/drawing_list.py` | step 1: boxes, the crop, the list's checks; title-block readers as plug-ins beside it |
| `bim/reader/scale.py`, `bim/reader/job/scale_check.py` | step 2: a drawing's printed scales, and their proof, **built** (W1.335); `from the plan` is not |
| `bim/reader/job/storeys.py` | step 3: one floor plan each through the one-sheet reader; the frame; gap candidates |
| `bim/reader/job/faces.py` | step 3: a rough wall's faces, each on one drawn line, cut where a face steps, **built** (W1.239); tests in `tests/test_faces.py` |
| `bim/reader/job/curved.py` | step 3: a curved wall measured on two drawn arcs, as short straight walls, **built** (W1.336); tests in `tests/test_curved.py` |
| `bim/reader/job/boxed.py` | step 3: [a wall with a line on one face and an arc on the other](reader-walls.md#walls-curved-on-one-face), as short pieces, **built** (W1.383); tests in `tests/test_boxed.py` |
| `bim/reader/job/hatched.py` | step 3: [a wall with a hatch and no line behind it](reader-walls.md#walls-with-a-hatch-and-no-line-behind-it) (built, W1.394): plain geometry in paper mm |
| `bim/reader/job/meets.py` | step 3: [slanted walls that end at one point, met face to face](reader-walls.md#slanted-walls-meet), **built** (W1.367); tests in `tests/test_wall_meets.py` |
| `bim/reader/job/grid_step.py` | step 3: [the step of a sheet's grid](reader-walls.md#the-step-of-a-sheets-grid), **built** (W1.354); tests in `tests/test_grid_step.py` |
| `bim/reader/job/settle.py` | step 3: found pieces and traced walls settled into one set, **built** (W1.237); tests in `tests/test_settle_walls.py` |
| `bim/reader/job/ends.py` | step 3: a wall's end run on over a slit to the wall it meets, **built** (W1.246), or through an opening by its label (W1.356); tests in `tests/test_wall_ends.py` |
| `bim/reader/job/corners.py` | step 3: outside walls run to where their middle lines cross, and scraps a longer one covers left out, **built** (W1.247); tests in `tests/test_outside_corners.py` |
| `bim/reader/job/ring.py` | step 3: an open ring cut another way at its corners and thicker stretches, kept only when `walls-close` accepts it, **built** (W1.331); tests in `tests/test_ring_shut.py` |
| `bim/reader/job/open_lines.py` | step 3: how far an open line goes, the wall an edge lies along, and which rooms rest on one, **built** (W1.244, W1.245, W1.336), called by `floor/spaces.py`; tests in `tests/test_open_lines.py` |
| `bim/reader/job/left_open.py` | step 3: a gap the AI calls "already closed" that still stands open, and the spaces it runs through, **built** (W1.250); tests in `tests/test_left_open.py` |
| `bim/reader/job/screens.py` | step 3: lines that could be a thin glass screen, and the rooms not sure beside one, **built** (W1.249); tests in `tests/test_screens.py` |
| `bim/reader/job/stairs.py` | step 3: stairs by their treads: the places, the signs, the outline (W1.320); tests in `tests/test_stairs.py` |
| `bim/reader/job/stair_lines.py`, `stair_labels.py`, `stair_cut.py`, `stair_offer.py` | step 3: the lines at a place with their ids, a stair measured off the lines the AI names, its outline up to the break line, and its opening offered to the BIM model, **built; no reading calls `offer`** (W1.326); run by `proto/w1232/stairs.py`, which writes `stairs.json` (with `opening`) for [the list](quantities.md#stair-opening) (W1.372); tests in `tests/test_stair_labels.py`, `tests/test_stair_offer.py` |
| `bim/reader/job/second_space.py` | step 3: signs that a second space stands in a room held under one name, and of a void in a space, **built** (W1.265, W1.336); tests in `tests/test_second_space.py` |
| `bim/reader/job/layers.py` | step 3: an outside wall found in several layers made one wall, or a question, **built** (W1.266); tests in `tests/test_wall_layers.py`, and the whole rough step on a made-up floor in `tests/test_rooms_step.py` |
| `bim/reader/job/doors.py`, `door_sheet.py` | inside doors: curves, whole or dashed, breaks and their wall; a page's lines, words and ink, **built** (W1.254, W1.260); tests in `tests/test_inside_doors.py` |
| `bim/reader/job/lone_doors.py` | a door drawn with no wall held, and one in front of an opening, **built** (W1.377); its look is `proto/w1232/near_look.py`; tests in `tests/test_lone_doors.py` |
| `bim/reader/job/door_openings.py` | inside doors drawn without a usual swing: two jambs and a sign, **built** (W1.328); tests in `tests/test_door_openings.py` |
| `bim/reader/job/two_doors.py` | one place that may be [two doors side by side](reader-doors.md#two-doors-side-by-side), **built** (W1.495); tests in `tests/test_two_doors.py` |
| `bim/reader/job/door_schedule.py`, `door_words.json`, `door_tags.py`, `sheet_fit.py`, `door_offer.py` | the schedule by its headings, whose tag it is, two sheets lined up, what is offered and every doubt, **built** (W1.254); same tests |
| `bim/reader/job/room_names.py`, `room_words.json` | names, areas, sizes and room list, from the page's text, **built** (W1.240, W1.241), called by `floor/names.py`; which texts are a known room's name ([used by the list](quantities.md#walked-into), W1.462); tests in `tests/test_room_names.py` |
| `bim/reader/job/roof_lines.py`, `roof_sides.py`, `pitches.py`, `roof_offer.py` | [roofs](reader-heights.md#roofs): lines, corners, pitch, what is offered, **built** (W1.330); tests in `tests/test_roof_reader.py` |
| `bim/reader/job/parts.py` | step 4: the overlay, the patches, storey names |
| `bim/reader/job/level_sheet.py`, `levels.py`, `level_finders/` | step 5: the level finders, **built** (W1.230); the picks, the datum and the agreement of drawings are not |
| `bim/reader/job/heights/` | step 5: ceiling heights and storey levels, **built** (W1.332): [heights.md](heights.md); tests in `tests/test_heights.py` |
| `bim/reader/job/openings.py`, `opening_tags.py`, `opening_schedule.py`, `opening_sheet.py`, `opening_words.json` | step 6, windows and outside doors: the places in a held outside wall, whose tag it is, the size the schedule or a card prints, a page's words and rules, the words as data, **built** (W1.318, W1.325); tests in `tests/test_outside_openings.py` |
| `bim/reader/job/schedule_sheets.py` | steps 5 and 6: which pages print the sizes, and which of two printed sizes is an opening's, **built** ([W1.415, W1.434, W1.446](reader-windows.md#which-sheets-print-the-sizes)); tests in `tests/test_schedule_sheets.py`, `tests/test_sheets_that_agree.py`, `tests/test_every_unsure_size.py` |
| boxes on the elevations (heights, sills, arched heads) | step 6, the rest: planned |
| `bim/reader/job/offer.py` | the adds in order, the rebuild per round, the run report |
| `bim/reader/labels.py` (changed) | the id kinds, their closed sets and the `picks` block, as data |

The one-sheet core (`bim/reader/core/`) is closed and is not changed by any of this.

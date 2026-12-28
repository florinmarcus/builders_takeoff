# Drawing reader, a whole job: outside walls on every storey, parts, heights, openings (W1.222)

**What this page is for:** the design for reading one job's drawings (every floor plan, elevation, section and
schedule) into the BIM model: the outside walls of every storey, the parts of the building, the heights and the
openings. **Designed, not built, but for fourteen pieces: the drawing list, the choice of plans and
a first scale check** ([as built](#front-door), W1.287), **the level finders
of step 5** ([as built](#level-finders-as-built-w1230), W1.230) and, in step 3, **a wall's faces measured on one drawn line each**
([as built](#faces-on-one-drawn-line), W1.239), **found pieces and traces settled into one set**
([as built](#pieces-and-traces-settled), W1.237), **an outside wall found in several layers made one** ([as built](#one-wall-of-layers), W1.266), **a wall's end run on over a slit** ([as built](#ends-run-on), W1.246), **outside walls run to
their corners** ([as built](#outside-corners), W1.247), **how far an open line goes** ([as built](#open-lines), W1.244, W1.245), **the two looks of the AI** ([as built](#two-looks), W1.242, prototype)
**a gap said closed that is not, asked about** ([as built](#gaps-left-open), W1.250), **a sign of a second space in a room, asked about** ([as built](#second-space), W1.265), **thin glass screens as edges** ([as built](#glass-screens), W1.249)
**the room names, areas and sizes a sheet prints** ([as built](#room-names), W1.240) and **inside doors** ([as built](#inside-doors), W1.254, prototype step). It is written from what the outside-wall prototype proved on
5 work jobs (W1.206 to W1.217), and it fits the designed flow, not the prototype's shortcuts. Two red teams read the
first version; their fixes are in.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → **this page**.
> Code: `bim/reader/job/` (the drawing list and the scale check, the level finders, `faces.py`, `layers.py`, `settle.py`, `ends.py`, `corners.py`, `open_lines.py`, `screens.py`, `second_space.py`, `room_names.py`, and for inside doors `doors.py`, `door_*.py` and `sheet_fit.py` only; the rest is planned there). The one-sheet flow this page builds on:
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
   offers](#a-wall-no-finder-offers), not built); the outline of a room with a side code drew across a gap, one that rests on an
   [open line](#open-lines), a gap left open or a glass screen with no name on one side, or one the printed area disagrees with; a printed door size under a doubt, and a door's foot on the floor
   ([inside doors](#inside-doors)). It never sets `size_judged` or
   `thickness_judged`: those flags mark a number the AI judged, and here the AI judges none.

<a id="known-exception"></a>
**What runs today: a known exception to principle 3, waiting for Florin.** The rough rooms reading (`proto/w1232/`) also asks the AI
for positions. No finder gives every wall, so the AI traces the walls and piers no strip gives whole, in rough sheet units
([prompt](../../proto/w1232/prompts/trace_walls.v2.md)). Code then looks for the drawn lines near each trace and measures those.

| Of a trace | Where the number comes from |
|---|---|
| a wall's two faces, so its thickness | drawn lines, always; a face with no line near it: the wall is `not measured` and not offered |
| a wall's end | a line drawn across there, or the face of the wall it meets; with neither, **the AI's own end is kept**, and the wall's source says "as traced" |
| a pier's side | the nearest drawn line; with none, the AI's own; at a held wall, run just into that wall |

## The flow

This shows the whole job flow: six steps, what each hands on, and where the drawing expert (the AI) labels.

```mermaid
flowchart TB
    job[("the job's PDFs")] --> s1["1. drawing list (code)<br/>each drawing: its box on the page, kind,<br/>storey, page kind; title-block readers"]
    s1 -. "boxes D code cannot name" .-> a1["the AI labels the box:<br/>kind, storey (closed sets)"]
    a1 -.-> s1
    s1 --> s2["2. scale of every drawing (code)<br/>stated scale checked against printed<br/>dimensions, or taken from the plan's width"]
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
- Inside walls, rooms, roofs, floors, inside doors (a step of their own: [as built](#inside-doors)), NRM quantities, the draft take-off. Curved walls, as in the
  one-sheet reader.

## What each step hands to the next

A step hands on only these shapes. A new drawing style adds a plug-in inside a step; it never changes a shape.

| From step | Shape | Fields (every number a `Value`: number, basis, question) |
|---|---|---|
| 1 | drawing list row | drawing id (D1 ...); file and page; box on the page (paper mm); kind; storey (for a floor plan); building (where a job holds more than one); page kind (vector, vector with no readable text, picture, mixed); stated scale (text id, or none); how the row was known (title block, text rule, the AI's label); revision; question |
| 2 | drawing scale | drawing id; scale; how it was known (`checked`, `given`, `stated`, `from the plan`, `none`); the stated scale where it differs; question |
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
  never competes with a floor plan for a storey and nothing on it is measured; it is listed.
- **Revisions and copies.** Of two rows with the same sheet number, the later revision is kept; the other is listed
  as superseded and not read. A combined set and its single sheets are one set, not two.
- **Checks (code).** At most one floor plan per storey and building: two is a question. As built (W1.287) the likelier
  one goes ahead meanwhile, because nothing waits for an answer (P276). A gap in the storeys is allowed (a basement may not be drawn). A job with no floor plan stops here
  with a question.
- **More than one building.** The row names its building where the titles do. See question 2 for Florin.

<a id="front-door"></a>
### The drawing list as built (W1.287)

A folder goes in; a job record, the settings of every floor and the questions come out. Command: `proto/w1274/start.py FOLDER OUT`.

```mermaid
flowchart TB
    folder[("a folder of files")] --> file{"a PDF that opens,<br/>with pages, not seen before?"}
    file -- "no" --> led
    file -- "yes" --> page["each page as it is seen: its words,<br/>and where ink lies thick (walls, not dimension lines)"]
    page --> block["title block, by its labels:<br/>number, revision, scale, paper size, title"]
    page --> titles["titles printed by the drawings:<br/>lines joined first, then kind, storey, own scale"]
    block --> list["drawings D1 ...: one title, its patch, its box;<br/>the sheet's title fills what its own leaves out;<br/>every other large patch is a drawing with no name"]
    titles --> list
    list --> box["the box: rooms of this plan outside it?<br/>lines join them: it grows; else noted"]
    box --> old["older revisions and copies of a sheet left out;<br/>an order nobody can tell: question"]
    old -. "no words that name it" .-> ai["the AI names it by id: kind, storey,<br/>existing or proposed, closed sets"]
    old --> level["one numbering of the levels for the job"]
    ai -.-> level
    level --> pick{"one plan a floor;<br/>one ceiling plan a floor,<br/>by the same chooser"}
    pick -- "nothing settles it" --> q["questions, one a cause,<br/>with every place, 12 of them as pictures"]
    pick -- "rooms still outside the boxes<br/>of a plan's sheet" --> q
    pick --> chk["scale check:<br/>printed dimensions, then paper size"]
    chk -- "not settled" --> q
    chk --> led["the ledger: every file, page and drawing is<br/>used, handed on, asked about, or left out with a reason;<br/>one that is not: the run fails"]
    q --> led
    led --> set["settings of each floor"] --> reader["the rough reader, floor by floor"]
```

**1. The ledger** (`ledger.py`). Every file, every page and every drawing on it has one line, with one of four ends:

| End | What |
|---|---|
| used | the plan of a floor, or its ceiling plan |
| handed on | a section, an elevation, a schedule, a roof, joist, steelwork or foundation plan: named, with its box and its storeys, for the steps after this one |
| asked | a question shows it |
| left out | with the reason: the same file twice, an older revision, a demolition plan, an existing plan beside a proposed one, a site plan, a page of words, ... |

A line with no end is a fault of ours, and the run stops with an error that names it: no kind of drawing has a silent way out. A file that is no PDF, does not open, is locked or has no
page is asked about; so is a page not reached in time. Every patch of drawing of 60 mm or more both ways that no title names is a drawing with no name. Smaller ones, and one or no room name in thin lines
alone, get no line of their own: only their page has one.

**The settings of a floor** name the sheets the doors step reads: the other plans of the same building, floor and part, and the door schedules that name no other one.

**The AI may fail.** Where it is not there, does not answer in time, or answers what makes no sense twice, those drawings stay unnamed and are asked about; the run ends with its record all the same.

**The AI's word alone drops no drawing with rooms.** What it calls a detail, a section or a picture, and that names two rooms or more the way a plan does (the bare name, and in no table), is asked about. A table: most of its words stand in columns.

A page with three titles or more and no drawing, or only a table the AI calls "other", is a list of the job's drawings, not a sheet whose plans we lost.

**One key** names a floor everywhere: storey, building, part (`plan_choice.Floor`), each written one way ("Plot 01" is "plot 1"). "Sheet 1 of 4" is no part of a building; two sheets of one floor are its
parts, and sheets of the set that did not come are asked for.

**A floor with no plan** is one question (`_no_plan`): the floors the folder shows, less those measured, less those another question names. Whatever shows a floor counts: a plan that was left out, a ceiling plan, a
joist plan, a door schedule, a level printed on a section of that building, one part of a floor where its title counts two. A question about a drawing silences only the floors it names.

**2. The box** is the patch and 8 mm round it. Patches of a drawing:

- **Thick ink.** The page is drawn as a picture, its words painted out, and cut in 2 mm squares. Where 12% of the 6 mm round a square is ink, something is built up there: walls, hatching. One
  dimension line or a table's rule is less. Squares up to 8 mm apart make one patch. Ink is what is darker than the paper by 30 of 255; a drawing of 60 mm that shows only at 10 counts too, where no
  darker one lies. Two patches whose boxes lie over one another by a tenth of the smaller are one drawing. So lines and pictures, dark and pale, go one way.
- **The title block is not looked at**, nor the strip along the side or foot of the page it stands in, unless a drawing reaches into that strip: its title, a room of it, or its lines, which end 15 mm or more short of the page's edge.
- **One patch, one drawing.** A patch under 60 mm one way, with a room's name in it, close to a plan (a store) goes into its box. A larger one never does: it is a drawing with no name, so the
  AI names it or it is asked about. A large patch under the title of a schedule is the schedule only where it is a table; else it is a drawing with no name. Nor does a frame round three titles or more take one of them: it is a table of drawings, or several plans.
- **Checked from outside.** A room's name that stands outside every box, and in no table or list, belongs to a plan we cut. Where the lines round it hang together with a plan, or lie within 12 mm of it, the box grows
  to that side; never over another drawing. Two names or more that no lines join, on the sheet of a plan we measure, are a question; so are two on any sheet with no plan on it, where each is a bare name,
  not in a column of three and not in a row of words. One is a note, and so is a name within 45 mm of a box that says again a room in it.

**3. Titles.**

- **A file's name proves nothing.** Kind, storey, number and revision come off the page. A code printed on the sheet that also stands in the file's name is written down as its number where no label says it;
  the record says so, and no revision is settled by it. A sheet that a file is named after is not asked for as missing, but "QX-301" is not "QX/30".
  A short number ("A105") is a missing sheet only where the words by it say drawing, sheet, refer or see: doors have such numbers too.
- **A title is a name.** A line with a date, or with a word such as "added" or "amended", is a note of a revision; a name with a number behind it on the same line is a row of a table;
  "D. First Floor Garden Elevation" between C and E is a line of a list.
- **A title says all it names, and one place chooses** (`titles.said`). "<floor> plan" makes a floor plan whatever else is named: "Ground Floor Plan and Site Plan", "... with Roof Terrace", "... - New WC". The
  other words are kept (`also`). A word for another plan of the same floor ("- Steelwork"), or a plan of a section ("Ground Floor Section Plan"), is a doubt: such a plan goes behind a plain one, and alone it is asked about.
  Existing or proposed is the word next to the floor: "Proposed Rear Extension - Existing Ground Floor Plan" is existing. Words we do not know are a note in the reason of the only plan of a floor.
- **Two lines, one title.** "FIRST FLOOR" over "CEILING PLAN", "GROUND FLOOR PLAN" over "AS EXISTING": lines of one height, one under the other, are joined before anything is read, unless each names
  a kind of drawing itself.
- **The sheet's title fills in.** What a drawing's own title leaves out (storey, building, part, existing) the sheet's says. The sheet's kind and purpose hold for the drawings on it: "First Floor Plan" on a
  sheet called "Steelwork" is a steelwork plan. Not where the sheet names several kinds, a floor plan among them.
- **Two that differ are asked.** Where a plan's own title, its sheet's title and the level in its sheet number say different floors or buildings, and no other drawing of the sheet is of that floor, it is a question; the own title is believed meanwhile.
  Numbers that run ahead of the titles on two floors or more ("01" for the ground, "02" for the first) are a way of numbering, no question.
- **Whose patch.** A title names the patch beside it, one to one, and not one far to its side. All titles of a sheet stand on the same side of their drawings: the side that gives the smallest sum of distances. Of the
  patches left, one that is large (on a floor plan sheet the largest with rooms named in it, if any) takes the sheet's own title, where no title on the sheet says the same already.
- **What the AI may add.** It is asked about a drawing with no kind or no floor. Its answer fills what the printed words leave open and never changes them: an answer of another kind, or of a floor
  the title does not name, is not taken, and the drawing is asked about. A bare "plan" or "layout" with no floor by it ("Tree Protection Plan") says no kind yet. One plan alone under a title that names two floors is not shown to it. A drawing with no title of its own has only hints from its sheet; there the answer goes first.

**4. Storeys** are read in one place (`storeys.py`): titles, ceilings, sections, sheet numbers. The names of folders are not read. "Lower ground", "basement", "ground" and "upper ground" are four floors. "B4", "LG" and, in a sheet number, "02" are codes; a code that no list knows ("B0", "P1") names no floor, and the plan is asked about: never the likeliest floor. Then no other line of the sheet, and no answer of the AI, says which floor it is: what the sheet says stands beside it in the question. Of a run ("G to 2", "B1 to 3", "Ground to Level 3") every floor between is named. "Level 1", "L01", "Lvl 1" are
numbers ("Level 21.350" is a height, "L41/12" a clause of a specification), and one numbering holds for the job: a title that says both ("Ground Floor - Level 0") settles it, and one in ten that says otherwise is a misprint; else level 0 is the ground, where the job has a level 0, a level below it, or a floor called ground. With none of
these, or with titles that disagree, "level 1" keeps its own name. A sheet number built the ISO 19650 way says building and level where the title does not.

- **The title block's values** (`title_block.py`). A value is the nearest text in its label's own cell: never one that stands under or behind another label. A turned block is read along its own reading.
  A revision has three results: read ("C02", "B 12/03/24"), an empty cell (none yet, the first of all), or something printed there that we cannot read ("1.2", "For tender", a date), or no such cell at all:
  that is in no order with any, so it is asked. In a table of revisions the latest row counts, whichever way it runs.

**5. Revisions** (`revisions.py`). A sheet is an old one only where another with the same number, read by its label, names every drawing found on it and every schedule: the same kind, floor, purpose, status, building and part. Then nothing is lost with it;
a floor that only a line of a note names is asked about if it has no plan.
Where a drawing has no name, or none names a floor ("Details"), most of the ink must be in the same places too. The same number and other content is another sheet: the number read can be the job's. A number found only by the file's name proves no revision.
Letters are ordered among letters, numbers among numbers, S before P, T and C. The latest stays, and the others are left out, listed. Three questions are left:

| What is there | Question | Meanwhile |
|---|---|---|
| two that no rule puts in order, one with a revision printed that we cannot read, or one revision twice with other words or ink | which is the latest | the one that shows most |
| the same title, number and an order, but no floor named and other ink: a new door schedule, or that of another floor | is it an old one | both are kept |
| the same floor on both, and other things on the older one | which plan to measure | the later one |

The same page twice (the same words within 2 mm, and ink that differs in no more than one 2 mm square in a thousand) is one, no question.

**6. Scale check.** Printed dimensions first:

| What the dimensions say | Scale used | Question |
|---|---|---|
| a clear share of them fits one scale, and it is the stated one | that one: `checked` | none, whatever the paper |
| the same, and none, several or another is stated | that one: `from the dimensions` | none; the record says what the sheet states |
| nothing clear, or no dimensions | the stated one: `stated` | yes: not checked; and, if so, that the page is not of the size the sheet states |
| nothing clear, nothing stated | none: the floor is not measured | yes |

A dimension fits within 1%, or falls short by the same bit of paper as at least half of them (lines that stop short of the walls). A clear share is 3 or more, 15% of all, and twice as many as fit any other scale; to believe another
scale than the stated one, or one nobody uses, 5 and half of all.

**Ceiling plans** are chosen by the same code; one that does not say its floor is a question. The reader takes one a floor, so two that nothing tells apart, or a ceiling plan in parts, are a question.

**Which plan is measured.** For each building, storey and part of a floor, the best purpose: a plain, general or partition plan first; then furniture, finishes; then fire; then services; last a plan of
one flat or one room. A proposed plan goes before an existing one. A plan of the whole floor goes before plans of its parts, its flats or its houses. Of those that are still level, one drawn at 1:25, 1:20 or larger is a detail and goes last; one whose floor only the AI saw goes behind those whose words say it; then one that names its rooms goes first
(an engineer's does not), then the one with more printed dimensions, and a question says so. Foundations, roofs, joists, demolition and site plans are never measured for rooms. The building is taken from the sheet number only where one maker's
sheets have two buildings in theirs.

**A detail taken for a floor** shows in its real size: a plan under a third of the largest plan of the job, or under 10 m2, is a question.

**Questions.** One a cause, showing every place; no limit on their number, none needless, none twice (Florin, 27 Dec). A question goes away only where code settles it for certain. Each has an id, the stage, what is unclear, the choices, what it
changes, what we did meanwhile, and pictures. Nothing waits for an answer (P276): a floor goes ahead with its question unless its box, storey or scale is not known at all.

## 2. The scale of every drawing

**Purpose:** never measure on a drawing whose scale is only what the sheet says. Seen: elevation sheets that state
one scale and are drawn at twice that size.

**This step depends on work that is not built.** Checking a stated scale needs dimension marks: a line, its ticks,
its text, the span it measures ([bim.md](bim.md#variation-stage-by-stage), stages 2 and 3). Today the reader has
number rows only, and they were wrong on real plans. So the check comes late in the build order, and until it is
built a drawing is measured at its stated scale, said so, as the one-sheet reader does today.

How a drawing's scale is known is one of five words, kept in its row:

| How known | When | What is measured on it | The drawing's question |
|---|---|---|---|
| `checked` | dimension marks agree with a scale source within 1% (plans: horizontal marks; elevations and sections: vertical marks, or two printed levels against the distance between their lines). Where the stated scale fails this, the scale is the one the marks give and the row keeps both | `scaled` | only where the stated scale was wrong |
| `given` | the scale is in a hand-given drawing list (build steps 1 to 8), or an estimator answered the job's question below | `scaled` | none |
| `stated` | a scale is printed, and no check is possible yet (the check is not built) or no mark can be read on this drawing | `scaled` | one: "scale stated, not checked" |
| `from the plan` | no scale is printed that code can read (lettering drawn as outlines, a picture). The building's overall width on this drawing, in paper mm, against the same width on a plan whose scale is `checked` or `given`. Accepted only when the ratio lands on a standard scale (1:20, 1:25, 1:50, 1:100, 1:200) within 2% | `scaled` | one: "scale taken from the plan's width" |
| `none` | none of the above | nothing: what the drawing would give is `missing` | one |

A `stated` scale is the weak one: it is what failed on the work jobs. Once the check is built, a drawing that could
be checked and was not is a fault, and `stated` is left only for drawings with no readable mark.

- **A job where no plan has a scale** (every plan's lettering drawn as outlines, or picture pages): every drawing
  is `none` and nothing is measured. The job gets one question that an estimator can answer in a minute: "give one
  known dimension on drawing D". With it, that drawing's scale is `given` and the rest follows.
- **Plans at different scales** (a ground plan at 1:50, an upper plan at 1:100) are no trouble: everything after
  this step is in sheet metres.

## 3. The walls of every storey

**Purpose:** one set of outside walls for each storey that has a floor plan. Tracing only the ground floor missed 48
to 200 m of upper wall a job (first floors set back over a garage or a wing; an upper outline longer than the
ground one).

**The same front half, once per floor plan.** Each floor plan box is a `Drawing`. Every finder runs on it, the
resolver merges and ranks, the drawing expert labels every candidate by id, code measures, exactly as on one sheet.
There is one drawing expert conversation for the job, so what it learns on the ground plan holds for the upper plans.

### Wall labels

| Label | Offered to the BIM model validator | In the run report |
|---|---|---|
| outside wall | yes, `external` | |
| inside wall, not a wall | no (out of scope here) | |
| party wall | yes, `external`: it is on the ring and the floor cannot close without it | listed with its id and length: "party wall: held, not an outside face". The BIM model can hold its type and status (W1.228); which quantities leave it out is not decided (question 6), so until then they leave it out by this list |
| existing wall | the same | listed: "existing wall: held, not new work" |
| pier | no. A pier or nib is not a wall of the ring; the ring is walked without it | listed with its measured faces and length; one grouped question. Holding piers in the BIM model is not designed |

### Putting an upper plan in the ground plan's frame

Each plan is in its own box, so its walls are in its own frame. They are moved into the ground plan's frame so that
code can say which wall stands on which.

| Evidence, in order | How | Accepted when |
|---|---|---|
| grid lines with the same tags on both plans | code matches the tag texts and their lines | two crossing grid lines match |
| wall lines | the shift (no turn beyond the main angle) that lays the most upper outside wall length on ground wall lines, within 50 mm | at least 60% of the upper outside wall length lies on ground walls, and the next best shift lays at least 10 percentage points less |
| neither | the storey is "not placed" | never: a question |

- **What the frame is used for:** which upper wall stands on which lower wall, and which stretches are set back; the
  parts (step 4); tying elevations to walls (steps 5 and 6).
- **What it is not used for:** lengths. A storey that is not placed still has every length and still closes as its
  own loop. What it loses is in step 4.
- The numbers above are first values. Each goes into the [rules register](rules-register.md) when it is built.

### A wall no finder offers

Seen: an outside wall that is one sliding door from end to end. No line and no fill says "wall", so no finder offers
it and the ring is open. The prototype kept the AI's traced length. The design does not.

```mermaid
flowchart LR
    lab1["the C candidates are labelled"] --> walk["code walks the ring of the<br/>outside, party and existing walls"]
    walk --> open{"open between two wall ends?"}
    open -- "the ends face each other on one line" --> g1["one gap candidate G:<br/>the straight join"]
    open -- "their lines meet at a corner" --> g2["two gap candidates G:<br/>each end to the corner point"]
    open -- "neither" --> q0["no candidate: a question;<br/>the storey stays open"]
    g1 --> lab{"the drawing expert labels each G"}
    g2 --> lab
    lab -- "wall line through an opening" --> th{"its neighbour on the same line<br/>has a measured thickness?"}
    lab -- "open side, or not sure" --> q1["no wall; a question;<br/>listed with its length"]
    th -- "yes (one line: both neighbours agree, 10 mm)" --> w["a wall: axis between two measured ends;<br/>faces drawn at the neighbour's thickness"]
    th -- "no, or the two disagree" --> q1
    w --> k["and an opening candidate K<br/>over the whole wall (step 6)"]
```

- **Ask, then add.** Gap candidates are made from the labelled candidates, before anything is offered to the BIM
  model validator. Code does not need a refusal to see that the ring is open.
- **The length is code's**: the distance between two measured wall ends, or from an end to the point where the two
  wall lines meet. The AI chose a label; it gave no number.
- **The faces are a marked guess.** Nothing draws this wall's faces. They are drawn at the neighbour's thickness,
  and the wall's face points carry basis `assumed`, with a question ("a wall nobody drew: faces from the wall beside
  it"). On one line with two neighbours that disagree, there are no
  faces to draw: no wall is offered.
- **A corner is two walls**, one on each line, each with its own neighbour's thickness.
- **The opening in it.** A wall with no drawn faces has no gap for the opening finders to see. So a gap candidate
  labelled `wall line through an opening` also makes one opening candidate K over the whole wall: offset 0, width
  the wall's length, both code's. Step 6 labels and sizes it like any other. So the sliding door is an opening in
  that wall, and the BIM model accepts an opening as long as its wall.
- **Not offered is not forgotten.** A gap labelled `open side` or `not sure`, or refused for thickness, is listed in
  the run report with its length.
- A tile where the expert sees a wall that code did not propose stays a question ("missed here"), as designed.

<a id="faces-on-one-drawn-line"></a>
### Faces on one drawn line (built, W1.239)

The AI's trace of a wall gives two rough faces: they say which wall is meant. Code then measures them on the page's lines. Until W1.239 it
fitted one line through everything drawn near the face. A door-frame stub, a line crossing the wall, or an 80 mm and a 100 mm partition
end to end pulled that fit, so the two faces came out leaning and `faces-parallel` refused the wall. None of the walls looked at tapers.

This shows how a traced wall's face is measured. A strip that code found keeps the faces its finder measured: it is not measured again and
not cut at a step, only moved out to its plaster line (below).

```mermaid
flowchart TD
    rough["a traced wall's rough face"] --> lines["the lines drawn along it,<br/>each put together from its pieces;<br/>a line that crosses it is left out"]
    lines --> pick["the nearest line that covers at least<br/>half as much as the best one beside it:<br/>so a stub does not win"]
    pick --> step{"does it stop for good, and another<br/>start there, 5 to 25 mm to the side?"}
    step -- "no" --> one["one wall, each face on<br/>one drawn line"]
    step -- "yes, on either face" --> cut["cut there: two walls, end to end,<br/>each with its own thickness"]
    one --> settle["settled, then offered"]
    cut --> settle
```

- **No check moved.** `faces-parallel` and every tolerance of the BIM model are as they were. A wall drawn tapering is still refused.
- **A window or a door is no step.** The line that stops goes on past it, so the wall stays one.
- **A step over 25 mm** (`TYPE_THICK_M`) is a pier, a lining or another wall, not a step of this one: no cut.
- **A short line takes the direction of the longest line of the same face**, when that moves its own ends by no more than 0.02 mm on paper. Run
  on over a long wall, a short line's rounding would lean.
- **The plaster of a found strip** (`moved_out`): the strip's face moves out to a line drawn along it within 0.7 mm on paper, when the plaster
  covers at least 40% of the face. On a surveyed plan that line is drawn in pieces, some 2 mm apart, and no one piece covers 40%. So pieces that
  all lie within one 5 mm band count as one place, and the face goes on the longest of them.
- **Why 5 mm is right for that.** 5 mm is `STEADY_M`: how far the BIM model lets a wall's thickness run and still calls it one thickness.
  The only thing the plaster line decides is where the wall's face is, so its thickness. Pieces within one 5 mm band give thicknesses the BIM model
  calls the same, so they are one face to it. Pieces more than 5 mm apart would be two thicknesses, and are never added up. The face
  still lies on one drawn line, never on an average.
- **Limits.** Too few or wrong lines still give no answer: a face with no line near it is `not measured`. The ends of a wall are still found by the
  scratch reading. The BIM model holds no curved wall.

<a id="one-wall-of-layers"></a>
### One wall of several layers (built, W1.266, W1.267)

An outside wall is often drawn as layers: an outer leaf, insulation or a cavity, an inner leaf. Code finds each filled or hatched layer as a strip of its own, and the AI calls each one "outside wall". It should also trace the whole wall; where it does not,
one layer alone was held, and the rooms behind ran into each other through the rest of the thickness. This step makes the one wall from the layers. Used today by the rough [rooms reading](../results/inside.md#result-of-layered-walls), just before
[pieces and traces are settled](#pieces-and-traces-settled). No AI call.

```mermaid
flowchart TD
    strips["strips code found that the AI<br/>calls an outside wall, by id"] --> beside{"side by side: parallel,<br/>160 mm apart or less,<br/>along 80% of the shorter one?"}
    beside -- no --> own["walls of their own, as before"]
    beside -- yes --> need{"did the AI's traces leave<br/>one of the layers standing by itself?"}
    need -- no --> traced["the AI's trace of the whole wall stands;<br/>nothing is joined, nothing is asked"]
    need -- yes --> between{"does an inside wall<br/>stand between them?"}
    between -- yes --> ask["a question; nothing is joined"]
    between -- no --> lie{"does each layer stand beside the next,<br/>not half on it?"}
    lie -- no --> ask
    lie -- yes --> long{"do they run together along<br/>80% of the longest one?"}
    long -- "no: where does the<br/>thicker wall stop?" --> ask
    long -- yes --> thick{"600 mm or less in all?"}
    thick -- no --> ask
    thick -- yes --> one["one wall, from the outermost face<br/>to the innermost one"]
    one --> settle{"settled last, after the AI's own traces:<br/>would it have to move more than 25 mm<br/>on to a trace of the same wall?"}
    settle -- yes --> ask
    settle -- "no: a layer in it gives way,<br/>a trace is only filled up" --> add["offered to the BIM model validator"]
```

- **What makes parallel lines one wall.** Three things together: the AI calls each strip an outside wall; code finds them side by side; nothing the AI calls an inside wall stands between. Lines alone never make a wall.
- **Which face is the room's.** The outermost line of the last layer on the room's side; the open air has the outermost line on the other. Both are faces of strips, measured on drawn lines; no face is worked out from a thickness. Which side the room is on is not decided here: the empty
  space that touches a face is.
- **When it is a question.** An inside wall between two layers; two strips that lie on each other by more than half of the thinner one, neither inside the other, for that is one layer read twice, not two layers; a layer that runs along less than 80% of the longest one, so the wall is thicker on a stretch nobody has said; layers that make more than 600 mm; a trace of the AI's of the same wall on other lines, more than a drawn line (25 mm) away. Then nothing is joined, the strips are held as before, and the question names them.
- **A layer in pieces is one layer,** over one unbroken stretch (pieces a join, 10 mm, apart at most, `JOIN_M`): pieces on the same two lines are counted together, whichever layer they are of. Where every layer stops, at a window, the wall is parted: one wall on each side, and each side is looked at by itself. A layer that runs on under the window holds the stretch together.
- **Its ends.** Layers stop at different places in a corner. Ends no further apart than the wall is thick are one end, at the longest layer; [the settling](#pieces-and-traces-settled) stops it at a wall it runs into. Further apart, the wall ends where the first layer does.
- **One wall of layers leaves the rest of the floor alone** (W1.267). The strips and the AI's traces settle first, as on a floor with no layers. Then only the joined walls are settled against that result, and each trace that runs into one stops at it. The result is not settled against itself again, for a second settling can move what the first one left. What gave way in any of these steps is listed.
- **The AI's own trace of the whole wall comes first.** No trace gives way to a joined wall: it fills only what the traces leave open. Where the traces left no layer standing alone, for more than a scrap in a corner (600 mm), nothing is joined and nothing is asked.
- **Where the limits come from.** 160 mm, 80% of the shorter and 600 mm are the [leaf pairing](bim-reader.md#rules-and-tolerances-first-values-set-before-any-finder-each-goes-into-the-rules-register) of the drawing reader's design, written on 18 Dec, before any of these floors was read for rooms; its least gap of 40 mm is left out, for layers may touch. 600 mm is also the most the BIM model takes for a new outside wall (`THICK_M`); an old wall may be thicker there, never here. Parallel is `PARALLEL_DEG`, the same
  line `TYPE_THICK_M`; more than half is `SHARE`, as for [one wall read twice](#pieces-and-traces-settled). The 80% of the longest one is the same number, used the other way round. None comes from a wall on a firm's sheet.
- **No check and no tolerance of the BIM model changed.** The wall is offered like any other and may be refused.
- **Limits.** A layer no finder finds, or the AI does not call an outside wall, is not in the wall: a lining, a render line. A wall in layers with only one layer found is held by that one. Layers of a curved wall are not joined. A question about layers marks no room: the rooms beside are as sure as the strips they rest on, as before (P304).

<a id="pieces-and-traces-settled"></a>
### Pieces and traces settled (built, W1.237)

Where the AI traces a wall that code found in part, the two are one wall read twice. Offered one after the other, the second is
refused (`no-crossing`), and the doors and corners it would have filled stay open. So plain code settles them first. Used today by the
rough [rooms reading](../results/inside.md#result-of-the-settling); the drawing reader proper has no traces, but its leaves need the same step.

This shows where the step sits and what it decides.

```mermaid
flowchart TD
    found["pieces code found,<br/>measured on drawn lines"] --> same{"same direction, and more than half<br/>of the thinner one's thickness shared?"}
    trace["walls the AI traced, each face<br/>measured by code on drawn lines"] --> same
    same -- "no: side by side, end to end,<br/>or at an angle" --> two["two walls: both stay"]
    same -- "yes, as thick as each other" --> fill["the piece keeps its measure; the trace<br/>fills the rest, on the piece's lines"]
    same -- "yes, the piece is thinner<br/>and inside: a leaf" --> whole["the whole wall stands,<br/>on its own two faces"]
    same -- "yes, anything else" --> own["the piece stays; the trace fills<br/>what it does not cover"]
    two --> stop["a trace that ends inside a wall<br/>it meets stops at its near face"]
    fill --> stop
    whole --> stop
    own --> stop
    stop --> scrap["a found piece that is wholly in the thickness of<br/>a longer trace, across it, gives way"]
    scrap --> add["each wall offered once to<br/>the BIM model validator"]
```

- **It decides nothing the BIM model checks.** Every wall is still offered and may be refused; no check and no tolerance changed. A
  strip whose own shape the BIM model refuses takes no part, and is offered as it is, to be refused and listed.
- **This step takes no number from the AI.** A trace's faces are measured on drawn lines before it; an end with no line there comes in as traced
  ([the known exception](#known-exception)). Here faces are only cut at a piece's
  end, or moved on to the piece's line.
- **Nothing goes in silence.** Each piece or trace that gave way, or was cut or stopped short, is listed with the one it gave way to
  (which may itself give way to another: then it has its own entry). Rounding (`EPS`, 1e-9 m) is no move and is not listed (W1.238).
- **A scrap in a corner costs no wall** (W1.248). A found leaf often runs on through the corner of its wall. Once the leaf gives way to the whole wall, what sticks out is left, across the wall that runs through the
  corner; the BIM model then refuses that wall whole (`no-crossing`). So a found piece all of which is in the thickness of a longer trace that runs another way, but for a join (10 mm), gives way to it and is listed. A piece that comes out of the
  wall by more stays.
- **A new wall held with its type never gives way.**
- **A trace that runs right through a wall** and out on the far side by more than a join (10 mm) is not touched: the BIM model refuses it.
- **Limits.** Two found pieces that lie on each other are not settled (seen: two leaves of one wall that lap once each is moved out
  to its plaster line). A leaf gives way before the whole wall is offered; if that is then refused for crossing another wall, neither is held
  (P282).

<a id="ends-run-on"></a>
### Ends run on (built, W1.246)

The AI traces two walls that meet, and code measures each on its own drawn lines. The end of one can then stop a slit short of the other: more than the 10 mm the BIM
model calls a join. Two rooms run together through that slit, though the drawing shows a corner. The AI is already asked what stands in the gap at every free wall
end, and it says "already closed". This shows what code does with that word. Used today by the rough [rooms reading](../results/inside.md#result-of-ends-run-on).

```mermaid
flowchart TD
    free["a wall end that touches nothing"] --> near{"another wall within 50 mm,<br/>straight on along its own faces?"}
    near -- "no" --> stays["the end stays: a gap like any other"]
    near -- "yes: the nearest one" --> word{"the AI's word for the gap at this end,<br/>and at the other wall's end if that stands free<br/>there and its gap leads back to this wall"}
    word -- "all 'already closed'" --> way{"is the way clear: no third wall in it,<br/>and the wall it meets spans the whole end?"}
    word -- "one missing, or they disagree" --> ask["the end stays: a question"]
    word -- "a door, a screen, open" --> stays
    way -- "no" --> ask
    way -- "yes" --> run["both faces run on, each on its own line,<br/>to the side of that wall; how far is listed"]
    run --> offer["offered to the BIM model validator"]
```

- **Why 50 mm.** It is the thinnest wall the BIM model holds (`THICK_EXISTING_M`, `THICK_INSIDE_M`), not a new number. In a narrower gap no wall can have been missed, so nothing is
  covered up by closing it. No opening is that narrow either: a door, a hatch, a duct slot or a riser is wider than the thinnest wall. A movement joint is often narrower, some
  10 to 25 mm, and is filled: the wall is measured through it, and no room runs through it. A gap of 50 mm or more may be any of these, so it stays open whatever the word.
- **What our measuring leaves is smaller at the common scales:** half a millimetre on paper is 25 mm at 1:50 and 50 mm at 1:100. At 1:200 it is 100 mm: such a slit is not closed.
- **The AI gives only the word.** Code finds the wall, its side and the distance.
- **Only the end moves.** Each face stays on its drawn line, so no thickness and no face position changes. At a slope one face runs further than the other, and may run further than
  50 mm: then it must land on the other wall, not in the open beside it.
- **The words of two ends.** At a T one end is free, and its word alone decides. At a corner the end of the other wall may stand free too. That end's word was given for the gap straight ahead of
  *it*. Where that gap leads back to this wall, it is the same slit: both words count, and where they disagree, or one is missing, it is a question. Where it leads elsewhere, to a wall far away or to none, it is no word on this
  slit, and the first end's word decides, as at a T (W1.248).
- **Nothing goes in silence.** Each end moved is listed with its wall, the wall it meets, where it was, where it is now and how far (`ends_run_on`), with the total length added. The wall's source
  says it too. Each end asked about is listed with the reason, and is a question.
- **A new wall held with its type keeps its end:** it is asked about. Drawn cases only: none of the 18 saved readings holds one.
- **No check and no tolerance changed.** Every wall is still offered and may be refused.
- **Limits.** A corner where each wall misses the other's line, by a slit both ways, is met by neither end and stays open. A pier no wall holds is not run on to.

<a id="gaps-left-open"></a>
### Gaps left open (built, W1.250)

The AI may call a gap "already closed" that no code step closes: it is wider than the 50 mm a wall may be run on, or no wall stands ahead. Such a gap once joined a bathroom and a hall with nobody told. This step asks. Used today by the rough
[rooms reading](../results/inside.md#result-of-no-silent-gap), once the walls, piers and edges are held.

```mermaid
flowchart TD
    said["a gap the AI calls 'already closed',<br/>not run on to a wall"] --> shut{"does something held close it:<br/>a wall or a pier fills it,<br/>or an edge runs along it?"}
    shut -- "yes" --> none["nothing"]
    shut -- "no" --> ask["a question, by the gap's id"]
    ask --> fits{"each space it runs through:<br/>does its printed area fit within 5%?"}
    fits -- "yes" --> sure["the room stays sure"]
    fits -- "no, or none printed" --> marked["the room is held as assumed"]
```

- **Open means:** a stretch of the gap's line longer than a join (10 mm) with the same space on both sides. A pier with a way past it leaves the gap open. Where no wall stands ahead, the space at the wall's end is the one it touches.
- **Nothing is closed here,** and the 50 mm does not move. The AI's word is kept in the question.
- **The 5%** is the number of the BIM model's `room-area`, not a new one.
- **Outside every space** the gap is still asked about; it marks no room.
- **Limit.** A gap with no word at all is asked about only where a wall stands within 50 mm ahead.

<a id="second-space"></a>
### Signs of a second space (built, W1.265)

A WC behind a thin screen, or a stair beyond a store, once stood inside a room held as sure, with nobody told: no wall is held between the two, and the second one has no name. This step asks. It parts nothing and adds no wall. Used today by the rough
[rooms reading](../results/inside.md#result-of-a-second-space), as the last thing before the rooms are offered. No AI call.

```mermaid
flowchart TD
    room["a space with one name in it"] --> thin{"a thin wall drawn right across it,<br/>nobody holds it, and<br/>a door shuts in a hole of it?"}
    room --> same{"a door in a held wall,<br/>this same space on both sides?"}
    room --> flight{"stair treads drawn across it,<br/>and its name is not a stair's?"}
    thin -- yes --> deep{"0.7 m or more of floor<br/>on both sides of the door?"}
    deep -- "no: a wardrobe" --> none["nothing"]
    deep -- yes --> ask["a question; the room is held as assumed"]
    same -- yes --> ask
    flight -- yes --> ask
```

- **A door where no wall is held.** The lines from side to side are those of [glass screens](#glass-screens); the door is found as [any inside door](#inside-doors) is, with the same limits: beside the line, along it, and the line not drawn across the leaf. A door that shuts in a held wall is that wall's.
- **15 mm.** A wall drawn thinner, or as one line, gives no sign: it is glass, or the edge of a bath. Shower glass is about 10 mm or less.
- **0.7 m.** Clothes hang about 0.6 m deep, so a front with less floor behind it is a wardrobe's. This and the 15 mm are our own judgement of what these things are, not a size off a firm's sheet.
- **Treads.** Three goings or more, one after the other, alike within 10 mm, each from side to side, 220 to 400 mm: the least for a private stair and the most for any, in Approved Document K, table 1.1. Lines as far apart the other way too are tiles.
- **A printed area that fits does not clear it,** unlike a [gap left open](#gaps-left-open): it says how large the whole is, not that it is one room.
- **A space with no name, or with two,** is a question already, so no sign is asked about there.
- **Weighed, not built: a line as thick as a screen with no door in it.** It would ask about 20 / 23 of the 263 / 267 sure rooms with one name on the known floors.
- **Limits.** A framed shower screen, 15 mm or more, with a hinged door asks too. Not seen: a second space with a folding or sliding door, one with a front drawn as a single line, a front that turns a corner or ends on nothing; a flight that does not reach from side to side, as in an open hall; a break line alone. Boards as wide as a tread look like a flight.

<a id="outside-corners"></a>
### Outside corners (built, W1.247)

The BIM model judges whether a floor's outside walls close by their middle lines: at every corner two of them must end at one point (`walls-close`). A drawing is read another way: one wall runs
through the corner and the other stops at its side, so their middle lines end half a thickness apart. This step runs both to one point. Used today by the rough
[rooms reading](../results/inside.md#result-of-outside-corners), after the ends are run on and before the walls are offered.

```mermaid
flowchart TD
    walls["outside walls, their ends run on"] --> scrap{"a wall, found or traced, in the thickness of a longer<br/>outside wall, and covered by the walls<br/>once their corners are made?"}
    scrap -- "yes" --> out["not offered; listed with the wall that covers it"]
    scrap -- "no" --> meet{"how does each end meet<br/>the other outside walls?"}
    meet -- "one wall's end, 30 degrees or more off" --> guard{"would the BIM model then refuse a wall<br/>for lying on an inside wall?"}
    guard -- "no" --> run["outer faces run to where they cross, inner faces too:<br/>both middle lines end at one point; how far is listed"]
    guard -- "yes" --> loose
    meet -- "one wall's end, in line" --> line["nothing moves; a middle line that steps<br/>by more than 10 mm is listed"]
    meet -- "none, two or more, or the wall runs on past it" --> loose["nothing moves; listed with the reason"]
    run --> offer["offered; after the rooms the storey is closed"]
    line --> offer
    loose --> offer
    offer --> closes{"walls-close"}
    closes -- "refused" --> ask["a question, naming the open ends"]
    closes -- "accepted" --> check["the first double check of the floor:<br/>inside of the ring against rooms and inside walls"]
```

- **No face leaves its line.** Only ends move, so no thickness and no face position changes, and what two walls cover together at a square corner stays the same.
- **No length or area is added over what is drawn.** The wall read through the corner gives up half the other's thickness; the one that stopped gains half of its. The tests draw a box, a box with walls of two
  thicknesses and an L, work out the middle line and both face lengths by hand, and find the same from the walls held: length, face area and gross area.
- **The BIM model's own rule says when an inside wall is in the way** (`no-crossing`, asked as it is). Seen on F-009: an outside wall that carries on as an inside one of the same thickness.
- **The 30 degrees** is the number of [ends run on](#ends-run-on): nearer than that in direction, where two lines cross moves far for a small error in either.
- **A scrap** is any outside wall that is not new, found or traced: a strip found inside a wall, or a short jamb traced where a longer trace covers it. "In the thickness" is within 10 mm of it (`JOIN_M`) and within the BIM model's 5 degrees for walls that run beside each other. A short wall in line with a longer one that nothing covers stays.
- **Nothing here closes a ring by force.** A nib past a corner, a garden wall at one, a step, a missing wall: the ends stay as read, and the BIM model refuses to close the storey.

<a id="open-lines"></a>
### Open lines and edges along a wall (built, W1.244, W1.245)

Where the AI says a gap is "open between rooms", code draws a line from the wall's end straight ahead to the next wall. Where the gap is only a nib inside one
room, that line cuts the room in two, and one half has no name. This shows how code decides. Used today by the rough
[rooms reading](../results/inside.md#result-of-the-open-lines).

```mermaid
flowchart TD
    line["an open line, cut where the space<br/>on either side of it changes"] --> named{"a space with no printed name on one side,<br/>a named room with a printed area on the other?"}
    named -- "no" --> stays["the line stays"]
    named -- "yes" --> alone{"does the named room fit<br/>its printed area alone?"}
    alone -- "yes" --> stays
    alone -- "no" --> both{"do the two together fit it,<br/>and has neither another<br/>it would fit with?"}
    both -- "yes" --> gone["that stretch of the line goes:<br/>one room"]
    both -- "no" --> stays
    stays --> check{"each room beside it: is an area or size<br/>printed for it?"}
    check -- "yes" --> area["the BIM model's room-area check:<br/>agrees: held as sure;<br/>disagrees: held as assumed"]
    check -- "no" --> mark["held as assumed (W1.245);<br/>one question for each line"]
```

- **"Fits" is `room-area`'s own 5%,** read from the BIM model's checks. No check and no tolerance changed, and every room is still offered and may be refused.
- **Only the printed area can take a line away.** Beside a room with nothing printed the line stays, right or wrong. A line between two named rooms stays,
  also where both areas say it is in the wrong place: `room-area` then marks both rooms.
- **One room, one space.** Where a space would make two rooms whole, or two spaces would each make the same room whole, nobody knows which: every line stays.
- **So the printed area is used up there.** A room made whole this way fits its print because the print chose it. A wrong pair could fit by chance.
- **A room that rests on an open line, with nothing printed to check it, is held as assumed (W1.245).** Where the line stands is a judgement, not a drawn wall. A printed area that
  agrees clears its own room only: 5% of a large room can be much of the small one beside it. An open line that lies along a held wall all the way marks nothing.
- **One question for each open line,** naming every room beside it. It also says what is sure: the area of all the rooms joined by open lines, together, where
  every other edge of theirs is held and none is assumed. No area is called sure where another side is open to no closed space, or where one of these rooms does not fit its printed area. The
  BIM model's own assumed basis and questions are used; a room with two such lines points to one of the questions, and both name the room.
- **An edge that lies along a held wall names that wall.** An open line, an assumed line or a pier's side may run along a wall's face or end, within the 10 mm of
  `room-edge`. That stretch is offered as the wall's face or end, the rest as it was. The outline keeps its shape.
- **Nothing goes in silence.** The stretches taken away are listed in the run (`open_stretches_gone`).
- **Limits.** Only a room and one nameless space are tried at a time: where neither of two nameless spaces makes the room whole by itself, it stays cut, and marked.

<a id="two-looks"></a>
### The AI is asked for whole walls, then looks again once (W1.242)

Rough, in the rooms prototype (`proto/w1232/`), not in the drawing reader. This shows the two questions and what code does between them.

```mermaid
flowchart TD
    find["code: the finders' strips H1 ...,<br/>each shaded from end to end"] --> one["first look (the AI): labels each strip;<br/>traces the whole wall where a strip is one<br/>layer or one stretch, and walls with no strip"]
    one --> build["code: measures every trace, settles,<br/>offers walls and rooms to the BIM model validator,<br/>runs the floor check"]
    build --> open["code: what is still open, with ids<br/>A: spaces and rooms; E: wall ends;<br/>and the walls not held, with the reason"]
    open --> two["look again (the AI), once: an answer for each id;<br/>a new trace, a trace replaced or dropped,<br/>a label changed; or 'nothing there'"]
    two --> again["code: a new, empty BIM model;<br/>the whole job is offered again"]
    again --> left["still open: a question"]
```

- **The rule is [look again](#look-again-the-whole-job-is-rebuilt)'s:** the same candidates, labels changed or walls repaired, a new BIM model. It uses
  one round of the three: whoever runs it runs it once; no code counts the rounds. Round 1 stays on disk beside it, with what was shown and what was answered.
- **What the AI is shown:** the plan, the walls held, the rooms held (shaded), the open places, and for each wall not held the rule that refused it. The
  names listed are the ones code read. It is shown no count and no number of rooms to expect.
- **A trace is a position to look near**, not a measurement: code finds the drawn lines
  ([faces](#faces-on-one-drawn-line); an end with no line there stays as traced: [the known exception](#known-exception)), settles ([pieces and traces](#pieces-and-traces-settled)) and checks as before. Nothing in those changed.
- **An answer is refused** when it names an unknown id or a word outside the set, or leaves out an open place: the script stops with the reason. No code in the
  repo asks again. In W1.242's runs the tester's own driver, not in git, ran a refused step once more, unchanged. A found strip the first
  look does not label is not offered, and the run lists it (P285).
- **Gaps and spaces that did not move keep their word** when `label.py` is given `--before`; only the others are asked about again.
- **The prompts** are files with a version: `proto/w1232/prompts/`. The first look is v2; v1 is the wording used up to W1.241.

Result on nine floors, three of them jobs never run before: [rooms](../results/inside.md#result-of-two-looks).

<a id="glass-screens"></a>
### Glass screens (built, W1.249)

A thin glass screen parts two rooms, but it is no wall the BIM model can hold: it is thinner than any (P272), and the first look is told not to trace it. So two rooms ran together. The BIM model has a place for it already: an
edge of kind `other` with the screen's id. This step finds such screens. Used today by the rough [rooms reading](../results/inside.md#result-of-the-fresh-run), once, after the look again.

```mermaid
flowchart TD
    room["a room held with two names or more,<br/>or larger than its printed area"] --> code["code: every straight line drawn across it,<br/>from side to side"]
    code --> ids["each one line S1, S2 ... on a picture;<br/>lines close together are one"]
    ids --> ai{"the AI, by id:<br/>glass screen?"}
    ai -- "not a screen" --> none["nothing"]
    ai -- "not sure" --> ask["a question"]
    ai -- "glass screen" --> edge["an edge down its middle:<br/>no wall, no thickness"]
    edge --> named{"a room named on both sides?"}
    named -- "yes" --> sure["both rooms measured as any other"]
    named -- "no" --> area{"does the room fit<br/>its printed area?"}
    area -- "yes" --> sure
    area -- "no, or none printed" --> marked["held as assumed, with a question:<br/>the glass may stand inside the room"]
```

- **Only where something says a side is missing.** Looked for everywhere, a shower's glass would cut a bathroom in two. A named room open to a space with no name, with no area printed, is not looked at: nothing on the sheet says a side is missing.
- **What code calls a line across:** it starts and ends within 50 mm of a side (the slit of [ends run on](#ends-run-on)). A hole in it is no wider than 2 m, two door leaves. Lines within 150 mm of the next are one screen; a band wider than 200 mm
  is a floor pattern. A line within 300 mm of the wall beside it all along cuts off no space, and one shorter than 0.5 m closes no way through.
- **The AI gives only the word.** Code has the place and the length.
- **Pieces of one line** are joined longest first: a piece joins the first line it lies on, both ends within 5 mm and within a degree. No rounded place or angle decides, so a nearly level screen with a door in it stays one line, and another line close by does not part it (W1.250).
- **Limits.** A curved screen, one that turns a corner, and one that ends on nothing are not found. Glass between a room and the open outside is not looked for: that space is no room yet. A screen's length and area are in no quantity (P272).

<a id="room-names"></a>
### Room names, areas and sizes (built, W1.240, W1.241)

The sheet's own numbers are the only second opinion on a room. Before W1.240 code read a name only straight above a bare area, so on most sheets
nothing checked a room. Used today by the rough [rooms reading](../results/inside.md#result-of-room-names).

This shows how a line of text becomes a room's name, and where its number comes from.

```mermaid
flowchart TD
    lines["the page's text lines: words, place,<br/>font, height, colour"] --> say{"what does the line say?"}
    say -- "a tag, a level, a dimension,<br/>a load, a note" --> out["not taken"]
    say -- "a name, a room number,<br/>an area, a width x length" --> label["lines printed under each other<br/>are one label"]
    label --> anch{"does a number, an area or<br/>a size stand with the name?"}
    anch -- "yes" --> name["a room's name; its style is<br/>the sheet's style for names"]
    anch -- "no" --> style{"a room word, written in<br/>the sheet's style for names?"}
    style -- "yes" --> name
    style -- "one of the two" --> unsure["unsure: listed with an id, asked about"]
    unsure -.-> ai["not built: the AI says<br/>which id is a room's name"]
    table["the sheet's room list:<br/>rows that end in an area"] -- "by number, or by a name printed<br/>once in both" --> name
    label -- "an area, tied to no name" --> lone["area read, no name:<br/>listed with an id and its place"]
    name --> check["the area to check against, with its source,<br/>to the BIM model validator: room-area"]
    classDef todo stroke-dasharray: 5 5
    class ai todo
```

- **Every number is the page's own text, and carries its source:** printed at the name; from the sheet's room list; calculated from printed sizes
  (width x length, multiplied by code); or summed, naming each part.
- **The style does the work.** A sheet writes its room names in one font, height and colour. The same words on an outside dimension
  string or in a note are written in another. With no area and no number on the plan, the style is the one most room words are written in.
- **A size under a lift, a shower or a stair is the product's**, not the room's.
- **Every line that holds an area is in one of three places:** tied to a name, a row of the room list, or listed as "area read, no name" (`A1` ...) with
  its text and place. That goes for the whole sheet, and also for totals, windows, a line with two areas, and an area code sees but cannot read ("12,5 m2").
  Those on the plan are asked about. An area is seen by its unit: a digit, then m2, m², sq m or sqm. One in square feet only, or with no unit, is not seen.
- **Names have no such rule.** A line with a room word that is a note, a title, or over six words is not listed when it holds no area.
- **A size code cannot read** ("3 x 4", with no unit) is left out; the name and the area beside it stay.
- **Number over the name, or under it:** what most of the sheet's labels with a number start with, the number or the name, is how this sheet writes.
- **A strength is no room number:** 7.3N, unless the sheet's own room list has it.
- **A drawing's title is no room:** it stands off the plan, or its last word is "plan" beside a storey word or a scale. "Open plan" is a way to lay out a room.
- **The name and the list disagree:** the number at the name stands, and the difference is a question.
- **Two rooms open into each other** are checked against both areas added up; with one of them not given, the space is not checked.
- **The words are data** (`room_words.json`): a new word is a new entry, no code.
- **Limits.** A row of the room list that no name on the plan matches is kept in the output, not asked about; one number with two areas in the list
  leaves its room not checked. A bare decimal printed with a name, such as a level, reads as the room's number. Text inside a picture is not read. An odd word or a short form with no area and no number stays unsure or unread (P284). Width x length is
  proved on cases drawn by code only: no counted plan prints one for a room.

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

## 5. Heights

**Purpose:** floor levels, storey heights and wall heads for each part, from the elevations and sections. With only
the ground plan and one section, 20 to 28 walls a run took a stand-in height (over 310 m2). With every elevation and
section read, 40 of 61 heights were printed numbers that code confirmed in the page's own text, and none was a
stand-in.

This shows how one height gets into the BIM model.

```mermaid
flowchart LR
    sheet["an elevation or section drawing<br/>(any scale from step 2 but none)"] --> lf["level finders (code, plug-ins):<br/>level marks L (a number text on a level line),<br/>vertical dimensions V,<br/>long level lines H (ground, floors, eaves, parapet)"]
    lf --> side["code: which side S of the building<br/>this drawing shows, and so which part<br/>each stretch of it lies in front of"]
    side --> pick{"the drawing expert picks by id,<br/>for each part and storey:<br/>floor, wall head, foot"}
    pick -- "a level mark or a dimension" --> pr["the number is the text item's,<br/>parsed by code: dimensioned"]
    pick -- "two level lines, nothing printed" --> sc["code measures between the lines<br/>at the drawing's scale: scaled"]
    pick -- "none here" --> none["missing, with a question"]
    pr --> agree{"code: the same height from<br/>two drawings agrees (10 mm)?"}
    sc --> agree
    agree -- "yes" --> st["StoreyIn (per part): floor_level, height;<br/>WallIn: height, foot_below"]
    agree -- "no" --> q["a question; which value is used,<br/>or none: the table below"]
```

- **Candidates come from code.** A level mark is a text item that parses as a level, tied to its line. A vertical
  dimension is a dimension mark turned upright (it needs the mark finders of step 2). A level line is a long line
  across the building's outline. Each has an id.
- **The AI picks ids.** For each part and storey it names which candidate is the floor, which is the wall head
  (eaves, wall plate or parapet) and, on a lowest storey, which is the wall's foot. It never reads a number out. In
  the prototype the AI read the number and code looked for it in the text; that check passed a small number such as
  0 too easily. Here the number is the text item's own.
- **Basis, decided by what `Basis` means** ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)):

  | Case | Basis |
  |---|---|
  | a printed level or dimension: a text item of the page | `dimensioned` |
  | a difference of two printed levels | `calculated` |
  | nothing printed; code measures between two lines the AI picked | `scaled`: it is measured off the drawing at its scale. Where that scale came from another drawing, the drawing's own question (step 2) stands beside it |
  | the drawing has no scale, or no candidate exists for this part and storey | `missing`, with a question |

  The reader never sets `assumed` on a height. A height is printed, worked out, measured by code, or missing.
- **Parts and heights in one pass, not a circle.** Step 4 makes the part candidates from the plans alone. Then, once:
  1. The expert picks for every part candidate.
  2. Where it sees two wall heads over one candidate (a one-storey wing taller than the block beside it, both
     under the same storeys), it answers `split at` with one junction id. The junctions are code's: the corners and
     wall ends of that patch.
  3. Code cuts that patch in two at the junction and numbers the two parts.
  4. The expert picks again for those two parts only. Nothing else is asked again.

  A part is split once at most. A second `split at` on the same part is a question.
- **Heights are differences on one drawing.** A storey height is one level less another on the same drawing, or one
  vertical dimension. Levels from two drawings are never mixed: seen, one elevation printing every level to a
  different datum while its storey heights stayed the same.
- **One datum for the BIM model.** `floor_level` is metres above the job's datum, and the BIM model compares it
  across storeys and parts. The datum is the lowest floor of the part with the most storeys: its `floor_level` is
  0.000, by definition. Every other floor level is built from differences, each read on one drawing:
  - a storey above in the same part: the floor below plus the storey height below;
  - another part's lowest floor: 0.000 plus the step between the two floors, read on one drawing that shows both; a
    drawing that shows the two floors on one line gives a step of 0.

  Where no drawing shows a part's floor together with a floor already tied to the datum, that part's `floor_level`
  is `missing`, with a question. Its storey heights and wall heights are still good, so its walls have areas. Its
  storey is still named in `close_storey(..., with_parts)`: the `floor-levels` check compares only levels that have
  numbers, a missing one waits, so the floor closes and the level carries its question. A printed level is never
  copied into `floor_level` as it stands.
- **When two drawings disagree** (beyond 10 mm) on the same height or step:

  | The two values | Used | And |
  |---|---|---|
  | one printed, one measured by code | the printed one | a question |
  | two printed, on drawings of different revisions | the later revision's | a question |
  | two printed, same revision or none stated | none: `missing` | a question naming both drawings and both values |
  | two measured by code | none: `missing` | a question |

  A third drawing does not out-vote: two printed values that differ are a fault on the drawings, for the estimator.
- **Which part a level belongs to.** Code ties each elevation to a side S of the building by its title words and by
  matching its overall width to the footprint's. A stretch of the elevation then lies in front of known walls, so of
  known parts. A tie is a pick for the AI (the elevation's D id names an S id); no match is a question.
- **A side with no elevation** is listed in the run report. Its heights come from the drawings that do show its
  parts; openings on it have no elevation box (step 6).
- **Never a stand-in.** A part with a missing height has walls with no area. They are listed with their length as
  "not measured: no height".
- **The top storey of a part.** A storey's `height` is floor to floor. A part's top storey has no floor above it,
  so the reader gives its `height` as floor to that part's highest wall head (eaves, wall plate or parapet). A
  parapet wall then stands exactly as high as its storey and passes `wall-taller`. No BIM model rule changes.
- **A top storey with a low wall head** (rooms in the roof behind a knee wall). The BIM model accepts a storey
  height of 2.0 to 6.0 m only (`storey-height`). Where the highest wall head is 1.0 m or more and under 2.0 m above
  the floor, the storey is added with its `height` `missing` and one question, and every wall on it carries its own
  `height`. The walls have areas; the checks against the storey's height wait.
- **A storey with no outside wall.** Where the wall head is less than 1.0 m above the floor (a roof storey), no
  outside wall is offered for that part on that storey.
- **A wall's own height.** Where a wall's head is below its storey's top (eaves below a ceiling in the roof; a
  lower wall beside a parapet), the wall carries its own `height`. It is never above its storey's.
- **A wall under a gable.** The wall up to the eaves is that storey's wall, with its own `height` to the eaves. The
  triangle above is the gable.
- **Gables.** The triangle needs the ridge. The picks may name a ridge level, but the BIM model's eaves and ridge
  are designed and not built
  ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)).
  Until then every gable is listed as "not measured: gable" with the length of the wall under it. That includes a
  masonry gable that rises through a roof storey where no other outside wall stands. See question 5 for Florin.
- **Chimney stacks.** A chimney breast on a storey is walls like any other (part name `chimney`). The stack above
  the eaves is not measured; it is listed.
- **A foot below the floor.** A garage door or an outside door can stand a small step below the floor. The wall on a
  lowest storey carries `WallIn.foot_below`, picked the same way and with the same basis rules
  ([bim model](bim-model.md#storeys-and-wall-heights-w1207), built by W1.219).

### Level finders as built (W1.230)

**What it does:** takes one elevation or section, its page, its box and its scale, all given by hand, and gives every
printed level, vertical dimension and long level line on it, each with an id. No AI, no picks, no parts, and nothing
goes into the BIM model yet.

```mermaid
flowchart LR
    pdf["one page, one box,<br/>its scale (by hand)"] --> sheet["level_sheet.py<br/>lines, small filled shapes,<br/>text items, page upright"]
    sheet --> L["marks.py: L<br/>a text that prints a level,<br/>on its line"]
    sheet --> V["dimensions.py: V<br/>a line up the drawing, two ends,<br/>a number beside it"]
    sheet --> H["lines.py: H<br/>a long level line,<br/>no number"]
    L --> ids["levels.py find_levels<br/>ids L1, V1, H1 from the top down"]
    V --> ids
    H --> ids
    L --> diff["levels.py differences<br/>L less L, one drawing only: calculated;<br/>marked where the paper distance disagrees"]
    ids -.-> pick["the expert picks by id<br/>(not built)"]
    diff -.-> pick
    classDef todo stroke-dasharray: 5 5
    class pick todo
```

| Candidate | Found by | Its number |
|---|---|---|
| L, level mark | a text that says it is a level (a sign, or a word such as FFL, SSL, datum, or "Level 2:"), or a bare decimal, on, under or at the end of a level line; or a level's name above a line and a bare whole number under it | the text's own, `dimensioned` |
| V, vertical dimension | a line up the drawing with a tick, arrow head or dot at each end of a part, and a number beside that part. A number printed past a part too small for it counts only where the part measures what it says. A number nearer a mark that runs across is a width | the text's own, `dimensioned` |
| H, level line | a level line at least 0.4 of the box wide; evenly spaced patterns (cladding, brick courses) are left out | none: nothing is printed |

- **A bare whole number is never a level by itself.** Only a level's name above it, on the same line, makes it one.
- **A new marking style** is a new pattern in `numbers.py`, a value in `tolerances.json`, or a finder in the registry
  (`level_finders/__init__.py`). The one-sheet core is not touched.
- **A drawing with no text items** gives H lines only, and says so: `LevelSheet.text_readable` is False. That is a
  drawing code cannot read, not one with no heights printed. A drawing with text and no heights says True.

**Tested on drawings made by code** (`bim/upright_sheet.py`): the Duplex as an elevation and a section in 6 marking
styles, with texts that must not be taken (a width, a U-value, a date, a length on the slope). Every drawn level and
vertical dimension found, none invented, numbers exact. The drawing survey read floor plans only, so the first 4
styles are our guess at common ones; the last 2 are copied in shape from work jobs.

**Tested on real drawings** (2 elevations and 1 section a job; the count is an AI's, from the page pictures alone,
frozen before the first run; it is not a person's count):

| Job | Printed levels: found of counted | Vertical dimensions: found of counted | False |
|---|---|---|---|
| F-007 | 12 of 12 | 48 of 49 | 0 |
| F-008 | 13 of 13 | 90 of 90 | 0 |
| F-009 (elevations are pictures with nothing printed) | none printed | 7 of 7 | 0 |
| F-012 | none printed | 39 of 48 | 0 |
| **Readable pages** | **25 of 25** | **184 of 194** | **0** |
| F-013 (lettering drawn as outlines, no text items) | 0 of 13 | 0 of 36 | 0 |

- The first run found 0 of 25 levels and 173 of 194 dimensions, with 3 false. Two rounds of fixes followed, each with a
  failing drawn case first, so **these pages were tuned on**.
- **8 other drawings of F-007, F-008 and F-012, first run after the last fix, nothing changed since:** 29 of 37
  levels (78%), 103 of 110 dimensions (94%), 0 false. Of the 8 misses, 1 is a level mark with a word before "Level"
  and the other 7 are head-room marks (1.0, 1.5, 2.0 m above a floor) that the AI counted as levels.
- **Not found yet** (parking lot P269, P270): a level mark with a word before "Level"; a small dimension whose number is pulled aside on
  a leader; pages with lettering as outlines
  (P271).

**Against the prototype's heights:** of the 35 heights the AI read in the two W1.206 runs (17 or 18 a run), code finds
the same number printed, to the millimetre, or as a difference of two printed levels, for 14: F-007 2 of 4, F-008 8
of 12, F-009 0 of 6, F-012 4 of 7, F-013 0 of 6. The AI itself called 14 of the 35 scaled, so 14 of its 21 printed ones
are confirmed. The same number on the job's sheets is not proof it is the right wall's height: that is the pick's job, not
built. A difference can match by chance: seen once (a scaled height equal to a difference across two buildings),
not counted.

## 6. Openings

**Purpose:** every window and outside door on its wall, with its size, through the BIM model validator
([bim model](bim-model.md#openings-in-walls-w1216)). The prototype read sizes well where a schedule exists (79 of 79
accepted sizes printed on two jobs) and placed them badly: from a box on the elevation, good to centimetres, with 14
to 15 openings a run on no wall at all.

This shows the sources and where they meet: the plan gives the place and the width, the schedule or the elevation
the rest.

```mermaid
flowchart LR
    plan["each floor plan:<br/>the walls offered"] --> of["opening finders (code, plug-ins):<br/>a gap in the wall with frame lines,<br/>a door swing, a tag beside it<br/>candidates K: host wall, offset, width"]
    gapw["a wall from a gap candidate"] --> kg["one K over the whole wall"]
    of --> lab{"the drawing expert labels K:<br/>window, outside door, garage door,<br/>not an opening"}
    kg --> lab
    sch["schedule drawings: rows R:<br/>tag, width, height, sill<br/>(text items, parsed by code)"] --> match
    el["elevations: boxes E<br/>(closed frames on a wall face):<br/>height and sill by code"] --> match
    lab --> match["code matches: by tag where tags are printed,<br/>else by side, storey and place along the wall"]
    match -- "matched" --> o["OpeningIn: wall, kind, offset, width,<br/>height, sill, shape"]
    match -- "plan only, or size only" --> left["listed: found, not matched;<br/>a question; never dropped"]
    o --> add["add_opening, before the storey closes"]
```

- **The place comes from the plan.** The opening sits in a wall code already measured, on its own storey. So an
  opening on an upper storey has a wall. Near an outside corner the offset may lie on the longer face
  ([bim model](bim-model.md#openings-in-walls-w1216), built by W1.219).
- **The width.**

  | What is printed | Width | Offset |
  |---|---|---|
  | a schedule row, or a size printed beside the opening | the printed width (`schedule`, `dimensioned`) | the printed width is centred on the plan gap: the gap's centre less half the width (`calculated`). More than 50 mm between printed width and gap is a question; both are kept |
  | nothing | the plan gap's width (`scaled`) | the gap's near edge (`scaled`) |

  An elevation never gives a width: a bay face seen at an angle is drawn narrower than it is.
- **Height and sill.** From the schedule row where it prints them (`schedule`). Else a height printed on the
  elevation (`dimensioned`). Else the elevation box measured by code (`scaled`): height is the box's; sill is the
  box's foot above that storey's floor line, and the floor line is the H candidate step 5 picked on the same
  drawing. Where step 5 picked no floor line on that drawing, the sill is `missing`. A door's sill is 0, or below 0
  down to its wall's `foot_below`.
- **A side with no elevation, and no schedule:** height and sill are `missing`, each with a question. The opening
  is still added (place and width known) and waits.
- **Labels into the BIM model.** Window is `OpeningIn` kind `window`. Outside door and garage door are kind `door`;
  the label is kept in the run report, since a garage door is priced apart. Not an opening adds nothing and is
  traced. Shape, per elevation box: rectangle or arched. An arched head goes in as `arched`; the BIM model holds it
  as its rectangle to the crown, assumed, with a question (parking lot P250).
- **A row with numbers that disagree** (sill plus height is not the head) keeps what is printed, with a question.
- **Order.** Storeys, then the walls of a storey, then its openings, then the close: a closed storey takes no more.
- **Found but not held.** An opening is real even when it cannot be added.

  | Case | What happens | Counts against |
  |---|---|---|
  | wall held; place and width known; height or sill not read | added with those numbers `missing`: the BIM model holds it and its quantities wait | its own wall, once the numbers come |
  | wall held; the BIM model validator refuses the opening | the look-again round; then listed with the refusal and its read area | its own wall, in the list only |
  | its wall is not held (refused, a pier, an open side), or no wall was matched | listed with what is known | **no wall.** It is never taken off the area of walls that are held |

  How the list meets the net wall area is question 3 for Florin.

<a id="inside-doors"></a>
### Inside doors (built, W1.254)

This shows how a door gets its wall, its kind and its size. Code does every step but one: the AI says, by id, what stands at each place.

```mermaid
flowchart LR
    plan["the plan's lines<br/>and curves"] --> sw["door curves:<br/>hinge, width, leaves"]
    held["walls held"] --> k{{"places K on a held wall:<br/>a curve that shuts in it,<br/>or a break in both faces"}}
    sw --> k
    ink["the page as seen:<br/>is the face drawn here?"] --> k
    k --> ai["the AI, by id: single, pair, sliding,<br/>no door, outside, lift, not a door,<br/>cannot tell"]
    sch["door schedule:<br/>headings name the numbers"] --> size["size, with every doubt"]
    tags["tags on the plan"] --> near["the one door<br/>clearly nearest"]
    two["another plan of the floor<br/>that prints the tags"] --> fit{{"do the sheets fit?"}}
    fit -- yes --> near
    fit -- no --> q["question"]
    near --> size
    ai --> add["opening add:<br/>BIM model validator"]
    size --> add
    size -- "any doubt" --> q
```

- **The curve** (`doors.py`). Short lines joined end to end, all turning one way, on one circle 0.35 to 1.4 m in radius and open 50 to 200 degrees. A true curve is cut into short pieces first
  (`door_sheet.py`), so both are found alike. A part hidden by another leaf is bridged, up to 0.15 m.
- **A curve drawn dashed (W1.260).** The dashes are joined first; then every test above applies, as for a whole curve.
  - A dash is a piece, or a few joined end to end, 6 to 300 mm long, free at both ends: no other line ends there.
  - The next dash is the nearest one ahead, within 0.15 m, in line with the last and on the circle of those before it. So a line that crosses, or a second swing, does not lead it astray.
  - Four dashes or more. Three quarters of the dashes, and of the gaps, are within 1.6 times of the middle one: even, but one may be hidden, and the first and the last may be cut short, never longer. Each dash runs along the circle, within 8 degrees and 1 mm at each end: a hatch or a stair's treads do not.
  - Dashes that go on for 0.5 m on no circle are a straight line. A curve that goes on, evenly dashed, in another size is no swing.
  - Limit: one dash over 0.15 m, drawn in four pieces or more, was carried on along its circle by the older rule before; there the two-sizes test does not hold.
- **Its wall.** Hinge and shut edge stand within 0.12 m of a held wall and run along it. Where a leaf opens against a second wall, the wall that is open there wins.
  Two leaves that hang on one side and shut against each other are a pair.
- **Is the wall open there?** This is read off the page as it looks, not off the file's lines: a file may hold the wall right through, clipped or painted over. Label or threshold in the doorway: still open. Drawn right through: a question.
- **A break with no curve** in both faces, 0.45 to 2.6 m wide, is a place too. The AI may call it a door; without a tag that stays a question.
- **An outside wall** with a room held on one side only is not asked about: that is an outside door. The saved run lists it with its tag and the hole its schedule row prints, and each tag at no door saved, with its place, also one given to a place the AI then calls a lift's door: [the list](quantities.md) reads both (W1.272).
- **The schedule** (`door_schedule.py`). Two rules, one for a column and one for a table (W1.256):
  - **A column counts only for what its own heading says.** Hole, frame, clear way, leaf, fire, room or mark: it counts only when every word of the heading is known for that kind (words in `door_words.json`). A count (number of leaves, quantity) or a thickness is no size, no mark, and no word about a width. A heading that names a leaf or a hole and more than we know is a question.
  - **A table is a door schedule only if** its headings give a mark and at least one size of a door, its leaf or its hole, or its own title says door schedule. Else it gives no rows, so no tags. A title line that speaks of doors, windows or a schedule is read like a heading: a word we do not know makes the rows questions, and so does a table where nothing says door. A bare "No" may be a row's number: a question. A schedule for windows too counts only with a leaf column.
  - **A door's size is sure only when every cell of its schedule row is accounted for (W1.259).** Each cell is one of three: empty or a "nothing" word ("n/a", "-"); fully read as what its own heading says; or free text with no number in it. Anything else, in any column, makes the door a question that names the column. A heading is a cell too: a number in it makes its rows questions.
    - No list of the ways a number may be written decides this. The forms that count as read are few, matched whole, and only under a heading understood for that kind:

      | Heading understood as | Read when the whole cell is |
      |---|---|
      | hole, leaf | the size its heading names, in mm, whole or ending in .5; words there ("to follow") are a question too. A bare "Leaf", with no word of size, may hold words ("solid") |
      | frame, clear way | the size its heading names |
      | mark | one code: letters and numbers joined by a dot, a dash, a stroke or an underscore; or a letter or two and a number |
      | room | names, and a number of one or two digits right after a room word (`room_words`), with a room word or nothing after it |
      | fire | 20, 30, 60, 90, 120 or 240, with FD or E before it, S or minutes after it |
      | thickness | one number under 300, whole or ending in .5, with or without mm |
      | count | one number of one or two digits |

    - A line with a number and no mark of its own may belong to the row above it or below it: both are questions.
    - The price is known: a column we do not understand that prints any number makes every door in it a question. Teaching the column its word is the way out, never a softer rule.
  - **Every page of a file is read, in order (W1.258).** A page's first table goes on from the last table of the page before only when its columns stand at the same places and no other line is printed above it; then those headings hold. Overleaf, a mark written in another form than those before makes it and the rows after it questions.
  - A line between the rows with a word we do not know may be another table's title: the rows after it are questions. A floor's name is not, nor a row with only its mark filled.
  - Not trusted: a second heading row that speaks of sizes, a mark with two different rows (over all schedules of the job), two columns that differ, a size wider than high.
  - **A pair** is held as both leaves together. Where the heading does not say one leaf or both, the printed hole and the drawn pair settle it when both are known and both agree within 15%; the door's source says so. Else it is a question.
  - Leaves wider than the hole, a hole more than 0.2 m wider than its leaves, or a width more than 15% off the drawn leaf: a question. With no leaf drawn, one printed over 1.4 m is a question.
- **The tag** (`door_tags.py`). To the door clearly nearest: within 1.2 m, and the next door 0.3 m further and twice as far. The same holds the other way round, tag against tag. A sign between two digits counts (5.66 is not 56.6); two marks that differ only in other signs take only a tag printed exactly so. A tag in two parts is joined when they stand side by side, or one right under the other in letters as high (W1.258); a part beside and a part below: neither. On the plan's own sheet a tag inside one door's swing is that door's.
  Two tags for one door or one tag for two: a question. The rooms in the row are checked against the names on the door's two sides: disagree is a question; not readable is one too when the tag came from another sheet.
- **Another sheet** (`sheet_fit.py`). Labels both sheets print (grid lines, room numbers) propose shifts; the held walls choose. More than half of the wall length must be drawn there, and 1.5 times as much as at any other shift. No fit: its tags are questions. On B-004 the eight right sheets fit at 58% to 76%;
  the ground floor's sheet laid on the first floor, 17%.
- **What is held** (`door_offer.py`). A sure size is the schedule's. A doubted one is `assumed` with its question, so no count by size takes it for sure. None printed: the drawn width, `scaled`, and a question. Status, the foot on the floor and heights are one question each for the storey.
- **Not found this way:** a door drawn closed with no swing (P292); one in a wall we do not hold; a swing whose hinge or open leaf stands by another wall that suits it better (P299); a pocket door (P298). A tag with no door is listed, never dropped.

<a id="three-things-agree"></a>
#### Rejected: sure when leaf, hole and plan agree (W1.263)

**The idea.** A door is sure, whatever its other columns hold, when three things fit each other: the leaf read whole, the hole read whole, and the width drawn on the plan. It came after seeing that the strict rule left 8 / 8 of 118 doors sure, so the doors it wins back prove nothing. It was tried outside the repo and **not built**:

- **It reopens the silent second size.** At today's limit (printed within 15% of drawn) a note that the leaf is now another size, a second size under a door, type or supplier column, a size in a code, or a changed hole all pass as sure and wrong. The strict rule makes each a question.
- **The three are hardly three.** Leaf and hole come from one row, by one reader, through one tag. Only the plan is a separate witness, and a loose one. Every other row of the same schedule was laid on each drawn door: at 15% the row fits in 2,483 of 4,171 tries on B-004, 758 of them with another leaf width; on F-007 in 92 of 162, 70 of them with another.
- **A limit of 3% helps, not enough.** 99 of 100 doors read are within it, and 16 and 0 wrong widths fit. But that number comes from the doors it would be judged on, and a changed hole, a door marked as omitted, or a plan older than the note still pass.
- **All its gain is on a job we built on.** All three stand on 100 / 100 of the 100 / 100 tagged doors of the five floors built on, and on **0 of 81** of the other eight. It would add 84 / 83 sure doors, every one on B-004.
- It cannot see heights, a fire rating it does not know, or a pair drawn wrong.

<a id="one-question-per-schedule-column"></a>
#### One question per schedule column (designed, not built; W1.263, P276)

The columns we cannot read are the same on every row of a schedule. So the estimator can be asked once per column, not once per door. The strict rule stays; an answer accounts for one column of one schedule.

```mermaid
flowchart LR
    files["schedule files read,<br/>no door placed yet"] --> row{"would the row be free of doubt<br/>if its columns we cannot read,<br/>and that name no size,<br/>did not matter?"}
    row -- no --> strict["stays a question,<br/>door by door"]
    row -- "yes: it waits" --> ask["ask once a column:<br/>does it ever change<br/>the door's size?<br/>shows how many rows wait,<br/>and every form of its cells"]
    ask -- "yes, or<br/>no answer" --> strict
    ask -- no --> kept[("kept: date, the file's hash,<br/>the column's heading,<br/>the answer")]
    kept --> cell{"does the cell's form stand on<br/>two rows or more, with no<br/>number beside a word of<br/>leaf, hole or size?"}
    cell -- no --> strict
    cell -- yes --> done["column accounted for;<br/>doors placed as today;<br/>sure by an answer,<br/>counted apart"]
    classDef todo stroke-dasharray: 5 5
    class files,row,ask,strict,kept,cell,done todo
```

- **When to ask.** Once the schedule files are read, before any door is placed. It holds nothing up: with no answer the doors are questions, as today; an answer that comes later is used at the next run.
- **Which rows wait.** Those that would have no doubt left from the schedule itself if the columns asked about did not matter. A row that also waits on a column that names a size, or that prints no size, does not wait on an answer. A column no row waits on is not asked about, so nobody answers in vain. The plan may still raise doubts of its own later.
- **What is asked.** One question for a column, with its heading, how many schedule rows wait on it, and each form its cells take with one cell as an example, the rarest first. A form is the cell with every run of digits taken as one sign; its words and letters stay as they are, so a cell with another word is another form. No size is asked for, and none is taken: the size stays the one code read.
- **What is never asked.** A column that names a leaf, a hole, a width, a height or a size. There the question is what it means, not whether it matters (P297). Nor a column with no heading, or one whose heading stands twice in the file: the answer could not say which it is for.
- **How far an answer goes.** One column, one schedule file of one job, as that file stood (its hash). A new issue of the file is asked again. Never another job, not even with the same heading. Files of one job with the same heading may be asked in one question, which lists them; the answer is kept once for each file.
- **What is kept.** Four things, with the job, in the firm's storage, never in git: the date, the schedule file's hash, the column's heading, the answer. **Nothing about who answered,** in any form. The forms shown need no keeping: the same file gives the same forms.
- **A cell is still a question after a "no"** when any of these holds:
  - its form stands on one row only of the column: a sentence among codes, "omitted" with a date. The answer was about the column, not about this odd cell;
  - it holds a number and a word of leaf, hole, opening, width or size, or a number written as a size, whatever its form;
  - it holds another number sign than plain digits (a half, a circled figure).

  All other doubts stay as they are: title, tag, rooms, a line with no mark, a number in a heading, two rows for one mark, a printed size that does not fit the plan.
- **What it still cannot see.** A second size written as a plain code, in a form that two rows or more share; or "omitted" with a date on two rows. The estimator saw the form in the question; if the "no" is wrong, the doors are wrong with it. A word with no number ("omitted") is no question under the strict rule either. So the door's source names the answer, and doors sure by an answer are counted apart from doors sure by the drawings, always (P276).

**What-if, the schedules of the 13 known floors. This is not a result:** nobody was asked, and it says what would follow if every answer were "no".

| Job | Schedule files | Rows read | Rows that wait | Questions, one a heading | Doors on our floors sure today, reading 1 / 2 | Sure by the drawings or by a "no" to all |
|---|---|---|---|---|---|---|
| B-004 | 3 | 144 | 136 | **6** | 0 / 0 | 84 / 83 |
| F-007 | 1 | 25 | 0 | 0 | 8 / 8 | 8 / 8 |
| F-005 | 1 | 33 | 0 | 0 | 0 / 0 | 0 / 0 |
| F-008 | 2 | 65 | 0 | 0 | 0 / 0 | 0 / 0 |
| F-011 | 1 | 29 | 0 | 0 | 0 / 0 | 0 / 0 |
| F-012 | 1 | 29 | 0 | 0 | 0 / 0 | 0 / 0 |
| F-009 | none | - | - | - | 0 / 0 | 0 / 0 |

- **Six questions, all on B-004,** in place of 91 door by door; kept as 18 answers, one a heading and file. The other jobs are asked nothing: every row with a column we cannot read there also waits on a column that names a size. On F-008 the leaf's size is still to follow; on F-005, F-011 and F-012 the heading of a size is not understood.
- **The six questions show 39 forms with a number,** over the three files. No waiting row has a cell that fails a test above. So the tests cost nothing there, and are not proven by it: they need made-up tables first, as the reader had.

<a id="unseen-tables"></a>

**Tables the reader was not made for (W1.256).** Three lists of made-up headings and tables, each read with the door's drawn width and without it. They are drawn cases (`UNSEEN` in the test file).

| List | Tables | A sure size where there should be none, at first | Now |
|---|---|---|---|
| 1, written with the reader's rules | 30 | 0 | 0 |
| 2, written when the reader had stopped changing | 16 | 6 | 1, reaches no door |
| 3, written after that repair | 12 | 1, only where the plan draws no leaf | 0 |

- **What list 2 found.** Five had one cause: a title was not held to the rule for headings, so door types, kitchen units, gates, hatches and doors to be removed read as doors. Now a title has the rule too. The sixth is a row for a range of marks: no single tag on a plan is that mark, so its doors get no size.
- **What list 3 found.** A height typed under the width. Against a drawn leaf it was a question already; a place with no swing has none to compare. There a printed leaf over 1.4 m is now a question. A smaller misprint at such a place would still pass.
- **Outcomes** of the 57 drawn cases, since W1.259: right 6, a question on at least one row 42, no rows 9. Right: a count of hinges or row numbers beside the marks, ironmongery or windows below the doors, a wall's thickness beside the size.
  Questions: a count of leaves beside one width; a lining or a handle beside the size (since W1.258); item numbers and odd thicknesses (since W1.259); two heading rows; a column for each leaf; two leaf widths; an active leaf; frame and leaf in one heading; height before width; two sizes or a count in one cell; other units; a size of no said thing. No rows: revisions, types and ironmongery alone; windows and doors with holes only; marks along the top; two tables side by side; floor, room or drawing numbers for marks.

**Five more lists, four after W1.258's changes and one after W1.259's**, each written with the reader standing still, now with pages, and with the hole checked beside the leaf (`UNSEEN_PAGES`). A hidden leaf is a hole held as sure while the row prints a leaf we did not read.

| List | Tables | Sure and wrong, at first | A leaf hidden, at first | Now |
|---|---|---|---|---|
| 4 | 33 | 5 | 3 | 0 |
| 5 | 30 | 1 | 7 | 0 |
| 6 | 20 | 2 | 4 | 0 |
| 7 | 18 | 2 | 3 | 1 wrong: a gate, below |
| 8, after the rule that every cell is accounted for (W1.259) | 36 | 2 | 4 | 2 wrong, 3 hidden: the limits below |

- **What they found.** Another table overleaf or under a line in the same columns; a bare "ID", which may be a row's number; and a leaf's width in a notes, type, room, fire or mark cell, in other units, or run together with its height.
- **The rule tested by script (W1.259).** Digits in 55 written forms and 3 numbers are put in every cell of three good rows, alone, before and after what stands there. No sure size comes out unless the cell is on a short list written by hand of what may be read, and the size held is the one printed.
- **List 8 met no number in a row's own cell that passed.** What it found stands outside the row's cells or is no number: a size in a heading (mended: a heading is a cell too), and the limits below.
- **Known limits, not mended.**
  - A size in words ("seven ninety") or Roman numbers under a heading that names no size: the rule counts numbers.
  - A size for all doors said outside the table, or in a line that reads as a door's row of its own ("Note 1"): only the rows beside a line with no mark are questions.
  - A gate among the doors of a door schedule reads as a door. A row for a range of marks ("Q1-Q4") is read, but no single tag is that mark.
  - A misprint that is itself a good size, as leaf and frame widths changed round, is held as printed unless it is more than 15% off the drawn leaf.
  - A mark that holds a size ("D1/790") is one code: it counts only for a tag printed exactly so.

**Limits.** The cost is sizes lost to questions, or whole tables unread. A firm's own word in a heading or a title (a job's name, "fire door schedule") needs a line in the words file; until then its rows are questions. The lists are ours: they show what we thought of, not every table, and list 2 shows that a list written with the reader
proves little. Only two firms' real schedules have been read.

Result: [80% on four of the five floors it was built on](../results/inside.md#result-of-inside-doors), [53% / 59% on eight others](../results/inside.md#result-of-inside-doors-on-five-more-jobs), [77% / 80% with dashed swings](../results/inside.md#result-of-the-dashed-swings), no longer blind. The step is `proto/w1232/doors.py`, prompt `prompts/doors.v1.md`; tests in `tests/test_inside_doors.py`.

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
| 5 | openings: plan gaps and schedule rows, fixed labels | window and door symbols in the walls, tags, a schedule table; boxes on the elevation | every opening on its wall with its size; the "found but not held" cases |
| 6 | gap candidates | a wall that is all sliding door; an open car port side | the gap wall offered with assumed faces and its opening; the open side listed |
| 7 | the drawing list by code: boxes, title blocks, the crop | title blocks; two drawings on one sheet; a later revision | the list equals the hand-given one of step 1 |
| 8 | the answer shape for every id kind in `labels.py`; the checker's doubtful rules | nothing new | refused answers: a digit, an unknown id, a label from another kind's set |
| 9 | the scale check. **Needs dimension marks and the scale vote (route stages 2 and 3), not built** | printed dimensions; a sheet printed at twice its stated scale | the wrong stated scale caught; a scale from the plan's width accepted only on a standard scale |
| 10 | the AI in the loop (`tools/expert_run.py`, prepare and apply), then picture pages and pages with no readable text | the same sheets printed as pictures, and with lettering as outlines | two runs give the same accepted ids |
| 11 | the same real jobs the prototype ran | | the reader's walls against the walls the prototype accepted, wall by wall; a wall the finders miss is a finder gap with a real case |

## Tests

The rule is the reader's: no fix without a failing flavour, drawn by code ([testing.md](testing.md)). Pass marks are
written before the code. Every case is a made-up building; no firm's name, title, sheet number or number is in git.

| Step | Named cases from the real jobs, in made-up form |
|---|---|
| 1. drawing list | a sheet with two drawings; a combined set beside its single sheets; a later revision of one sheet; a box with no text; two plans that both say "first floor"; a hand sketch not to scale beside the real plan (must not compete) |
| 2. scale | "stated one scale, drawn at twice the size"; an elevation with no text, scaled from the plan's width; the same where the ratio lands on no standard scale (must be no scale); a printed scale with no mark to check it (must be `stated`, with its question); a job where no plan has a scale (must measure nothing and ask for one dimension) |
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

- **Windows and outside doors on plans.** Inside doors are found by code ([as built](#inside-doors)). Windows and outside doors
  are not. There is no survey of how the work jobs draw windows and doors. The finders above are the shape of the design; the
  symbols need a survey first, as the wall styles had.
- **Window schedules.** The door schedule reader is built ([inside doors](#inside-doors), `door_schedule.py`). Tables of windows
  were not studied: "rows with a tag, a width and a height" is the hand-over, not a design of that reader.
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

## Code map (planned, not built, but for the level finders, `faces.py`, `layers.py`, `settle.py`, `ends.py`, `corners.py`, `open_lines.py`, `screens.py`, `second_space.py`, `room_names.py` and the inside doors)

| Planned | What |
|---|---|
| `bim/reader/job/drawing_list.py`, `page_view.py`, `titles.py`, `storeys.py`, `title_block.py`, `box_check.py`, `front_words.json` | step 1, one page: as it is seen, its title block, titles, storeys, drawings and boxes, **built** (W1.287; the crop and plug-in title-block readers are not); tests in `tests/test_front_door_pages.py` |
| `bim/reader/job/ledger.py`, `revisions.py`, `plan_choice.py` | step 1, the whole folder: an end for everything, revisions, one plan a floor, questions, **built** (W1.287); tests in `tests/test_front_door.py` and `tests/test_front_door_cases.py` |
| `bim/reader/job/scale_check.py` | step 2: paper size and printed dimensions, **built** (W1.287; vertical marks on elevations and `from the plan` are not); same tests |
| `bim/reader/job/storey_walls.py` | step 3: one floor plan each through the one-sheet reader; the frame; gap candidates |
| `bim/reader/job/faces.py` | step 3: a rough wall's faces, each on one drawn line, cut where a face steps, **built** (W1.239); tests in `tests/test_faces.py` |
| `bim/reader/job/settle.py` | step 3: found pieces and traced walls settled into one set, **built** (W1.237); tests in `tests/test_settle_walls.py` |
| `bim/reader/job/ends.py` | step 3: a wall's end run on over a slit to the wall it meets, **built** (W1.246); tests in `tests/test_wall_ends.py` |
| `bim/reader/job/corners.py` | step 3: outside walls run to where their middle lines cross, and scraps a longer one covers left out, **built** (W1.247); tests in `tests/test_outside_corners.py` |
| `bim/reader/job/open_lines.py` | step 3: how far an open line goes, the wall an edge lies along, and which rooms rest on an open line, **built** (W1.244, W1.245); tests in `tests/test_open_lines.py` |
| `bim/reader/job/left_open.py` | step 3: a gap the AI calls "already closed" that still stands open, and the spaces it runs through, **built** (W1.250); tests in `tests/test_left_open.py` |
| `bim/reader/job/screens.py` | step 3: lines that could be a thin glass screen, and the rooms not sure beside one, **built** (W1.249); tests in `tests/test_screens.py` |
| `bim/reader/job/second_space.py` | step 3: signs that a second space stands in a room held under one name, **built** (W1.265); tests in `tests/test_second_space.py` |
| `bim/reader/job/layers.py` | step 3: an outside wall found in several layers made one wall, or a question, **built** (W1.266); tests in `tests/test_wall_layers.py`, and the whole rough step on a made-up floor in `tests/test_rooms_step.py` |
| `bim/reader/job/doors.py`, `door_sheet.py` | inside doors: curves, whole or dashed, breaks and their wall; a page's lines, words and ink, **built** (W1.254, W1.260); tests in `tests/test_inside_doors.py` |
| `bim/reader/job/door_schedule.py`, `door_words.json`, `door_tags.py`, `sheet_fit.py`, `door_offer.py` | the schedule by its headings, whose tag it is, two sheets lined up, what is offered and every doubt, **built** (W1.254); same tests |
| `bim/reader/job/room_names.py`, `room_words.json` | room names, areas, sizes and the room list, from the page's text, **built** (W1.240, W1.241); tests in `tests/test_room_names.py` |
| `bim/reader/job/parts.py` | step 4: the overlay, the patches, storey names |
| `bim/reader/job/level_sheet.py`, `levels.py`, `level_finders/` | step 5: the level finders, **built** (W1.230); the picks, the datum and the agreement of drawings are not |
| `bim/reader/job/openings.py`, opening finders and the schedule reader as plug-ins | step 6 |
| `bim/reader/job/offer.py` | the adds in order, the rebuild per round, the run report |
| `bim/reader/labels.py` (changed) | the id kinds, their closed sets and the `picks` block, as data |

The one-sheet core (`bim/reader/core/`) is closed and is not changed by any of this.

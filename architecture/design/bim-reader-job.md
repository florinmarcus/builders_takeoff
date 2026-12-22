# Drawing reader, a whole job: outside walls on every storey, parts, heights, openings (W1.222)

**What this page is for:** the design for reading one job's drawings (every floor plan, elevation, section and
schedule) into the BIM model: the outside walls of every storey, the parts of the building, the heights and the
openings. **Every section here is designed, not built.** It is written from what the outside-wall prototype proved on
5 work jobs (W1.206 to W1.217), and it fits the designed flow, not the prototype's shortcuts.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → **this page**.
> Code: none yet (planned: `bim/reader/job/`). The one-sheet flow this page builds on:
> [finders and the resolver](bim-reader.md#design-for-variation-finders-and-the-resolver-w1170),
> [the drawing expert labels every candidate](bim-reader.md#the-drawing-expert-labels-every-candidate-w1172-replaces-a-labeller-only-on-a-tie).
> What it answers: [where the prototype stands against the design](bim-reader.md#where-the-outside-wall-prototype-w1206-to-w1220-stands-against-this-design).
> Where the adds land: [bim model](bim-model.md).

Three rules hold in every step. They are the route's rules ([bim.md](bim.md#variation-stage-by-stage)), said again
because the prototype broke the first one.

1. **Code finds, the AI labels, code measures.** Code proposes candidates, each with an id. The drawing expert (the
   AI) answers per id from a closed set. It never returns a position, a length, a level or a size. Where the AI
   traced points (the prototype's walls) two runs differed by up to 8 to 10%; where it only chose, under 1%.
2. **One flow, two ways in.** Every finder runs on every page: the vector finders read lines, the pixel finder reads
   pictures. There is no fork ([vector pages and picture pages](bim-reader.md#vector-pages-and-picture-pages-scans-image-pdfs-one-flow)).
3. **Every number has a basis.** Printed (`dimensioned`, `schedule`), measured by code (`scaled`), or `assumed` or
   `missing` with a question ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)).
   A number is never borrowed from another part of the building.

## The flow

This shows the whole job flow: six steps, what each hands on, and where the drawing expert (the AI) labels.

```mermaid
flowchart TB
    job[("the job's PDFs")] --> s1["1. drawing list (code)<br/>each drawing: kind, storey, box on the page,<br/>page kind; title-block readers"]
    s1 -. "pages code cannot name" .-> a1["the AI labels the page:<br/>kind, storey (closed set)"]
    a1 -.-> s1
    s1 --> s2["2. scale of every drawing (code)<br/>stated scale checked against printed<br/>dimensions or against the plan's width"]
    s2 --> s3["3. walls of every storey<br/>each floor plan through the SAME front half:<br/>all finders, resolver, labels by id, code measures;<br/>upper plans put in the ground plan's frame"]
    s3 -. "candidates C, gap candidates G" .-> a3["the AI labels by id:<br/>outside wall, inside wall, not a wall,<br/>pier; wall line through an opening"]
    a3 -.-> s3
    s3 --> s4["4. parts (code)<br/>runs of the ground ring with the same<br/>storeys standing on them; each wall gets its part"]
    s4 -. "part candidates P" .-> a4["the AI names each part<br/>(closed set)"]
    a4 -.-> s4
    s4 --> s5["5. heights (code)<br/>level and dimension candidates on every<br/>elevation and section, values from the page's text"]
    s5 -. "candidates L, lines H" .-> a5["the AI picks by id: this part's<br/>floor level, wall head, foot"]
    a5 -.-> s5
    s5 --> s6["6. openings (code)<br/>gaps and symbols in each outside wall on the plan:<br/>place and width; schedule rows and elevation<br/>boxes: size and sill"]
    s6 -. "candidates K, rows R, boxes E" .-> a6["the AI labels by id: window, outside door,<br/>garage door, not an opening;<br/>rectangle or arched"]
    a6 -.-> s6
    s6 --> add["adds, in order: storeys (per part), walls,<br/>openings, then close each floor<br/>BIM model validator: accepts or refuses with a reason;<br/>look again, at most 3 rounds"]
    add --> bim[("the BIM model<br/>+ a list of questions<br/>+ what was found but not held")]
```

Out of scope here: inside walls, rooms, inside doors, roofs, floors, NRM quantities, the draft take-off. Curved
walls stay out, as in the one-sheet reader.

## What each step hands to the next

A step hands on only these shapes. A new drawing style adds a plug-in inside a step; it never changes a shape.

| From step | Shape | Fields (every number a `Value`: number, basis, question) |
|---|---|---|
| 1 | drawing list row | drawing id; file and page; box on the page (paper mm); kind (floor plan, elevation, section, schedule, other); storey (for a floor plan); building (where a job holds more than one); page kind (vector, picture, mixed); stated scale (text id, or none); how the row was known (title block, text rule, the AI's label); revision; question |
| 2 | checked scale | drawing id; scale; how it was checked (printed dimensions, another drawing, not checked); the stated scale where it differs; question |
| 3 | storey walls | storey; frame (the shift that puts this plan in the ground plan's frame, or "not placed"); walls as the one-sheet reader hands them (faces in sheet metres, evidence, candidate ids); per wall: stands on which lower wall and for how much of its length; walls offered from a gap candidate, marked; candidates labelled pier; tiles with a missed wall |
| 4 | parts | part id and name; its runs of the ground ring; the storeys that stand on it; per wall of every storey: its part; split points (wall ends or junctions, by id) |
| 5 | heights | per part and storey: floor level, storey height, wall head, each with the text id or line ids it came from and the drawing id; per wall on a lowest storey: foot below the floor, or none; picks that disagreed between sheets |
| 6 | openings | per opening: host wall id; kind; offset and width from the plan; width, height and sill from the schedule row or the elevation box; shape; the candidate ids matched; openings found but matched to no wall or no size, listed with what is known |
| adds | run report | what the BIM model validator accepted and refused (rule, numbers, hint); the questions, grouped; openings found but not held, with their read area; walls with a missing height, with their length |

## 1. The drawing list of a job

**Purpose:** know which sheet is which before anything is measured. The prototype used a hand-made list per job.

This shows how one page gets its rows.

```mermaid
flowchart LR
    page["one PDF page"] --> kind["code: page kind<br/>(vector, picture, mixed)"]
    kind --> tb["title-block readers (plug-ins):<br/>title, sheet number, revision, stated scale"]
    tb --> rules{"code: the title's words<br/>give kind and storey?"}
    rules -- "yes" --> boxes["code: drawing boxes on the page<br/>(a sheet may hold two sections,<br/>or a plan and a schedule)"]
    rules -- "no, or no text" --> ai["the AI labels the page:<br/>kind and storey, closed set"]
    ai --> boxes
    boxes --> row["drawing list rows"]
    row --> chk{"code checks the list"}
    chk -- "fails" --> q["a question"]
```

- **Code first.** Title-block readers are plug-ins, as stage 1 of the route says. They read the page's own text.
  Rules on the title's words give the kind and the storey (ground, first, second, attic, basement, roof).
- **The AI only where code cannot.** A page with no text, or a title that fits no rule, goes to the drawing expert
  as a picture of the page. It answers from two closed sets: kind, and storey. It gives no scale and no number.
- **One sheet, several drawings.** Each drawing on a sheet is its own row with its own box. Seen on the work jobs:
  sections on the elevation sheet, schedule tables on the plan sheet.
- **Revisions and copies.** Of two rows with the same sheet number, the later revision is kept; the other is listed
  as superseded and not read. A combined set and its single sheets are one set, not two.
- **Checks (code).** At most one floor plan per storey and building: two is a question, and neither is read until
  it is answered. Storeys in order with no gap is not required (a basement may not be drawn). A job with no floor
  plan stops here with a question.
- **More than one building.** The row names its building where the titles do (block A, block B, bin store). See open
  question 8.

## 2. The scale of every drawing

**Purpose:** never measure on a sheet whose scale is only what the sheet says. Seen: elevation sheets that state
1:100 and are drawn at 1:50.

- **Floor plans:** as designed for the one-sheet reader: scale sources vote and are accepted only when dimension
  marks agree within 1% ([bim.md](bim.md#variation-stage-by-stage), stage 3).
- **Elevations and sections:** the same vote, with vertical marks: a printed vertical dimension, or two printed
  levels, against the paper distance between their lines.
- **A stated scale that fails the check:** the checked scale is used; the row keeps both and a question ("stated
  1:100, drawn 1:50").
- **No printed dimension, or no readable text:** the drawing is scaled against a drawing whose scale is checked:
  the overall width of the building on the elevation, in paper mm, against the same width on the plan. The scale is
  then `scaled` from another drawing and carries a question. See open question 4.
- **No way to check:** the drawing has no scale. Nothing on it is measured. What it would have given is `missing`,
  with one question for the drawing.

## 3. The walls of every storey

**Purpose:** one set of outside walls for each storey that has a floor plan. Tracing only the ground floor missed 48
to 200 m of upper wall a job (first floors set back over a garage or a wing; an upper outline longer than the
ground one).

**The same front half, once per floor plan.** Each floor plan is a `Drawing`. Every finder runs on it, the resolver
merges and ranks, the drawing expert labels every candidate by id, code measures, exactly as on one sheet. There is
one drawing expert conversation for the job, so what it learns on the ground plan (this firm draws worktops as two
lines) holds for the upper plans.

### Putting an upper plan in the ground plan's frame

Each plan is on its own page, so its walls are in its own frame. They are moved into the ground plan's frame so that
code can say which wall stands on which.

| Evidence, in order | How | Accepted when |
|---|---|---|
| grid lines with the same tags on both plans | code matches the tag texts and their lines | two crossing grid lines match; the plans' checked scales agree |
| wall lines | the shift (no turn beyond the main angle) that lays the most upper outside wall length on ground wall lines, within 50 mm | at least 60% of the upper outside wall length lies on ground walls, and the next best shift is at least 10 points worse |
| neither | the storey is "not placed" | never: a question. Its walls are still measured and offered in their own frame |

- **What the frame is used for:** which upper wall stands on which lower wall, and which stretches are set back; the
  part of every upper wall (step 4); tying elevations to walls (steps 5 and 6).
- **What it is not used for:** lengths. A storey that is not placed still has every length and still closes as its
  own loop.
- The numbers above are first values. Each goes into the [rules register](rules-register.md) when it is built.

### A wall no finder offers

Seen: an outside wall that is one sliding door from end to end. No line and no fill says "wall", so no finder offers
it and the ring stays open. The prototype kept the AI's traced length. The design does not.

```mermaid
flowchart LR
    open["the outer ring is open between<br/>two accepted wall ends"] --> gap["code: a gap candidate, id G1:<br/>the straight join of the two ends<br/>(on one line, or meeting at a corner)"]
    gap --> ev["code: evidence in the gap<br/>(frame lines, a door symbol, a tag,<br/>a printed span across it)"]
    ev --> lab{"the drawing expert labels G1"}
    lab -- "wall line through an opening" --> th{"the two neighbours have<br/>the same thickness (10 mm)?"}
    th -- "yes" --> meas["code: length = between the two ends (scaled);<br/>faces drawn at the neighbours' thickness:<br/>thickness assumed, with a question"]
    th -- "no" --> q1
    lab -- "open side (car port, canopy)" --> q1["no wall; a question;<br/>the storey does not close"]
    lab -- "not sure" --> q1
    meas --> offer["offered as a wall, marked<br/>'from a gap candidate'"]
```

- The length is code's (the distance between two measured wall ends). The AI chose between labels; it gave no number.
- The thickness is neither printed nor measured: nothing draws this wall's faces. Where its two neighbours agree,
  the faces are drawn at their thickness and the thickness is `assumed`, with a question ("thickness taken from the
  walls beside it"). Where they differ, there are no faces to offer: no wall is offered, one question, and the storey
  stays open.
- Where no straight join exists, no candidate is made. The BIM model validator refuses the close, the repair table
  runs its 3 rounds, and what is left is a question. Never a length from the AI.
- A tile where the expert sees a wall that code did not propose stays a question ("missed here"), as designed.

### Piers and nibs

Seen: short returns on the outside face (pier nibs) that the BIM model validator refuses, so the floor does not
close. They are not walls of the ring. The label set gets one more label, `pier`. A candidate labelled pier is
counted and kept with its measured faces, raises one grouped question, and is not offered as a wall. The ring is
walked without it. Holding piers in the BIM model is not designed. See open question 1.

## 4. Parts of a building

**Purpose:** a building is a main block, a wing, a bay, a store. Each has its own storeys and heights. One height
for the whole building overstated wings by 30 to 40%; a height for each part brought 12 of 26 scores within 10%, from
8. The BIM model holds parts since W1.211 ([bim model](bim-model.md#parts-of-a-building-w1211)).

This shows how parts are found: code proposes from the plans, the AI names.

```mermaid
flowchart LR
    rings["the outer ring of every storey,<br/>in the ground plan's frame"] --> runs["code: runs of the ground ring with<br/>the same storeys standing on them<br/>(e.g. ground only; ground + first)"]
    runs --> cand["part candidates P1, P2 ...<br/>each a closed patch of the footprint"]
    cand --> name["the drawing expert names each:<br/>main block, wing, bay, porch,<br/>garage, store, link, other"]
    name --> walls["code: every wall of every storey<br/>gets the part its line lies in"]
    walls --> split["a wall that runs along two parts<br/>is split at the junction code found"]
```

- **Who names them:** code makes the candidates from evidence on the plans (which storeys stand where). The drawing
  expert names each from a closed set, with a number where two have the same name (wing 1, wing 2). A name is a
  label, not a number.
- **A part may be split further by height.** Two patches with the same storeys but different wall heads (a
  one-storey wing taller than the main block's ground storey) are two parts. The split comes from step 5: where two
  wall heads are picked for one candidate, code splits it at a junction it already holds (a wall end, a corner).
  The AI picks the junction by id; it never draws a line.
- **How a wall gets its part:** by where its line lies. So no wall is without a part. In the prototype the AI linked
  walls to parts and 3 to 12 walls a job had none.
- **Into the BIM model:** each part's storeys are added with `StoreyIn.part`. A building read as one part uses no
  part name, as before W1.211. Where there are several, every part is named. A floor closes across its parts
  (`close_storey`, `with_parts`).
- **Parts whose floors are a step apart** (seen on one work job: two blocks): the BIM model validator refuses the close
  (`floor-levels`, parking lot P247). The walls are held and give face areas; the floor has no centre line and no
  outer girth; one question. See open question 9.

## 5. Heights

**Purpose:** floor levels, storey heights and wall heads for each part, from the elevations and sections. With only
the ground plan and one section, 20 to 28 walls a run took a stand-in height (over 310 m2). With every elevation and
section read, 40 of 61 heights were printed numbers that code confirmed in the page's own text, and none was a
stand-in.

This shows how one height gets into the BIM model.

```mermaid
flowchart LR
    sheet["an elevation or section drawing<br/>(checked scale)"] --> lf["level finders (code, plug-ins):<br/>level marks L1 ... (a number text on a level line),<br/>vertical dimensions V1 ...,<br/>long level lines H1 ... (ground, floors, eaves, parapet)"]
    lf --> side["code: which side of the building<br/>this drawing shows, and so which part<br/>each stretch of it belongs to"]
    side --> pick{"the drawing expert picks by id,<br/>for each part and storey:<br/>floor, wall head, foot"}
    pick -- "a level mark or a dimension" --> pr["the number is the text item's,<br/>parsed by code: dimensioned"]
    pick -- "two level lines, nothing printed" --> sc["code measures between the lines<br/>x the checked scale: scaled"]
    pick -- "none on this drawing" --> none["missing, with a question"]
    pr --> agree{"code: the same height from<br/>two drawings agrees (10 mm)?"}
    sc --> agree
    agree -- "yes" --> st["StoreyIn (per part): floor_level, height;<br/>WallIn: height, foot_below"]
    agree -- "no" --> q["a question; which value is used,<br/>or none: the table below"]
```

- **Candidates come from code.** A level mark is a text item on the page that parses as a level, tied to its line.
  A vertical dimension is a dimension mark turned upright. A level line is a long line across the building's outline
  on the elevation. Each has an id.
- **The AI picks ids.** For each part and storey it names which candidate is the floor, which is the wall head
  (eaves, wall plate or parapet) and, on a lowest storey, which is the wall's foot. It never reads a number out.
  In the prototype the AI read the number and code looked for it in the text; that check passed a small number such
  as 0 too easily. Here the number is the text item's own.
- **Heights are differences on one drawing.** A storey height is one level less another on the same drawing, or one
  vertical dimension. Levels from two drawings are never mixed: seen, one elevation printing every level to a
  different datum while its storey heights stayed the same.
- **One datum for the BIM model.** `floor_level` is metres above the job's datum, and the BIM model compares it
  across storeys and parts. The datum is the lowest floor of the part with the most storeys: its `floor_level` is
  0.000, by definition. Every other floor level is built from differences, each read on one drawing:
  - a storey above in the same part: the floor below plus the storey height below;
  - another part's lowest floor: 0.000 plus the step between the two floors, read on one drawing that shows both
    (two level marks on it, a vertical dimension between the two floor lines, or the two floor lines measured);
    a drawing that shows the two floors on one line gives a step of 0.
  Where no drawing shows a part's floor together with a floor already tied to the datum, that part's `floor_level`
  is `missing`, with a question. Its storey heights and wall heights are still good, so its walls have areas. Its
  storey is still named in `close_storey(..., with_parts)`: the BIM model's `floor-levels` check compares only
  levels that have numbers, a missing one waits, so the floor closes and the level carries its question. A printed
  level is never copied into `floor_level` as it stands.
- **When two drawings disagree** (beyond 10 mm) on the same height or step:

  | The two values | Used | And |
  |---|---|---|
  | one printed, one measured by code | the printed one | a question |
  | two printed, on drawings of different revisions | the later revision's | a question |
  | two printed, same revision or none stated | none: `missing` | a question naming both drawings and both values |
  | two measured by code | none: `missing` | a question; a measured height is only good to its drawing's scale check |

  A third drawing does not out-vote: two printed values that differ are a fault on the drawings, for the estimator.
- **Which part a level belongs to.** Code ties each elevation to a side of the building by its title words and by
  matching its overall width to the plan's. A stretch of the elevation then lies in front of known walls, so of
  known parts. A tie is a label for the AI (which side, by id); no match is a question. See "could not design".
- **Basis.**

  | Case | Basis |
  |---|---|
  | a printed level or dimension, found by code in the page's text | `dimensioned` |
  | nothing printed; code measures between two lines the AI picked, on a drawing whose scale is checked | `scaled` (see open question 3) |
  | the same, on a drawing scaled from another drawing, or with no text layer | `assumed`, with a question |
  | no candidate at all for this part and storey | `missing`, with a question |

- **Never a stand-in.** A part with a missing height has walls with no area. They are listed with their length as
  "not measured: no height". The part is never given the main block's height.
- **The top storey of a part.** A storey's `height` is floor to floor. A part's top storey has no floor above it,
  so the reader gives its `height` as floor to that part's highest wall head (eaves, wall plate or parapet). A
  parapet wall then stands exactly as high as its storey and passes `wall-taller`. No BIM model rule changes.
- **A top storey with a low wall head** (rooms in the roof behind a knee wall). The BIM model accepts a storey
  height of 2.0 to 6.0 m only (`storey-height`). So where the highest wall head is 1.0 m or more and under 2.0 m
  above the floor, the storey is added with its `height` `missing` and one question ("top storey: no floor above,
  wall head under 2.0 m"), and every wall on it carries its own `height`. The walls have areas; the checks against
  the storey's height wait. Whether the BIM model should hold a roof storey's height some other way is not designed
  here (see "could not design").
- **A wall's own height.** Where a wall's head is below its storey's top (eaves below the ceiling of a room in the
  roof; a lower wall beside a parapet), the wall carries its own `height`. It is never above its storey's.
- **A storey with no outside wall.** Where the wall head is less than 1.0 m above the floor (a roof storey), no
  outside wall is offered for that part on that storey.
- **A foot below the floor.** A garage door or an outside door can stand a small step below the floor. The wall carries
  `foot_below`, picked the same way. This is in review (W1.219), not merged; until it is, such a wall is offered
  without it and its door raises a question.
- **Gables.** The triangle above the eaves needs the ridge. The picks may name a ridge level, but the BIM model's
  eaves and ridge are designed and not built
  ([bim model](bim-model.md#part-b-additions-basis-and-questions-built-storeys-built-by-w1207-eaves-and-ridge-designed-not-built)).
  Until then a gable is listed as "not measured: gable", with a question. See open question 10.

## 6. Openings

**Purpose:** every window and outside door on its wall, with its size, through the BIM model validator
([bim model](bim-model.md#openings-in-walls-w1216)). The prototype read sizes well where a schedule exists (79 of 79
accepted sizes printed on two jobs) and placed them badly: from a box on the elevation, good to centimetres, with 14
to 15 openings a run on no wall at all.

This shows the two sources and where they meet: the plan gives the place, the schedule or the elevation the size.

```mermaid
flowchart LR
    plan["each floor plan:<br/>the accepted outside walls"] --> of["opening finders (code, plug-ins):<br/>a gap in the wall with frame lines,<br/>a door swing, a tag beside it<br/>candidates K1 ...: host wall, offset, width"]
    of --> lab{"the drawing expert labels by id:<br/>window, outside door, garage door,<br/>not an opening"}
    sch["schedule drawings:<br/>rows R1 ...: tag, width, height, sill<br/>(text items, parsed by code)"] --> match
    el["elevations: boxes E1 ...<br/>(closed frames on a wall face):<br/>width, height, sill by code"] --> match
    lab --> match["code matches: by tag where tags are printed,<br/>else by side, place along the wall and width"]
    match -- "matched" --> o["OpeningIn: wall, kind, offset (plan),<br/>width, height, sill (schedule or elevation), shape"]
    match -- "plan only, or size only" --> left["listed: found, not matched;<br/>a question; never dropped"]
    o --> add["add_opening, before the storey closes"]
```

- **The place comes from the plan.** The opening sits in a wall code already measured, on its own storey. So an
  opening on an upper storey has a wall, and the offset and width are code's (`scaled`). Near an outside corner an
  offset may lie on the longer face (W1.219, in review).
- **The size comes from print where there is print.** A schedule row gives width, height and sill (`schedule`). With
  no schedule, a printed size on the elevation (`dimensioned`), else the elevation box measured by code (`scaled`).
- **Plan width against printed width.** They are two measures of one thing. The printed size is used for the area;
  the plan gives the place. More than 50 mm apart is a question and both are kept. See open question 5.
- **The AI labels.** Kind, per plan candidate, from one closed set: window, outside door, garage door, not an
  opening. Into the BIM model: window is `OpeningIn` kind `window`; outside door and garage door are kind `door`
  (the label is kept in the run report, since a garage door is priced apart); not an opening adds nothing and is
  traced. Shape, per elevation box: rectangle or arched. An
  arched head goes in as `arched` and the BIM model holds it as its rectangle to the crown, assumed, with a question
  (parking lot P250). Where the match is not one to one, the AI picks the pair by ids.
- **A row with numbers that disagree** (sill plus height is not the head) keeps what is printed, with a question.
- **Order.** Storeys, then the walls of a storey, then its openings, then the close: a closed storey takes no more.
- **Found but not held.** An opening is real even when it cannot be added. Three cases:

  | Case | What happens |
  |---|---|
  | wall known, size known, place not read | added with the offset `missing`: the BIM model holds it and waits |
  | the BIM model validator refuses it (past the face's end, above the wall head) | the repair round looks again; then listed with the refusal |
  | on no wall (its wall was refused, or no plan candidate matched) | listed with what is known |

  The run report lists every one with its read area. The net wall area is then given twice: from the BIM model
  alone, and less the read area of the openings found but not held, marked assumed. Neither is silent. In the
  prototype a refused opening took nothing off and two lines looked better than they were. See open question 6.

## Picture pages

One flow, both ways in. This says what a picture page (a scan, an image PDF) changes in each step. Text inside a
picture cannot be read today (no OCR), and that decides most rows.

| Step | A vector page gives | A picture page gives | So, on a picture page |
|---|---|---|---|
| 1. drawing list | title-block text | nothing to read | the AI labels kind and storey from the picture; the row says so |
| 2. scale | printed dimensions to check against | no number code can read | scaled against a drawing with a checked scale, with a question; else no scale and nothing measured |
| 3. walls | candidates from lines | candidates from pixels (hatched and filled walls; not two thin lines, P233) | the same resolver, labels and measuring; the faces are `scaled` to the pixel finder's tolerance |
| 3. frame | grid tags, wall lines | wall lines only | the wall-line fit, or "not placed" |
| 4. parts | from the rings | from the rings | no change |
| 5. heights | level marks and dimensions as text | level lines at best (no level finder reads pixels yet) | heights are `assumed` or `missing`, each with a question |
| 6. openings | gaps, symbols, tags; schedule rows as text | gaps in pixel walls at best; no tags, no schedule rows | place from the plan where a gap is found; sizes `missing`, with a question |

A page that is both (a picture with vector text over it) is read both ways, row by row.

## Tests

The rule is the reader's: no fix without a failing flavour, drawn by code ([testing.md](testing.md)). Pass marks are
written before the code. Every case is a made-up building; no firm's name, title, sheet number or number is in git.

| Step | Tiny sheets drawn by code first | Named cases from the real jobs, in made-up form |
|---|---|---|
| 1. drawing list | a set of pages with title blocks: plans of three storeys, two elevations, a section, a schedule | a sheet with two drawings; a combined set beside its single sheets; a later revision of one sheet; a page with no text; two plans that both say "first floor" |
| 2. scale | an elevation with a printed vertical dimension, printed at the stated scale and at half of it | "stated 1:100, drawn 1:50"; an elevation with no text, scaled from the plan's width; a drawing with no way to check |
| 3. walls | the box and the L on two storeys, printed as vector and as picture | "first floor set back over a garage"; "upper outline longer than the ground one"; "a wall that is all sliding door" (thickness must be assumed, with a question); "the same between a thick and a thin wall" (must not be offered); "an open car port side"; "pier nibs on the ring"; an upper plan on a page shifted from the ground plan's; an upper plan that cannot be placed |
| 4. parts | a two-storey block with a one-storey wing | "a wing taller than the block's ground storey"; "a store beside a three-storey block"; "a wall that runs along two parts"; "two blocks, floors a step apart" (must end as a question) |
| 5. heights | an elevation with level marks; one with vertical dimensions; one with level lines only | "levels printed to another datum on one sheet"; "a sheet with no text layer"; "the elevation is a picture"; "a roof storey with no outside wall"; "a part with no height on any sheet" (must be missing, never a stand-in); "a garage door foot below the floor"; "a wing whose floor is tied to the block's on no drawing" (floor level must be missing, with a question; its walls keep their areas and the floor still closes); "a flat-roofed part with a parapet" (the parapet wall must be accepted); "rooms in the roof behind a low knee wall" (the storey's height must be missing with a question, each wall with its own height, accepted); "two printed heights that disagree" (must be missing, with a question); "a printed height against a measured one" (the printed one, with a question) |
| 6. openings | a wall with a tagged window and a schedule row; a wall with an untagged door and an elevation box | "a window that fills a bay face"; "an arched head"; "in the schedule, not on the plan"; "on the plan, no size anywhere"; "a schedule row whose numbers disagree"; "plan width and printed width 80 mm apart"; "an opening on a set-back upper wall" |
| whole job | the Duplex, every storey, both ways in | the run report must list every opening found but not held and every wall with no height |

- **Must-refuse and must-question cases count as much as the passes.** Each "must end as a question" above is a test.
- **Two runs, the same labels, the same numbers.** With labels fixed, every number is byte-identical. With the AI in
  the loop the pass mark is on labels: the accepted ids of two runs.
- **Before the reader replaces the prototype:** both run on the same jobs, and the reader's walls are set against the
  walls the prototype accepted, wall by wall. A wall the finders miss is a finder gap with a real case.

## Open design questions for Florin

Each has a recommended answer. None is decided here.

1. **A label for piers.** The closed label set is outside wall, inside wall, not a wall. Add `pier` (and, for a gap
   candidate, `wall line through an opening` and `open side`)? **Recommended: yes.** A pier is counted and
   questioned, not offered, until the BIM model holds piers.
2. **A wall no finder offers.** Is a wall whose length code takes between two measured wall ends, and whose
   thickness comes from its neighbours, honest enough to offer? **Recommended: yes**, marked "from a gap candidate",
   its thickness `assumed` with a question; where the neighbours' thicknesses differ, no wall is offered and the
   storey stays open with a question.
3. **A height code measures between lines the AI picked.** Is it `scaled`, like a wall's faces, or `assumed`,
   because nothing is printed? **Recommended: `scaled`** on a drawing whose scale is checked; `assumed` otherwise.
4. **A drawing scaled from another drawing.** May an elevation with no readable dimension take its scale from the
   plan's width? **Recommended: yes**, with a question on the drawing; without it such a sheet gives nothing.
5. **Printed size against plan width.** Which is the opening's width? **Recommended:** the printed size (schedule
   first); the plan gives the place; more than 50 mm apart is a question.
6. **Openings found but not held.** Should the net wall area also be given less their read area, marked assumed,
   beside the BIM model's own net? **Recommended: yes, both shown.** It is a number beside the BIM model, so it must
   always carry its question; the other choice is a wall area that is knowingly too big.
7. **Naming parts.** A closed set of names chosen by the AI, every part named when there are two or more?
   **Recommended: yes.**
8. **Several buildings on one job.** Parts of one BIM model, or a BIM model each? **Recommended:** buildings that
   touch are parts of one BIM model; buildings that stand apart get one each, and the drawing list says which
   drawing shows which.
9. **Floors a step apart** (parking lot P247). One of the 5 jobs has it. Build it before parts are read on real
   jobs? **Recommended: yes**, raise it to `ship`.
10. **Gables.** Wait for eaves and ridge in the BIM model, and list gables as not measured until then?
    **Recommended: yes**, and build eaves and ridge next.

## What could not be designed from the evidence

- **Opening finders on plans.** The prototype never found an opening on a plan by code (W1.220 was still running).
  There is no survey of how the work jobs draw windows and doors. The finders above are the shape of the design; the
  symbols need a survey first, as the wall styles had.
- **Schedule tables.** Six of the 8 work jobs have a door and window schedule; their layouts were not studied. "Rows
  with a tag, a width and a height" is the hand-over, not a design of the table reader.
- **Tying an elevation to a side of the building.** Title words and a width match are a first rule. Two sides of
  the same width, or an elevation of a turned wing, are not answered.
- **Title blocks.** Nothing beyond the drawing survey's file-name rules is known about how title blocks vary.
- **A roof storey's height.** The BIM model's 2.0 to 6.0 m range was written for full storeys. A top storey with a
  low wall head goes in with its height missing. A better rule belongs to the BIM model and has no evidence yet.
- **Text in pictures.** No OCR is designed. On a picture page every printed number is out of reach.
- **Every tolerance on this page** (50 mm, 60%, 10 points, 1.0 m) is a first value with no run behind it.

## Code map (planned, not built)

| Planned | What |
|---|---|
| `bim/reader/job/drawing_list.py` | step 1; title-block readers as plug-ins beside it |
| `bim/reader/job/scale_check.py` | step 2 |
| `bim/reader/job/storeys.py` | step 3: one floor plan each through the one-sheet reader; the frame; gap candidates |
| `bim/reader/job/parts.py` | step 4 |
| `bim/reader/job/levels.py`, level finders as plug-ins | step 5 |
| `bim/reader/job/openings.py`, opening finders and the schedule reader as plug-ins | step 6 |
| `bim/reader/job/offer.py` | the adds in order, the look-again rounds, the run report |

The one-sheet core (`bim/reader/core/`) is closed and is not changed by any of this.

# Drawing reader, a whole job: outside walls on every storey, parts, heights, openings (W1.222)

**What this page is for:** the design for reading one job's drawings (every floor plan, elevation, section and
schedule) into the BIM model: the outside walls of every storey, the parts of the building, the heights and the
openings. **Designed, not built, but for fifteen pieces: the level finders
of step 5** ([as built](#level-finders-as-built-w1230), W1.230) and, in step 3, **a wall's faces measured on one drawn line each**
([as built](#faces-on-one-drawn-line), W1.239), **a curved wall as short straight ones** ([as built](#curved-walls), W1.336), **found pieces and traces settled into one set**
([as built](#pieces-and-traces-settled), W1.237), **an outside wall found in several layers made one** ([as built](#one-wall-of-layers), W1.266), **a wall's end run on over a slit** ([as built](#ends-run-on), W1.246), **outside walls run to
their corners** ([as built](#outside-corners), W1.247), **the ring shut** ([as built](#the-ring-shut), W1.331), **how far an open line goes** ([as built](#open-lines), W1.244, W1.245, W1.336), **the two looks of the AI** ([as built](#two-looks), W1.242, prototype)
**a gap said closed that is not, asked about** ([as built](#gaps-left-open), W1.250), **a sign of a second space in a room, asked about** ([as built](#second-space), W1.265), **thin glass screens as edges** ([as built](#glass-screens), W1.249)
**the room names, areas and sizes a sheet prints** ([as built](#room-names), W1.240), **inside doors** ([as built](#inside-doors), W1.254, prototype step), **windows and outside doors** ([as built](#outside-openings), W1.318, prototype step) and **roofs** ([as built](#roofs), W1.330, prototype step). **Stairs and their openings** ([as built](#stairs), W1.326) are built too, but failed on new houses (W1.340) and were mended on them (W1.345): do not join them to a reading before a new blind test. It is written from what the outside-wall prototype proved on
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
   offers](#a-wall-no-finder-offers), not built); the outline of a room with a side code drew across a gap, one that rests on an
   [open line](#open-lines) or was made one space where such a line stood, a gap left open or a glass screen with no name on one side, or one the printed area disagrees with; a printed door size under a doubt, and a door's foot on the floor
   ([inside doors](#inside-doors)). It never sets `size_judged` or
   `thickness_judged`: those flags mark a number the AI judged, and here the AI judges none.

<a id="known-exception"></a>
**What runs today: a known exception to principle 3, waiting for Florin.** The rough rooms reading (`proto/w1232/`) also asks the AI
for positions. No finder gives every wall, so the AI traces the walls and piers no strip gives whole, in rough sheet units
([prompt](../../bim/reader/floor/prompts/trace_walls.v2.md)). Code then looks for the drawn lines near each trace and measures those.

| Of a trace | Where the number comes from |
|---|---|
| a wall's two faces, so its thickness | drawn lines or [arcs](#curved-walls), one kind or one of each ([curved on one face](#walls-curved-on-one-face)); where no line is drawn, [the straight edge of its hatch](#walls-with-a-hatch-and-no-line-behind-it), assumed and asked about; with none of these the wall is `not measured` and not offered |
| a wall's end | a line drawn across there, or the face of the wall it meets, or the corner [a slanted neighbour](#slanted-walls-meet) shares with it; with neither, **the AI's own end is kept**, and the wall's source says "as traced" |
| a pier's side | the nearest drawn line; with none, the AI's own; at a held wall, run just into that wall |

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
- Inside walls, rooms, floors, inside doors and roofs (steps of their own: [doors](#inside-doors), [roofs](#roofs)), NRM quantities, the draft take-off. Curved walls, as in the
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
| L | a line at a place where a stair may stand | tread, side, handrail, cut line, arrow, not of the stair, cannot tell ([stairs](#stairs)). Not the L of step 5: this step runs by itself | stairs |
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

## 2. The scale of every drawing

**Purpose:** never measure on a drawing whose scale is only what the sheet says. Seen: elevation sheets that state
one scale and are drawn at twice that size.

Built for one drawing in its box (W1.335); three of its marks were missed, (a), (b) and (e): [how, and what is still asked about](#page-scale).

How a drawing's scale is known is one of six words, kept in its row (built: `checked`, `by the bar only`, `given`, `stated`, `none`):

| How known | When | What is measured on it | The drawing's question |
|---|---|---|---|
| `checked` | 3 or more printed dimensions on either axis, or 2 long ones where the sheet prints several scales, or a scale bar in or under the drawing, measured on its marks, agree with a printed or given scale; or none is printed, and the proof is a usual scale. A proof against every voice is `none`: one question naming both, nothing measured | `scaled` | none |
| `by the bar only` | a scale bar that stands away from the drawing, such as the title block's, agrees; no dimension does (W1.335) | `scaled` | none; the list's first page says so |
| `given` | the scale is in a hand-given drawing list (build steps 1 to 8), or an estimator answered the job's question below | `scaled` | none |
| `stated` | one scale is printed, no dimension or scale bar proves it, and nothing speaks against it | `scaled` | none; the list's first page says "not checked" |
| `from the plan` | no scale is printed that code can read (lettering drawn as outlines, a picture). The building's overall width on this drawing, in paper mm, against the same width on a plan whose scale is `checked` or `given`. Accepted only when the ratio lands on a standard scale (1:20, 1:25, 1:50, 1:100, 1:200) within 2% | `scaled` | one: "scale taken from the plan's width" |
| `none` | none of the above | nothing: what the drawing would give is `missing` | one |

A `stated` scale is the weak one: it is what failed on the work jobs. A drawing that could be checked and was not is a fault.

- **A job where no plan has a scale** (every plan's lettering drawn as outlines, or picture pages): every drawing
  is `none` and nothing is measured. The job gets one question that an estimator can answer in a minute: "give one
  known dimension on drawing D". With it, that drawing's scale is `given` and the rest follows.
- **Plans at different scales** (a ground plan at 1:50, an upper plan at 1:100) are no trouble: everything after
  this step is in sheet metres.

Before the scale, `proto/w1232/find.py` asks whether the page can be read at all; if not, the run stops: [built, and not supported](bim-reader.md#not-supported) (W1.312).

<a id="page-scale"></a>
### A scale is a drawing's, and is proved on its lines (W1.335)

What a sheet prints, and what the settings say, are voices. The drawing's own lines decide. Code: `bim/reader/scale.py` (`printed_scales`: every printed scale, its id, place and
paper) and `bim/reader/job/scale_check.py` (`drawing_scale`, `decide`).

```mermaid
flowchart TD
    v["voices: the scale by the drawing's title,<br/>else every scale on the sheet; the settings"] --> tw{"drawings of two scales<br/>in the box, and nobody<br/>has answered?"}
    tw -- yes --> id
    tw -- no --> ex["the box; where it proves nothing,<br/>the drawing's own extent"]
    ex -. "two scales in the extent" .-> id
    ok1{"do other lengths on the<br/>page, or a bar on its marks,<br/>say that something is off<br/>its printed scale?"}
    q["no scale: one question,<br/>naming both"]
    ex --> d{"3 or more printed dimensions<br/>fit one scale, twice as many<br/>as fit the next? Or 2 long ones<br/>one of several printed scales?"}
    d -- "yes, and a voice agrees,<br/>or nobody says" --> ok["used: checked"]
    d -- "yes, and over 1% off<br/>every voice" --> q
    d -- no --> p{"a pasted picture?"}
    p -- yes --> qp["one question: its scale,<br/>given in the settings"]
    p -- no --> b{"a scale bar, measured<br/>on its drawn marks?"}
    b -- "in the drawing<br/>or just under it" --> ok
    b -- "away from it, one scale<br/>on the sheet" --> ok1
    ok1 -- yes --> q
    ok1 -- "no, by the bar" --> bo["used: by the bar only,<br/>said so"]
    b -- "against the voices" --> q
    b -- "only by its numbers" --> bn{"do they say about<br/>the printed scale?"}
    bn -- "yes: it proves nothing" --> n
    bn -- "no, or none is printed" --> q
    b -- no --> n{"one scale left?"}
    n -- "several" --> id["one question: which id?<br/>scale_id in the settings"]
    n -- "one, and a house's size" --> ok1
    ok1 -- "no, by the print" --> st["used: not checked, said so"]
    n -- "one, no house's size, no person's<br/>doors, or only round furniture" --> q
    q & qp & id --> a["a person answers:<br/>scale or scale_id"]
    a -- "nothing against it,<br/>or only its doors" --> g["used: given,<br/>the doubt beside it"]
    a -- "more against it:<br/>the table below" --> o["asked once more"]
    o -- "scale_sure" --> g2["used: given, with all<br/>that speaks against it"]
```

- **First, where to look** (W1.374): a box that holds drawings of two scales asks, though one of them has more dimensions. A box that proves nothing is looked past, to [the drawing's own extent](#drawings-extent); all below
  then holds for that.
- **Dimensions** come from the level finders' `dimension_marks`, in paper mm. **How many:** three or more, of two lengths or more, each within 1% of its line (or 0.15 mm), and at least twice as many as fit
  any other scale. One typed-over or rounded number does not count against the rest. All short by one same piece (arrow heads, up to 5 mm) still count.
  A length written "10.5m" counts too, within its rounding, from 2 m on; and a line with an arrow head at both ends is measured between the heads' tips, whatever crosses it, such as a gate's swing;
  where three so measured prove nothing, the lines are measured as they are drawn, as before.
  The level finders do neither (W1.360).
- **A sheet a little off its printed scale is never taken in silence** (W1.480, [ADR 0224](../../decisions/0224-a-sheet-a-little-off-its-scale-is-never-taken-in-silence.md)). Two scales are one within 1%, not 1.5%, and the scale the lengths give is kept as measured: 1:98.7 is not
  rounded to 1:100. A length near a usual scale votes for that scale and for its own; the usual one wins where as many fit it.

| The drawing's own lengths, where the printed scale is over 1% off them | The run |
|---|---|
| 3 or more that agree, of 2 sizes or more, however many; or a bar on its marks | stops and asks, and offers both scales, "(98.7, or 100)", so that one word answers it. It names what says so, and those of the drawing's own lengths, in its box or within 30 mm of it, that fit the printed scale alone |
| one or two lengths, or none that agree, and no bar | they prove nothing: it goes on at the printed scale, "not checked", as before W1.480 (P1228) |

- **A scale the sheet does not print is never used unasked.** Taking it where eight lengths or more and a bar on its marks agree was built, tried and taken out ([ADR 0224](../../decisions/0224-a-sheet-a-little-off-its-scale-is-never-taken-in-silence.md)): a detail in the floor's box looks like the
  floor's own, and doors of 0.6 to 1.0 m fit 1:97 as well as 1:100. The way back: P1229.
- **Arrow heads look like a sheet that is off:** 0.6 mm missing on every line of 20 to 36 mm reads as 1:102 for 1:100, and nearly all agree. So with 8 lengths or more the scale is also read from how much longer the longer lengths are drawn (a line fitted through them), which what every line lacks
  alike does not change. Where that is over 1% off a usual scale, the usual one is not said to be proved: it asks.
- **Lengths that merely stand within 30 mm of the box** may be the next drawing's: they may prove the printed scale, as before, never another one.
- **Another drawing may stop a floor, never give it its scale** (the architect, 31 Dec 2026). Code cannot tell "the page is off" from "that drawing is off". So where nothing in a drawing measures its scale:

| The rest of the page | The run |
|---|---|
| 3 or more of its lengths, of 2 sizes or more, agree on a scale over 1% off the printed one, all together or in one drawing; or a bar on its marks does | asks, naming both scales, what says so and where, and the drawing's own one or two lengths that fit the printed scale |
| all of it fits the printed scale, or says nothing | the printed scale, "not checked", as before |

  On a page of several printed scales each length is laid beside the one it is nearest, within 10%. A scale off the printed one is never "checked" by what another drawing's lengths say.
- **The question gives both scales and what says so. One answer ends it**: the scale we measured, or the printed one (against the drawing's own dimensions with `scale_sure`; the question says how).
- **Two lengths** are enough only to pick among the scales the sheet prints, where it prints several: each 2 m or more and 20 mm or more of paper, of different lengths, both fitting one printed scale, and no
  length, short ones too, fitting another alone. One never picks. The drawing's own box speaks first. Up to 15 mm outside it a length may be the next drawing's, so there the two must run one each way. It says "by 2 printed dimensions alone" (ADR 0165).
- **A scale bar is measured on its drawn marks** (W1.480), not between the middles of its numbers: 53.8 mm between the numbers and 50.0 on the bar was a false 1:92.9.

```mermaid
flowchart LR
    n["numbers in a row<br/>from 0"] --> m["drawn marks within 5 mm:<br/>ticks, sides of blocks,<br/>ends of strokes"]
    m --> f{"one mark for each number,<br/>as far along as it says,<br/>and as near as a number<br/>beside its mark?"}
    f -- "yes, one scale" --> s["the bar's own length:<br/>held to 1%"]
    f -- "no, or two scales fit,<br/>as in hatching" --> o["the middles of its numbers:<br/>may stop, never prove"]
```

- **The middles of the numbers may stop the run, never prove a scale** (the architect, [#420](https://github.com/florinmarcus/builders_takeoff/issues/420)). The marks are looked for near the numbers, never at the printed scale.

| The bar | Agrees with the printed scale | Speaks against it | No scale printed |
|---|---|---|---|
| its marks found | `checked` | stops and asks | used, if a usual scale |
| only the middles of its numbers | used, but `stated`, "not checked" (within 3.5%) | stops and asks | asks, and names what they say |

- **A scale bar proves only the drawing it stands in or under** (30 mm). One elsewhere on the sheet is `by the bar only`. It says nothing where the sheet prints several scales, or where the drawing has dimensions.
  A bar against the printed scale is a question.
- **A pasted picture** (pictures over half of the drawing, holding more of its marks than its lines do) may stand at any scale, so neither its sheet's words nor a bar prove it: a question. Its few lines are not the drawing, so they
  say nothing of its size. On a page read whole, as the pixel
  finder's pages are, the one printed scale is used and marked "the drawing is a picture, not checked" (P505).
- **The weak witnesses** only rule out: the longest side 3 to 60 m, a section or elevation at most 20 m high, door leaves 0.6 to 1.0 m. They never pick. They speak against a scale bar too.
- **Round furniture is no door** (W1.480): straight sides run on from both ends of its curve, and no line runs from the curve's middle to one of its ends. It tells no scale. Where the drawing's lengths, or its own bar on its marks, prove the scale, it
  raises no doubt. Where nothing does, the sheet still asks, as it did when such curves counted as doors, and says why: "nothing in the drawing proves it". Judged in `_leaves`; `swings`, which finds the doors for the rooms, is not touched.
- **A bare "1:100" on a drawing** is no title: it may be a fall. "Falls 1:50" is one, and so is "1:100FALLS" with no space, a gradient, a slope, a crossfall or a ramp: never offered, never counted
  as one of several scales (W1.350). "Pitched roof plan 1:100" is a title.
- **The paper:** a scale holds for the paper printed with it, each side within 5%. On another page code works out the page's scale; it is used when the drawing's lines or the settings say the same,
  else it is a question. No paper size printed: "paper size not checked", unless a witness proves the scale.
- **The settings** are proved too, and never overrule a printed scale without a witness, but for a pasted picture, or where a person was asked and is sure (`scale_sure`, W1.350). They answer every other question: which of two witnesses is right, what is printed against a bar,
  or the scale where the drawing's size denies what is printed. Such a scale is `given`, and says it is not checked. HOUSE.json's scale is laid beside the reading's by `proto/w1272/house.py`.
- **A person's answer wins** (`scale` or `scale_id`, W1.350) over the doors: it is used, `given`, with their doubt beside it ("but at 1:100 its 7 doors would be half as wide as a door"). Where something
  stronger speaks against it, it is asked about once more, and the question says how to end it: `"scale_sure": true`. Then it is used too, with everything that speaks against it. Dimensions or a bar that agree
  with it make it `checked` or `by the bar only`, as they do a printed scale.

| Against the person's scale | What happens |
|---|---|
| its doors only | used, the doubt beside it |
| a size no house has, on a floor, a roof, a section or an elevation | asked once more |
| printed dimensions | asked once more, whatever else backs it |
| dimensions and a bar that disagree, one of them for it | used, the disagreement beside it |
| a bar away from the drawing, on a sheet of several scales | used, the doubt beside it: such a bar is no proof, and may be another drawing's |
| a lone scale bar that the drawing's size or doors deny, and nothing doubts the person's | used, with why the bar is denied beside it |
| any other scale bar only | used where the sheet prints the person's scale, or prints none and the bar stands away from the drawing; else asked once more |
| the printed scale only | asked once more, but used where the drawing denies the printed one and nothing doubts the person's |

- **Where a person sees it:** what is not `checked` stands after "; " in `scale_how`; `proto/w1272/house.py` puts it on the first page of the list and of the draft, storey by storey.
- **A page read whole** (no box) has no size to check, as its frame and title block are in it: only its doors speak, and a scale used says so (P505). `candidates_of` measures nothing on a page whose scale
  nobody proved.
- **Who calls it:** `proto/w1232/find.py` and `proto/w1330/roof.py` with the plan's box; `proto/w1228/measure.py`, `proto/w1232/doors.py` (a second sheet) and the first reader (`proved`) on the whole page.
- **Slow** on sheets thick with hatch: up to a minute and a half, in the door finder, which the weak check runs at three scales (P502).

**Result, 29 Dec 2026** (the brief allows one mend, and the work stopped after it; the manager then allowed mend 2, for the wrong scale only; Florin decides the merge), 255 drawings of 14 jobs, all known now, so it proves nothing on a new house. Scales measured by fresh sub-agents and sealed before the code ran. "Right": within 1.5%.

| Mark | Needed | First try | After mend 1 | After mend 2 |
|---|---|---|---|---|
| (a) floor plans right | 95% | 54 of 59 | 56 of 59, 94.9% | 56 of 59, 94.9%: **missed** |
| (b) sections and elevations right | 85% | 121 of 145 | 123 of 145, 84.8% | 115 of 145, 79.3%: **missed** |
| (c) a wrong scale used | 0 | 11 | 1 | 0: met |
| (d) the 34 firm floor plans keep their scale | all | | 34 | 34: met |
| (e) at most one question a sheet | all | | all | **missed** on 1 of the 16 sheets that ask: two (P504) |

Every drawing not right is asked about. Mend 2 (pasted pictures; a bar proves only its own drawing) took the last wrong scale away, and asks about 8 elevations of one job that were right by luck: they are pasted
pictures too. How the 213 scales used are known: 104 checked, 63 by the bar only, 46 not checked. What is still asked about: P500, P501, P503.

## 3. The walls of every storey

**Purpose:** one set of outside walls for each storey that has a floor plan. Tracing only the ground floor missed 48
to 200 m of upper wall a job (first floors set back over a garage or a wing; an upper outline longer than the
ground one).

**The same front half, once per floor plan.** Each floor plan box is a `Drawing`. Every finder runs on it, the
resolver merges and ranks, the drawing expert labels every candidate by id, code measures, exactly as on one sheet.
There is one drawing expert conversation for the job, so what it learns on the ground plan holds for the upper plans.

<a id="drawings-extent"></a>
### The drawing's own extent (built, W1.374)

**Purpose:** a box drawn tight on the walls leaves out the dimensions, the title and the bar that prove the scale. So where the lines in the box prove none, the scale step looks at the whole drawing the
box was drawn round. **Only the scale step does**: rooms, walls and texts are read in the person's box, as before (P731). Code: `bim/reader/job/extent.py`; asked by `drawing_scale`.

```mermaid
flowchart TD
    box["the box a person drew"] --> p{"what do its own<br/>lines say?"}
    p -- "a proof, or witnesses<br/>that disagree" --> use["decided on the box, as ever"]
    p -- "drawings of<br/>two scales" --> ask["one question: which id?"]
    p -- "none of these" --> ink["the page's ink in cells of 1 mm,<br/>the sheet's frame left out"]
    ink --> g["groups, by the white round them:<br/>gaps of 2 to 30 mm, each tried"]
    g --> like{"the group most like the box:<br/>do they share over 40%?"}
    like -- no --> use
    like -- yes --> both["the group and the box together"]
    both --> t{"drawings of two scales in it?"}
    t -- yes --> ask
    t -- no --> dec["decided on the extent;<br/>`looked` says which box it was"]
```

- **No gap is right for every sheet**, so all are tried and the person's box says which group is meant. Groups whose boxes overlap are also tried as one. The answer is never smaller than the person's box.
- **Three lengths** inside the extent prove a scale as they do inside a box. **Two alone** must still run beside the person's box, one each way: an extent may reach into the next drawing.
- **Two scales in one box ask**: two titles that give two scales on this page, or two printed scales with two long lengths each (2 m, 20 mm of paper). Short numbers fit another scale by chance and do not count.
  It holds for the box a person drew too. Where a person has answered, their box is the drawing, and their answer stands as [above](#page-scale).
- **Doors** are counted in the person's box, as before.
- **Written down:** `DrawingScale.looked`, and `scale_looked_mm` in a reading's `found.json` and `measured.json`, paper mm.

How often the extent holds the whole drawing (every printed length, 95% of its ink, at most 5% of a neighbour's), with the box drawn 0 to 25 mm too small on each side by chance: 55 of 59 known floor plans, 147 of 165 sections,
elevations and roofs. Known drawings only. Where it falls short, a title or a loose edge is left out; two elevations and sections took a neighbour in. It takes under 1.2 s, on the densest known sheet 1.9 s
(2.3 s on its first run), and only where the box proves nothing and nothing in it disagrees.

**Result, 29 Dec 2026**, drawings all known, so it proves no new house: 255 drawings, 0 wrong and none lost; 1,120 boxes moved 5 to 20 mm (the door check left out), 0 wrong where the code before had 3, none lost, 1 more
right. The four boxes of the blind test that were tried read 1:100; two of them were asked about before. **How it came about:** the first version lost two right plans of the 1,120, and let a neighbour's two lengths in on a drawn case. Both were
mended by rules that stood already and name no house. The one who built it knew the four blind boxes.
**On 29 plans of 13 houses**, looked up and scored by another session: 29 have the right scale (27 before), none is lost; P-010's second floor and P-017's ground floor are the two found. Their rooms were read again, the worse of two readings: over the 13 houses the
floor area is 9.8% off gross and -0.6% net (11.6% and -2.4% before), P-010 15.9% and -10.0% (28.2% and -22.3%), P-017 0.3% and +0.3% (it had stopped). A mend on two known houses, no proof on new ones.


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

- **No check moved** in W1.239. Since W1.346 the BIM model holds a [slightly uneven wall](bim-model.md#a-slightly-uneven-wall) as assumed, with a question; one that really tapers is still refused.
- **A window or a door is no step.** The line that stops goes on past it, so the wall stays one.
- **A step over 25 mm** (`TYPE_THICK_M`) is a pier, a lining or another wall, not a step of this one: no cut.
- **A short line takes the direction of the longest line of the same face**, when that moves its own ends by no more than 0.02 mm on paper. Run
  on over a long wall, a short line's rounding would lean. A line drawn from end to end of the face (to 1.6 mm on paper, `END_MM`) is not run on, so it
  keeps its own direction (W1.373): on a bay's side of 6 mm on paper, a sill's line beside it had turned one face 0.4 degrees off the other.
- **How far a trace may lean off its line** (`_crosses`): 0.5 degrees, or on a short side 0.1 mm across its length (`GRAIN_MM`). Measured in W1.373 on 2,082 traced faces of 43 saved readings, one house (P-014) left out:
  99% lean by 0.036 mm or less, 6 faces by more than 0.1, the most 0.142. So the 0.1 mm stays. Only 12 of those faces are slanted, and they lean more (0.06 mm in the middle): too few to set a number of their own (P690).
- **The plaster of a found strip** (`moved_out`): the strip's face moves out to a line drawn along it within 0.7 mm on paper, when the plaster
  covers at least 40% of the face. On a surveyed plan that line is drawn in pieces, some 2 mm apart, and no one piece covers 40%. So pieces that
  all lie within one 5 mm band count as one place, and the face goes on the longest of them.
- **Why 5 mm is right for that.** 5 mm is `STEADY_M`: how far the BIM model lets a wall's thickness run and still calls it one thickness.
  The only thing the plaster line decides is where the wall's face is, so its thickness. Pieces within one 5 mm band give thicknesses the BIM model
  calls the same, so they are one face to it. Pieces more than 5 mm apart would be two thicknesses, and are never added up. The face
  still lies on one drawn line, never on an average.
- **A line that runs on past both ends of the wall is no plaster** (W1.379): a site's boundary drawn just outside a house, say. The wall's ends are those of its own drawn line, over its openings; the outer line
  is followed end to end, also where its pieces turn a little. It must pass each end by more than 600 mm, the thickest a wall may be (`THICK_INSIDE_M`): a real face runs on through a wall that crosses there.
  Limits: a boundary that stops with the wall at one end, or drawn in loose dashes, is still taken; and where code found only a short leaf in a long wall, with that wall's face over 600 mm longer at both ends, the face stays on the leaf (P780).
- **Limits.** Too few or wrong lines still give no answer: a face with no line near it is `not measured`, unless [a hatch ends on one straight line there](#walls-with-a-hatch-and-no-line-behind-it). The ends of a wall are still found by the
  scratch reading. A face drawn as a curve is on no straight line: [curved walls](#curved-walls).

<a id="curved-walls"></a>
### Curved walls (built, W1.336)

The AI traces a curved wall as straight stretches end to end. The measuring above looks at straight lines only, so each stretch was `not measured`, and the rooms on
both sides ran into each other or were cut by a line of ours. Now code tries the drawn arcs. The BIM model still holds straight walls only, so a curved wall is held as
short straight ones ([ADR 0151](../../decisions/0151-a-line-on-nothing-cuts-no-room-and-a-curved-wall-is-short-straight-ones.md)).

```mermaid
flowchart TD
    t["the traces that no<br/>straight line gives"] --> c["the page's curves, cut into short pieces:<br/>4 or more end to end, turning one way,<br/>on one circle: its centre"]
    c --> p{"round one centre: an arc drawn along<br/>more than half of each face, the two<br/>50 to 600 mm apart, 0.5 m round or more?"}
    p -- "no" --> n["not measured, as before"]
    p -- "yes" --> g["all traces beside the same two arcs<br/>are one wall, from end to end of what<br/>both arcs draw there, over openings to 2 m;<br/>a wider one parts two walls"]
    g --> s["cut into equal straight pieces: each leaves<br/>its arc by 5 mm at most, and the next<br/>starts at the same two corners"]
    s --> e["each end within 1.6 mm on paper of a held wall<br/>runs up to its face; where a straight wall<br/>goes on from the curve, both stop at the two<br/>points where their faces meet"]
    e --> o["settled and offered as inside or outside<br/>walls, like any trace"]
```

- **The AI says which wall, the arcs say where.** No number of the trace is kept, its ends neither: a wall ends where one of its two arcs does, or at the wall it meets there.
- **Two walls on one circle.** A round landing may have a wall on its left and one on its right, with one centre. An opening wider than two door leaves (`DOORS_M`, 2 m) is a way through between
  them, and no wall is held over it. One trace may run over such an opening: it is then the wall on both sides of it (W1.452).
- **At its ends** (`run_together`, and `at_faces` in `build.py`, the rule of every trace). An arc often ends 50 to 100 mm short of the next wall, for a straight stub goes on from it. Every face stays on its
  own drawn line; a corner moves by 1.6 mm on paper at most (`END_MM`). A stub shorter than that reach is no longer cut to nothing at its other end.
- **No check and no tolerance of the BIM model changed.** The two faces of a piece are cut at the same angles, so they are parallel and the pieces share their corners. 5 mm is half a join (`JOIN_M`): on
  a curve 2.5 m round that is a piece about 0.3 m long. A room beside the wall is out by less than 0.2% for it.
- **The numbers are those we had:** 1.2 mm on paper from a rough face and more than half of it drawn (`faces.py`), 50 to 600 mm thick (`THICK_INSIDE_M`), an opening up to a trace's end reach (`END_MM`) is
  no hole in an arc. New: 4 pieces, 20 degrees, 0.05 mm off the circle, 0.5 m round at the least (a basin or a handrail is tighter): [rules register](rules-register.md).
- **Limits.** A wall the AI does not trace is not looked for. A wall whose faces are no two circles round one centre is not found (an oval, a wall that swells). A round corner of a straight wall is under four
  pieces or under half a metre: it stays the straight walls' corner. The length of a curved wall is the sum of its pieces' middle lines, under 0.2% short. The BIM model cannot say that they are one wall:
  the list gives metres, one line for each thickness, so it reads as one there; a count of walls would be wrong (P513).

<a id="walls-curved-on-one-face"></a>
### Walls curved on one face (built, W1.383)

A round stair boxed in square has walls with an arc on the stair's side and a straight line on the room's. Neither two lines nor two arcs give such a wall, so it was `not measured`, and the rooms on both sides
ran into one: three of them on F-005's second floor. The rule: **each face is measured on what is drawn along it, line or arc; the two need not be the same kind**
([ADR 0180](../../decisions/0180-each-face-of-a-wall-is-measured-on-what-is-drawn-along-it.md)).

```mermaid
flowchart TD
    t["a trace that neither two lines<br/>nor two arcs give"] --> k{"a straight line along one face,<br/>an arc along the other?"}
    k -- "no" --> n["not measured, as before"]
    k -- "yes" --> e{"does the arc go over smoothly into<br/>the face of a held wall, at both its ends?"}
    e -- "no: a door's swing,<br/>the end of a bath" --> n
    e -- "yes" --> p["cut into short pieces along the straight line:<br/>a new one where the depth has changed by<br/>more than an uneven wall's may (rule 6)"]
    p --> h["each piece: its straight face on the line, the other<br/>at the average depth of its own stretch; assumed"]
    h --> q["one question for each such wall: is it solid<br/>between the two sides? It names the rooms beside it,<br/>and they are assumed too"]
```

- **How the thickness is held where it varies.** The BIM model has straight walls with parallel faces only, and that check did not change. So the wall stands as steps, each with its own two faces and its own thickness, all assumed.
  The average depth keeps the floor beside it right: on the drawn case within 0.0005 m2. A step differs from the arc by 25 mm at most (`UNEVEN_M`), or 10% of a thin wall (`UNEVEN_PCT`); where the arc runs steep, a piece is 15 mm long instead, as none may be as short as a join.
- **Which end the arc needs.** Within 1.6 mm on paper (`END_MM`) of a held wall's face, and running the same way there to 20 degrees (`TURN_DEG`). A door's swing meets its own wall square, and the wall it opens against too.
- **Where the wall stops.** The AI's stretches, end to end along one side of the box, are one wall. An end runs on to the next held wall for as long as line and arc are both drawn, to the further of the two corners of that wall's end,
  or to its side, so that no slit is left. Where the AI traced the solid corner of the box as a pier, the pieces may run into it.
- **Thickness 50 mm to 1 m,** the range of an existing wall (`THICK_EXISTING_M`), as what is behind the arc may be boxing. Hence the question.
- **A pier's side** that ends beside many short pieces is run just into the nearest of them (`boxed` in `build.py`); before, each piece pushed it further.
- **Limits.** Seen on one house. An arc that meets a wall square, or whose wall is not held, stays not measured, and is said. One side of the box is 11 to 27 pieces; they are one wall to a builder (P513).

Code: `bim/reader/job/boxed.py` (`boxed_in`), called by `proto/w1232/build.py`.

<a id="walls-with-a-hatch-and-no-line-behind-it"></a>
### Walls with a hatch and no line behind it (built, W1.394)

In a roof, a wall is often drawn as its lining on the room's side, hatched insulation behind it, and no line on the far side, where nothing is but the roof void. Code wanted a line along each face, so
the wall was `not measured`, and the landing beside it was held as no room (F-012, second floor). The rule: **a face with no line along it, where the strokes of a hatch all end on one straight line, is
measured on that line** ([ADR 0185](../../decisions/0185-the-straight-edge-of-a-hatch-is-a-face-where-no-line-is-drawn.md)).

```mermaid
flowchart TD
    t["a trace that two lines do not give"] --> l{"a drawn line along one face?"}
    l -- "no" --> n["not measured, as before"]
    l -- "yes" --> h{"beside it, a hatch whose strokes<br/>run from that line, or the lining on it,<br/>and all stop at one depth?"}
    h -- "no: a floor, a roof slope" --> n
    h -- "yes" --> d{"a line drawn at that depth?"}
    d -- "yes: a brick wall, a bath, a unit" --> n
    d -- "no" --> w["the wall: from the drawn line to<br/>the hatch's edge; assumed"]
    w --> q["one question for the wall: is that all of<br/>its thickness? A room on the hatch's side is<br/>assumed; one on the line's side is not"]
```

- **A traced lining is the whole wall.** Where the AI traced only the two lines of the lining, closer together than any wall is thick (50 mm), and such a hatch stands on one side, the wall is lining and hatch
  together. A hatch on both sides leaves it open which is meant: not measured.
- **What makes a hatch's edge.** Eight strokes or more (`STROKES`), in one or two directions (`WAYS`), each leaning 15 degrees or more from the wall and from square across it (`LEAN_DEG`); more than half of the strokes that start at the wall
  stop at that depth, within 0.1 mm on paper (`GRAIN_MM`); together they lie along more than half of the wall (`MOST`). A door may take the rest.
  Strokes that meet at the edge, as in a zigzag or a crosshatch, end at one place there: the usual distance between strokes is counted from place to place.
- **Thickness 50 mm to 1 m,** the range of an existing wall (`THICK_EXISTING_M`). For a trace as thick as a wall, the edge lies within 1.2 mm on paper of where the AI put that face (`FACE_MM`).
- **Limits.** Seen on one house. A lining with no hatch behind it stays not measured, and is said. A hatch drawn in dashes, or as one picture, gives no strokes from side to side. Where two lines give the wall, none of this runs.

Code: `bim/reader/job/hatched.py` (`hatched`), called by `traced` in `proto/w1232/build.py`.

<a id="slanted-walls-meet"></a>
### Slanted walls meet (built, W1.367)

Code: `bim/reader/job/meets.py` (`slanted`, `meeting`), called by `proto/w1232/build.py`. Each trace is measured alone, and an end cut square leaves a gap or a lap where two walls turn at a slant: a bay's corner, or
three walls at a Y. The room behind then runs out through it. So walls that end at one point are met there, face to face.

```mermaid
flowchart TD
    a["the traces' ends, as the AI gave them,<br/>on their measured lines"] --> b{"ends of two or more walls within<br/>1.6 mm on paper of each other, and one<br/>of the walls slanted to another?"}
    b -- "no" --> same["as measured"]
    b -- "yes" --> r["go round the point: each wall's left face<br/>meets the right face of the next wall"]
    r --> f{"does any corner move further<br/>than 1.6 mm on paper?"}
    f -- "no" --> met["met: neighbours share a corner,<br/>every face on its own drawn line"]
    f -- "yes, three or more" --> p["tried again two by two,<br/>the nearest first"]
    f -- "yes, two" --> same
```

- **One rule for all.** A curved wall and a straight one meet by the same code (`run_together` calls `meeting`). Two walls in line: the second takes the corners of the first. They must head away from each other,
  with their faces no further apart than the reach: two walls side by side are not one going on from the other.
- **How far**: 1.6 mm on paper (`END_MM`), the reach of every trace's end, counted from where the AI ended the wall and not from where a line cut it. Slanted: more than 2 degrees off in line and off square. No new number.
- **A corner already met is left alone**, and what else ends there, such as a slanted garden wall, does not open it.
- **Against the side of a held wall** a slanted wall ends along that side, as any trace does, also when a line is drawn square across it just before: that line is a window's end or a door's.
- **Not met: nothing moves**, and the open end is asked about like any other ([gaps left open](#gaps-left-open)).
- **Limits.** A wall that is not measured or not held meets nothing: such as a short side whose trace leans too far off its drawn line (P690). Only traces are met, not the pieces
  code found, nor a wall cut at a step. The small triangle in the middle of a Y is a space with no name (P692).

<a id="the-step-of-a-sheets-grid"></a>
### The step of a sheet's grid (built, W1.354)

Code: `bim/reader/job/grid_step.py` (`grid_step`). A PDF printer rounds the ends of all lines to one fixed grid. That grid is the noise in everything measured on the sheet.

```mermaid
flowchart LR
    ends["the ends of the drawing's lines,<br/>across and up"] --> gaps["the gaps between<br/>neighbouring values"] --> common["the commonest gap"]
    common --> ok{"0.005 mm on paper or more,<br/>and 80% of the gaps<br/>whole numbers of it?"}
    ok -- yes --> step["the step: it goes with each wall<br/>to the BIM model"]
    ok -- no --> none["none: nobody may lean on it"]
```

- **Seen** on 23 floors of ten houses: 1/300 to 1/2400 of an inch on paper, 0.5 to 4.2 mm on the building; 87 to 100% of the gaps fit, across and up alike. One house (P-011) has none that can be told from our own rounding.
- **Used for** one thing: a wall [just outside its range](bim-model.md#inside-the-drawings-own-noise). A picture page has no lines, so no step.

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

<a id="on-through-an-opening"></a>
#### A wall runs on through its opening (built, W1.356)

**Why.** A trace may stop at a door. Then no wall is held there, and a door needs a wall to stand in: such a door was lost every time (14 of 14). The AI has often said already, of the gap at that end, "wall line through an opening". Code then runs the wall on.
It is the rule above with one difference: the label, and only the label, allows a wider gap.

```mermaid
flowchart TD
    end1["an inside wall's end that touches nothing;<br/>its gap is labelled 'wall line through an opening'"] --> wide{"how far is the first thing<br/>straight ahead of its faces?"}
    wide -- "under 0.45 m" --> as["as before: a line code draws,<br/>and a question"]
    wide -- "over 3.1 m" --> ask["not run on: a question"]
    wide -- "0.45 to 3.1 m" --> what{"what is it?"}
    what -- "the end of a stretch in line,<br/>as thick within 10 mm" --> run["the stretch between: a wall of its own,<br/>each face on its own line,<br/>assumed, 'through an opening'"]
    what -- "the side of a wall that crosses<br/>its whole end" --> run
    what -- "a stretch beside its line, a third wall,<br/>a wall that stops part way" --> ask
    run --> gate["BIM model validator"]
    gate -- "refused" --> as
    gate -- "held" --> place["a place for a door,<br/>like any other"]
```

- **A wall of its own.** A wall has one basis for all its points. The measured wall stays `scaled`; only the stretch between is `assumed`, with one question a storey. Its source names the opening and the gap.
- **No room is parted in silence.** The gap's line parted the two rooms before, and its question made them assumed. The stretch takes the line's place, and both rooms stay assumed with the same question.
- **0.45 to 3.1 m** is the width of [an opening between two jambs](#between-two-jambs) (`WIDE_M`), not a new number.
- **What stands there is not decided here.** The stretch is empty from end to end, so the door step offers a place in it, and the AI says what it is. "Opening with no door" holds the opening without a door.
- **Why so**: [ADR 0171](../../decisions/0171-a-wall-runs-on-through-an-opening-by-its-label.md).
- **Inside walls only.** The outside ring has [its own rule](#the-ring-shut). So a porch's arches, in outside walls, are never run through.
- **The gap back.** Where the end ahead stands free too and its gap leads back, its label must be the same; else it is a question.
- **How far it is proven.** Form "a wall that crosses": one floor of one new house (ten sliding doors), in one of two readings. Form "a stretch in line": drawn cases only. [Results](../results/inside.md#result-of-a-wall-through-its-opening).

<a id="gaps-left-open"></a>
### Gaps left open (built, W1.250, W1.395)

The AI may call a gap "already closed" that no code step closes: it is wider than the 50 mm a wall may be run on, or no wall stands ahead. Such a gap once joined a bathroom and a hall with nobody told. This step asks. Used today by the rough
[rooms reading](../results/inside.md#result-of-no-silent-gap), once the walls, piers and edges are held.

```mermaid
flowchart TD
    said["a gap the AI calls 'already closed',<br/>not run on to a wall"] --> shut{"does something held close it:<br/>a wall or a pier fills it,<br/>or an edge runs along it?"}
    shut -- "yes" --> none["nothing"]
    shut -- "no" --> seen{"does a wall that was read and refused<br/>touch the open end?"}
    seen -- "yes" --> named["one question for that wall:<br/>its id, and why it was refused"]
    seen -- "no" --> corner{"does another held wall lie along the whole end,<br/>and no space run through?"}
    corner -- "yes: a corner" --> none
    corner -- "no" --> ask["a question, by the gap's id"]
    named --> fits
    ask --> fits{"each space it runs through:<br/>does its printed area fit within 5%?"}
    fits -- "yes" --> sure["the room stays sure"]
    fits -- "no, or none printed" --> marked["the room is held as assumed"]
```

- **Open means:** a stretch of the gap's line longer than a join (10 mm) with the same space on both sides. A pier with a way past it leaves the gap open. Where no wall stands ahead, the space at the wall's end is the one it touches.
- **A refused wall at the end (W1.395).** "What stands there?" helps nobody where code itself refused the wall that stands there. So the question names that wall and why it is not held, once, however many ends stand open at it. It touches the end when it comes within
  1.6 mm on paper (`END_MM`) of the held wall's last stretch, as long as that wall is thick. Of 43 such ends on the saved readings, 17 had a refused wall by eye, and the same 17 are named. A second reading of a held wall is not named; one thicker than that wall by more than 25 mm (`TYPE_THICK_M`) is the whole wall round a held core, and is.
- **A corner asks nothing (W1.395).** The gaps are seen before the ends are cut to their corners. Where another held wall then lies along the whole end, within a join (10 mm), and no space runs through the place, nothing is open. Of the 43, 7 go quiet; none has a wall missing.
- **Nothing is closed here,** and the 50 mm does not move. The AI's word is kept in the question.
- **The 5%** is the number of the BIM model's `room-area`, not a new one.
- **Outside every space** the gap is still asked about; it marks no room.
- **Limit.** A gap with no word at all is asked about only where a wall stands within 50 mm ahead.

<a id="second-space"></a>
### Signs of a second space, and of a void (built, W1.265, W1.336)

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

**A void inside a room (W1.336).** A landing round a void has the right walls and too much floor. So a space with a void in it is never held as sure:

```mermaid
flowchart TD
    space["a space, with a name or not"] --> word{"the word 'void'<br/>printed inside it?"}
    word -- yes --> self{"is the space the void itself:<br/>its only name, or nameless<br/>and the AI calls it a void?"}
    word -- no --> cross{"a crossed box over 1 m2<br/>drawn inside it?"}
    cross -- yes --> self
    cross -- no --> none["nothing"]
    self -- yes --> none
    self -- no --> ask["held as assumed; one question: part of this<br/>space looks like a void, is there floor there?"]
```

- **A crossed box** is two lines of one length that cross at their middles, within 10 mm. 1 m2 is the size up to which a [hole stays in the floor](measuring.md#holes); kitchen machines are drawn crossed too, and are under it. On 22 known floors
  only the word was the sign: **the crossed box rests on drawn cases alone.** A crossed shower tray or bed over 1 m2 would ask.
- **It asks for a printed area that fits too,** and it says nothing of how large the void is: nothing comes off. That is [the stairs' and the holes' work](#stairs) (P431).
- **The word is asked about once by the reading:** it no longer stands among the texts that may be a room's name. The [list](quantities.md#doubts) puts it in its own words (`void_in`), for every void the reading asks about. Only the word void or lift printed at that very place stands in for it; any other word in the middle of a crossed box does not (W1.452).
- **The void's question stands in for no other doubt (W1.349).** On the list the room stays assumed, as here, and keeps every doubt it has: "No, the floor runs on here" settles the void alone. Where nothing else on
  the list says why the room is not sure, it asks in neutral words whether the room's size looks right (`held.NOT_SURE`), never about a line of ours that is not there. With the void as the only reason that is one question too many (P610).
- **Limits.** A void with neither sign stays silent: dashed lines alone, a word such as "open to below", a cross drawn in pieces. "Void over" on the floor below asks too, though the floor is there.

<a id="stairs"></a>
### Stairs and their openings (built, W1.326, W1.345; joined for one use only, the floor area)

**Do not join it to a reading yet, but for one use:** the floor that a stair takes off its room, always asked about, which [the single run](run.md#the-stairs-step-w1463) does (W1.463). On five houses it was not mended on, W1.326's code found 20 of 33 flights and was sure of 4 of 22 outlines, one of them wrong with no question (W1.340, [the test](../results/inside.md#result-of-the-stairs-on-new-houses)). W1.345 mended the causes, on those same houses,
so its marks ([the numbers](../results/inside.md#result-of-the-stairs-mended)) are of known houses only. A second blind test, on houses not used, comes first (P430).
**No quantity reads the stairs before a new blind test, with one exception (W1.372): the floor that a stair takes off the room it is drawn in, as it is always assumed and always asked about.** [How](quantities.md#stair-opening).

Every house of two storeys has a stair, and the floor above it has a hole. Code finds the place, the AI says by id what each line there is, code checks its words against the way a stair repeats, measures the outline, and offers the opening to the BIM model
([ADR 0143](../../decisions/0143-the-ai-names-the-lines-of-a-stair.md); as many stairs as rows, each proved by what is drawn: [ADR 0154](../../decisions/0154-every-row-of-treads-is-its-own-stair.md)).

```mermaid
flowchart TD
    lines["the plan's drawn lines<br/>(pieces of one line joined)"] --> run{"four lines or more, where the step<br/>from one to the next repeats?"}
    run -- "no" --> none["nothing"]
    run -- yes --> place["a place: every line in it and 1.5 m round it, with an id"]
    place --> ai[/"two blind looks: the AI says by id what each line is:<br/>tread, side, handrail, cut line, arrow,<br/>not of the stair, cannot tell"/]
    ai --> order{"code: the longest row of steps<br/>the lines called tread make"}
    order -- "both looks name<br/>three treads or fewer" --> alone{"is code alone sure<br/>of a stair here?"}
    order -- "four or more, and they make<br/>no row or no outline" --> ask
    alone -- no --> none
    alone -- yes --> ask
    order -- "a row" --> outline["the outline through their ends,<br/>to the sides and corners drawn there"]
    outline -- "four treads or more left:<br/>the next row" --> order
    outline -- "each row, by itself" --> is{"is it a stair?<br/>a sign on the sheet, nothing against it,<br/>both looks see one"}
    is -- no --> ask["a question, with the place"]
    is -- yes --> sure{"is its outline right?<br/>no doubt in either look,<br/>and both give the same"}
    sure -- no --> ask
    sure -- yes --> low{"is this the lowest storey?"}
    low -- yes --> kept["no hole in this floor,<br/>and no question"]
    low -- no --> up{"a stair in the same place<br/>on the storey below?"}
    up -- "none found, or not known<br/>how the two stand" --> ask
    up -- yes --> hole["the opening: HoleIn,<br/>under the storey below"] --> gate{"validator:<br/>add_hole"}
    gate -- Refused --> ask
    gate -- Accepted --> held[("the BIM model")]
```

**Two words, kept apart.** `is_stair`: it is one. `outline_sure`: its outline is right. A stair can be sure and its outline a question; the first run (W1.320) had one word for both, and five wrong outlines were called sure.

**1. The place** (`stair_lines.py`, on the finder in `stairs.py`). **One rule: the step repeats.** What carries one tread line to the next carries that one to the third. With no turn in the step it is a straight flight; with a small one, a curved flight. There is no list of stair kinds.

- **The going** is 220 to 400 mm, measured between the middles of two lines: Approved Document K, table 1.1, the numbers of [second space](#second-space). Three goings alike make a flight. A tread is 0.6 to 2.0 m wide.
- **Alike** means each line lies within 15 mm and 6 degrees of where the step before says it should, and ends within 60 mm of the tread's ends. Printing at 1:100 moves a line by about 5 mm; these limits are our own judgement. To find a place, a line that the cut line stops counts from the first going on.
- **A hatch is no flight.** Where other lines run along the middle of the goings, in more than one going of four, the lines are a hatch, a fill or narrow boards.
- **What is offered.** Dashes and pieces on one line are one line (150 mm between them at most; not over a side that runs between two flights), a curve is one line. Left out: hatches (four lines or more beside each other within 200 mm; twelve for a line as long as a tread, which has a nosing, a riser and rails near it), a wall's filling
  (more than eight short lines of one length), scraps, and the sides of a painted area (`DoorSheet.areas`: a shape filled in the colour of its own edge, pale or thicker than 0.8 mm on paper; each shape by itself, at any slant).

**2. The words** (ids L; prompt `bim/reader/floor/prompts/stairs.v1.md`). The AI sees the place as printed, and with the ids, whole and in quarters. It gives each id one word, and never a size, a place or a count. Each look is a fresh session in a folder with the pictures alone.

**3. The measuring** (`stair_labels.py`). Every limit below is a size of a house or of the pen, our own judgement where no source is named; none is taken from one job.

- **A row is a run, or a stair with its turn; not yet a staircase.** Florin's rule (29 Dec 2026): a staircase is one object for each floor climbed, all its runs together, and a run is only a part of it. This code sees one plan at a time: it joins runs only where winders, a quarter landing or a half landing are drawn between them, knows no storeys and gives no count. Two runs of one staircase can come out as two sure stairs (P555).
  "Stair" in the rules below means what one row gives.
- **As many stairs as rows.** The longest row of treads is one stair. The treads left are tried again, until fewer than four are left or they make no row. Each stair has its own outline, sign, doubts and question. Two rows whose ends stand within 1.6 m (a landing) with nothing drawn between them: one stair or two? A doubt on both.
  The two looks are matched stair by stair (30% shared); one that a single look sees is a question. A stair that code alone is sure of, where neither look has one, is a question too. A place sees 1.5 m round it, so a stair may be found from two places: the one found at its own place stays (`once`).
  Treads that give no outline are a question of their own, unless most of them stand in a stair that is held or asked about.
- **A tread is cut where a side or a handrail crosses it,** or would, 150 mm further on (a post stands there): one line drawn is often the treads of two flights, or runs on past the stair as a wall's face or a dimension line.
  **It is cut too where two other treads or more end on it**: there it is the side of their flight, and what is left past them may be a tread of the next one (two things drawn in one line).
- **Two pieces on one line are one tread** with 300 mm between them at most, or more where the cut line runs through the gap; never with a side between them, and never longer together than the longest tread drawn in one: those are two flights beside each other.
- **In order.** Two treads beside each other are a going, two that lean by 13 to 60 degrees and meet at a post are winders, more is a corner; two flights beside each other have a half landing. Its far side is a line the AI calls a side; else the nearest line that runs from side to side of the landing; else a wall in pieces round a window. A line that covers most of it only (a cupboard) gives a depth in doubt. Each side of a tread goes with the nearest tread. A tread that the cut line stops goes on past it.
- **The width** is that of the treads most others are as long as. One cut short, or one a little longer, gets its flight's width. The two treads the others are measured from are the pair that says where most of the others end. Treads drawn up to a handrail go on to the side of the stair, if one is drawn within 150 mm past it.
- **Past the cut line** a plan often draws only the flight's last step. A line called tread, straight on within 4 m, is that step when the cut line runs between and both sides of the flight are drawn all the way. Else it is a doubt. With no such line, a flight that the cut line stops is in doubt when both its sides run on 0.8 m past its last tread and no other stair stands there: the rest is hidden, not absent.
- **A stair begins and ends square to its flight.** After winders at the foot or the top one more line comes, through the post and square to the flight, whatever the AI calls it (it is a side or a wall's edge too). It must turn about as much as the winders do (1.5 times the most at the outside). None there, or one slanted step only: a doubt.
- **The outline** runs through the ends of the tread lines, one side and then the other. Round a corner it takes the square corner where the winders' ends lie on it or lines are drawn along it, and an arc where they do not. Nothing drawn that shows either: a doubt. Posts, strings, handrails and rounded ends are outside it. **The well** between two flights beside each other is in the opening, not in the stair.
- **Words and steps disagree: the outline is a question.** Any one of these, in either look:

| Doubt | When |
|---|---|
| a line left over | a line called tread fits no step and stands within 300 mm of this stair, or straight on from its end (the rounded end of a step does not count) |
| one stair or two | another row's end stands within 1.6 m of its own, with nothing drawn between |
| its end | it ends on a slanted step, and no line square to its flight is drawn there |
| the rest hidden | the cut line stops it, and both its sides run on past it with no last step and no other stair there |
| its corner | nothing drawn shows where the outer side runs round a corner, or how deep a landing is |
| one missing | two goings or more between two treads, or a line just like a tread, in the next one's place, that is called something else |
| goings not alike | one is 30% or more off the middle one of its flight |
| the width | no two treads beside each other are alike, or one is 100 mm longer with no side drawn there |
| no row | the lines called tread make no four steps in order, or the outline crosses itself: no outline at all, and they are asked about at their own place |
| the two looks | more than 3% of one outline lies outside the other: a question, however tidy one of them is |

**Signs that it is a stair**, any one (`stairs.py`); the AI's word alone will not do:

| Sign | What code looks for |
|---|---|
| an arrow | a drawn line or curve that runs along the flight across three treads or more, inside its sides, and stays in the stair |
| step numbers | three whole numbers or more, printed one tread after the other, in order |
| the sheet's word | stair, steps, riser, up, down, dn, or ST. and a number, printed in it |
| a turn | two flights round a corner, or a flight and three lines that turn on after it (two winders and what follows them): no boards do that |

**Against it**, any one: the same lines run on past one side (boards, tiles, a rack); two lines or more, 205 mm or more apart, run the other way across the whole flight (tiles); more than 36 risers without a turn (Approved Document K, paragraph 1.17, asks for a turn).

<a id="up-to-the-break-line"></a>
**Up to the break line** (`stair_cut.py`, W1.416, [ADR 0196](../../decisions/0196-a-stair-that-starts-here-comes-off-up-to-its-break-line.md)). A plan is cut at a height. The steps below it are drawn solid; past the break line they are dashed, dotted or not drawn. So the drawing says which side is there, never the size of either:

```mermaid
flowchart TD
    c["the pieces that either look<br/>calls cut line, on this stair"] --> one{"one line, near straight, that<br/>crosses one flight from side to side?"}
    one -- no --> none["up_to: empty,<br/>the drawing does not tell"]
    one -- yes --> two["the outline in two, at that line;<br/>the other flight and the well<br/>are never cut"]
    two --> solid{"on one side 3 steps in 4 drawn solid,<br/>two at least; on the other<br/>1 in 4 at most?"}
    solid -- no --> none
    solid -- yes --> up["up_to: the solid side"] --> way{"do three numbers in turn rise to the<br/>line? else, with no numbers, is an<br/>arrow's head at its end by the line?"}
    way -- "yes, and no word 'down'" --> climbs["climbs: it starts on this floor"]
    way -- no --> not["not said"]
```

- **One line:** all its pieces within 0.25 m of the straight line from end to end (a zigzag, or two lines beside each other). It may stop 0.3 m short of the flight's side, or run past it. One that crosses two steps at 55 degrees or more runs along the flight, as an arrow does, and is no break line (W1.452).
- **Solid:** one piece drawn with no gap over 60% of the step on that side of the line. The file's own dashed lines (`DoorSheet.dashed`) never count; loose dashes are short pieces. Pieces of a step under 0.3 m say nothing.
- **A number** is one or two decimal digits. A lone "²" or a number in a ring, as an area printed in the stair may leave, is none, and stops nothing (W1.463).
- **An arrow points up**, as plans in the UK draw it. The word DN or DOWN in the stair makes it say nothing.
- `stairs.json` holds both, `up_to` and `climbs`; a file without them stops the list's run, so the step `measure` is run again on the saved looks (no AI). Tests: `tests/test_stair_cut.py`.

**4. The opening.** What the list does today is simpler, and needs no place between the floors: [each stair comes off the room it is drawn in](quantities.md#stair-opening), from `stairs.json`, which `proto/w1232/stairs.py` writes. The full way below (`stair_offer.py`) is tested on drawn storeys only: no reading runs it, but for `opening`, which joins the stair and its well into one ring.

- **Which floor the hole is in.** A stair is drawn on the storey it leaves and on the one it reaches. So a stair here whose place covers half of one on the storey below (of the smaller of the two, as the lower plan stops at the cut line) came up through this floor. On the lowest storey no stair makes a hole; one that is not sure to be a stair, or whose outline is not sure, is asked about all the same.
- **Offered only where** it is a stair, its outline is sure and a stair stands under it. On a storey above the lowest everything else is a question with its place: not sure to be a stair, an outline in doubt, none found below, one below with none here, how the two storeys stand not known, a hole the validator refuses.

**Code alone** (`stairs.find`, W1.320) also follows a stair round its corners. It is used for one thing now: where code is sure of a stair and neither look has one there, that is a question. Its rules round a corner: from a flight's last tread, a line that starts near its inner end (350 mm, room for a post) and is turned 10 to 100 degrees on about it is a winder,
or the first riser after a quarter landing. After a landing (turned more than 60 degrees in one step) there are two goings or more, or one riser: a line drawn in one piece, where the landing is closed on its two other sides and nothing is drawn along behind the riser as a wall or a handrail would be. A landing does not follow a winder.

**Which floor loses what.** The list takes each stair off the room it is drawn in, on its own plan ([W1.372](quantities.md#stair-opening)). For `offer`, still open: [Measuring](measuring.md) stands: the steps drawn standing on a floor are no floor there, and a room under the stair, closed by its own walls, keeps its floor. The floor above loses one hole. How several runs become that one hole, nothing taken off twice, is not designed: `offer` makes one a run.

**Limits.** Runs are not joined into a staircase, nor counted (P555). A stair is measured as this plan draws it: one that stops at the cut line, where its two sides do not run on, ends there and can be sure (P554). Fewer than four lines called tread that stand beside no stair are dropped with no question. Not found: a flight of fewer than three goings, a spiral with goings under 220 mm at the middle, treads drawn as boxes with no line shared, treads painted first and then drawn round on the very same points (P433), a page that is a picture. A step with rounded ends counts at the stair's width. A tread hidden behind a wall drawn over it is not seen. A word "void" near a stair is not looked at (P431). The walls beside a stair are not
taken from it.

**Tests:** `tests/test_stairs.py`, `tests/test_stair_labels.py`, `tests/test_stair_cut.py`, `tests/test_stair_offer.py`, drawn cases only. **Results**: [the stairs](../results/inside.md#result-of-the-stairs), on the houses it was mended on; [on new houses](../results/inside.md#result-of-the-stairs-on-new-houses); [after the second mend](../results/inside.md#result-of-the-stairs-mended).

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
- **Nothing here closes a ring by force.** A nib past a corner, a garden wall at one, a step, a missing wall: the ends stay as read. [The next step](#the-ring-shut) looks at an open ring once more; else the BIM model refuses to close the storey.

<a id="the-ring-shut"></a>
### The ring shut (built, W1.331)

After [outside corners](#outside-corners) the ring still stood open on 7 of 10 known floors, for two causes most of all: a wall inside the house takes the corner, and a wall gets thicker on a stretch.
In both the drawing is shut and only our way of cutting it into walls is open. This step cuts it another way, and lets the BIM model's own `walls-close` say whether that is a ring
([ADR 0146](../../decisions/0146-the-ring-is-cut-another-way-the-check-stays.md)). No AI call. Used today by the rough rooms reading (`proto/w1232/build.py`). On ten known floors the ring closes on 7 and 6, from 3 and 2: one short of the mark of 7 in the second reading ([result](../results/outside-and-openings.md#result-of-the-ring-shut)).

```mermaid
flowchart TD
    open{"does the ring close with<br/>the corners made as above?"} -- "yes" --> as["as above, nothing more"]
    open -- "no" --> thick["a short stretch thicker than the wall in line with it, one face straight on:<br/>the wall runs on at the thinner thickness;<br/>what is more is a pier beside it"]
    thick --> joint{"each end, with the one<br/>other end at its corner"}
    joint -- "the other wall runs on<br/>past the corner" --> cut["cut there; what runs on<br/>is an inside wall"]
    joint -- "an inside wall<br/>stands in the corner" --> back["the inside wall is cut back<br/>to the outside walls' inner side"]
    joint -- "in line but set apart,<br/>an inside wall runs into the joint" --> ret["a short outside wall between them,<br/>on that wall's own two faces"]
    joint -- "no other end, or two" --> no
    cut --> judge
    back --> judge
    ret --> judge{"one ring by walls-close, and<br/>every piece cut off lies inside it?"}
    judge -- "yes" --> keep["kept; every change is listed"]
    judge -- "no" --> no["all of it is dropped: every wall stays<br/>as after the step before, and the<br/>open ends are named as before"]
```

- **All or nothing.** The new cuts stand only when the whole ring then closes. A floor that stays open has the walls, the rooms and the open ends it had before.
- **`walls-close` and its 10 mm do not change,** and nothing is closed over a hole: each corner is still made of two ends that touch, or of one end that touches a wall that runs on.
- **The corner belongs to the outside walls.** The walls cover the same ground as before; only whose it is changes. A stretch cut off keeps the name of its wall with `/in`, a short return that of the inside wall with `/out` (`/in2`, `/out2` for a second one).
- **Only what goes on inside the ring is cut off.** A nib or a garden wall that runs on outside looks the same at the corner, so this is asked once the ring is known: is the piece inside it? If not, the ring stays open.
- **A thicker stretch is a wall and a pier** when it is shorter than the wall in line with it (a projection: a chimney breast's back, a boxing, a bay's plinth). Its straight face stays on its drawn line; the face that steps is laid on the line of the wall beside it, and the strip between is held
  as a [pier](bim-model-inside.md#rooms-found-by-code-from-what-the-bim-model-holds), so the rooms keep their shape. An outside wall that was read up to that face runs on through the pier. It is the one place where a face leaves its own drawn line, for the line of the next wall. **What it costs:** the wall's thickness there is the thinner one, and a projection on the
  *outside* is in neither the outer length nor the outline. Each is listed with its length, its depth and its side, so a person can put the outer length right: two depths more, or one at a corner.
- **A step of both faces with no inside wall at it** has no drawn return: it stays open. So does a wall held new, with its type: it is never cut.
- **Limits.** A space that outside walls shut beside the ring (a porch's parapet) gives two ways round: not chosen here, the ring stays open (P460). A corner where a wall stops more than 10 mm short of the other: open. Where the longer of two walls in line is the thicker one, the thickness really changes: open too (P461).

<a id="open-lines"></a>
### Open lines and edges along a wall (built, W1.244, W1.245, W1.336, W1.349)

Where a held wall ends free, code draws a line from its end straight ahead to the next wall, and the AI says what stands there. Where the wall is only a nib inside one
room, that line cuts the room in two. A look at 26 wrong rooms on seven houses beside the paper (W1.336) found ten of them cut so, with nothing on the paper under the line. This shows how code decides. Used today by the rough
[rooms reading](../results/inside.md#result-of-the-open-lines).

```mermaid
flowchart TD
    line["a line of ours at a gap, cut where the<br/>space on either side of it changes"] --> both{"does the AI say open between rooms, does a room not<br/>fit its printed area alone, but fit it together with<br/>a nameless space, and has neither<br/>another it would fit with?"}
    both -- "yes" --> sign2{"a sign of a wall<br/>or a door on it?"}
    sign2 -- "no" --> gone["that stretch goes:<br/>one room, proven"]
    sign2 -- "yes" --> asked
    both -- "no" --> wide{"does the AI say open between rooms,<br/>and is the stretch the two sides<br/>share over 2 m?"}
    wide -- "yes, whatever is printed" --> sign{"does a wall that was seen and is not held lie<br/>along it, or meet it and part the two if it stood;<br/>or does a door shut along it?"}
    sign -- "no" --> joined["the stretch goes: one space with all its names,<br/>held as assumed; one question with its m2<br/>and the sum of the areas printed in it"]
    wide -- "no" --> wall{"does it close an opening in a wall:<br/>2 m or less, a wall that runs its way<br/>ending at both its ends?"}
    wall -- "yes" --> stays["the line stays"]
    wall -- "no: it stands<br/>on nothing" --> named{"is no area printed on either side, and<br/>nothing at all on one: no name,<br/>no text without a place?"}
    named -- "yes" --> sign
    named -- "no" --> stays
    sign -- "yes" --> asked["the line stays, and one question says what was<br/>seen there: is it open, or do they stay two?"]
    asked --> stays
    stays --> check{"each room beside it: is an area or size<br/>printed for it?"}
    check -- "yes" --> area["the BIM model's room-area check:<br/>agrees: held as sure;<br/>disagrees: held as assumed"]
    check -- "no" --> mark["held as assumed (W1.245);<br/>one question for each line"]
```

- **A line on nothing cuts no room that prints one name (W1.336).** It is code's own guess. With no area printed for either side it goes whatever word the AI gave it, the glazed screen at a wall's end too: a shower screen stands inside its room. With one printed,
  only a line the AI calls open between rooms can go: by that area, or because it is over 2 m. A
  [glass screen](#glass-screens) drawn from wall to wall is no line of ours, and stays.
- **A space ends at walls, so an open line over 2 m parts nothing (W1.349, Florin's rule).** A kitchen and a living room with no wall between them are one space and keep both names, as [measured](measuring.md) for open plan rooms.
  An area printed for one side, or for both, is no reason to keep the line, even where each side fits its own. The space is held against the **sum** of the areas printed in it, and its question says whether that agrees within 5%.
  Where one of the names prints no area, nothing is compared, and the question says so.
- **But a sign of a wall or a door keeps the line (W1.349).** On P-011 a wall was traced where two such lines ended, and the BIM model refused it (its faces are not parallel): the rule above made three spaces one. So the line stays, and is asked about,
  where a wall the reading saw and does not hold, refused or not measured, lies along the stretch, or meets it and would part the joined space if it stood; or where a door's leaf shuts along it. A curve is no door there when its leaf is under 0.6 m **and** its hinge stands at no wall, held or seen:
  so is the round end of a bath, which parted an ensuite on F-005. Whether the leaf is drawn does not tell them apart (the bath 0.71 of it, true doors on that plan 0.67 to 0.69), and a door in the middle of a wall we missed still counts. "Meets" is within 1.6 mm on paper (`END_MM`, how far off a
  traced end may be). **To meet the line is not enough:** on F-005 a refused wall stands on a line across one landing and ends free beside it, and that landing is one space. A refused wall counts as it was read, before any of its ends was moved.
  A refused strip that code found counts by its faces on the paper: the cut at the wall it runs into (`square_cut`) can run one face off by hundreds of metres, or leave none, where that wall's side is nearly parallel to it (P617: no wall is lost by it on 43 readings). One with a face
  too short for the BIM model is no sign, and is named (`seen_with_no_length`). One that lies for
  half its length or more in held walls is one of those seen twice, and no sign. One sign on any stretch that closes no opening in a wall keeps every line between those two spaces. A door in an
  opening of a wall does not, where the two are also open to each other past that wall's end: a door in a wall one can walk round parts no space. A sign comes before a print: a room and a nameless space may fit the printed area together by chance. **This rests on two houses,** P-011 and F-005, and on their shapes drawn as tests. Asked also where both sides fit their printed areas.
- **A wall run on through its opening** ([W1.356](#a-wall-runs-on-through-its-opening-built-w1356)) is a wall held, like any other: its gap gets no line of ours. Were the BIM model to refuse it, it is no sign of a wall either, for nobody read it there.
  Any other refused wall is one, a wall [measured to its hatch](#walls-with-a-hatch-and-no-line-behind-it) too, though it is assumed (W1.452).
- **What counts is the stretch the two spaces share,** not the length of the line. A line may run on past the end of a wall that comes down to it: 3 m open on one side of that wall and 1.9 m on the other are two openings.
- **A nameless space beside a room short of its printed area stays apart** at a line of 2 m or less, or one the AI does not call open: it may be that room's.
- **Only the stretch two spaces share goes.** A long line may have one space on this side and two behind it, one of them with its area printed: the stretch beside that one stays.
- **Weighed, not built: more that would keep a line.** Any text at all in the nameless space, or a door that swings anywhere in it, not on the line. Together they undo 7 of the 9 rooms mended on known floors, for what they read there is door tags, notes and the room's own
  entrance door. Every joined space is assumed and asked about, so a wrong join is never silent. Fittings are not looked for.
- **2 m.** On known floors the openings that stand in a wall are 0.88 to 1.56 m wide on four houses; the next ones are 2.43 m and more, on two. **A known limit:** a cupboard with no name behind an opening of 2.1 m becomes part of the room, assumed and asked about.
- **Known to be wrong, and kept for now (P612):** a gap in a wall with no door in it does not split a room (Florin, 29 Dec). Here a line of 2 m or less stays between two names or beside a printed area, door or not. Three houses have a
  sliding door in just such a gap, 0.90 m wide, and there the two are real rooms. Such a door is found where the wall is held through the opening, and lost where a reading stops the wall there. So two spaces and a question is the safe answer until that is mended.
- **The danger:** where the reader never saw a wall, and no door is drawn in it, the line was the only thing between two rooms, and now they are one. So nothing joined this way is ever held as sure, and the question says where to look.
- **"Fits" is `room-area`'s own 5%,** read from the BIM model's checks. No check and no tolerance changed, and every room is still offered and may be refused.
- **At 2 m or less, where an area is printed, only it can take a line away.** Such a line between two named rooms stays, also where both areas say it is in the wrong place: `room-area` then marks both rooms.
- **One room, one space.** Where a space would make two rooms whole, or two spaces would each make the same room whole, nobody knows which: every line of 2 m or less stays.
- **So the printed area is used up there.** A room made whole this way fits its print because the print chose it. A wrong pair could fit by chance.
- **A room that rests on an open line, with nothing printed to check it, is held as assumed (W1.245).** Where the line stands is a judgement, not a drawn wall. A printed area that
  agrees clears its own room only: 5% of a large room can be much of the small one beside it. An open line that lies along a held wall all the way marks nothing.
- **Joined is asked even where another open line of the same space is asked about:** those are two doubts.
- **One question for each open line,** naming every room beside it. It also says what is sure: the area of all the rooms joined by open lines, together, where
  every other edge of theirs is held and none is assumed. No area is called sure where another side is open to no closed space, or where one of these rooms does not fit its printed area. The
  BIM model's own assumed basis and questions are used; a room with two such lines points to one of the questions, and both name the room.
- **An edge that lies along a held wall names that wall.** An open line, an assumed line or a pier's side may run along a wall's face or end, within the 10 mm of
  `room-edge`. That stretch is offered as the wall's face or end, the rest as it was. The outline keeps its shape. An edge with no length to the BIM model (two walls' corners rounded to the grid) is left
  out: one such scrap refused the whole room (`room-closed`).
- **Nothing goes in silence.** The lines kept by a sign are listed too (`open_kept_by_a_sign`). The stretches taken away are listed in the run (`open_stretches_gone`; those no print proves, `joined_not_proven`).
- **Limits.** Only a room and one nameless space are tried at a time: where neither of two nameless spaces makes the room whole by itself, it stays cut, and marked. That is where an area is printed.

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
- **An answer is refused whole** when it names an unknown id or a word outside the set, or leaves out an id asked about. **It is asked for once more** (W1.309), one rule for every step that asks the AI here: the first look, gaps, spaces, look
  again, [glass screens](#glass-screens), [doors](#inside-doors) (`bim/reader/floor/ask.py`, `ask`). The same prompt goes again, with the reason and the ids under it. Refused again, the step stops and names them; there is never a third
  call. Nothing is guessed and no wrong id is dropped. The first answer stays in the run's files as `NAME_refused.json` and `NAME_refused_raw.json`, and the run prints "asked twice".
  A found strip the first look does not label is not offered, and the run lists it (P285). This shows the rule:

```mermaid
flowchart LR
    q["the prompt,<br/>and the ids"] --> one["answer 1"] --> c1{"one JSON object?<br/>every id once, none unknown,<br/>words from the set?"}
    c1 -- yes --> on["the step goes on"]
    c1 -- "no: kept as<br/>NAME_refused" --> two["the same prompt, and why<br/>it was refused: answer 2"] --> c2{"the same check"}
    c2 -- yes --> on
    c2 -- no --> stop["the step stops,<br/>and says why"]
```

- **An answer that cannot be read is a refused answer** (W1.362): no JSON object, one cut off, more than one, or a brace after it; so is a call that fails, runs over its time or gives nothing. It uses the one second call there is.
  **Of two objects code never takes one**: the AI may have corrected itself, and which it means is not for code to say. Words with no brace round one object are let be. What came stays as `NAME_refused_raw.json`, and
  `NAME_refused.json` says why (`not_read`). `once` is for `ask` alone.

- **Gaps and spaces that did not move keep their word** when `label.py` is given `--before`; only the others are asked about again.
- **The prompts** are files with a version: `bim/reader/floor/prompts/`. The first look is v2; v1 is the wording used up to W1.241.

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
### Room names, areas and sizes (built, W1.240, W1.241, W1.337)

The sheet's own numbers are the only second opinion on a room. Before W1.240 code read a name only straight above a bare area, so on most sheets
nothing checked a room. Used today by the rough [rooms reading](../results/inside.md#result-of-room-names).

This shows how a line of text becomes a room's name, and where its number comes from.

```mermaid
flowchart TD
    lines["the page's text lines: words, place,<br/>font, height, colour"] --> say{"code: what is its shape?"}
    say -- "a tag, a level, a dimension,<br/>a load, a long note" --> out["not taken"]
    say -- "a number, an area,<br/>a width x length" --> label["code: lines printed under each other<br/>are one label"]
    say -- "words: T1, T2 ..." --> ai{"the AI, by id:<br/>what is it the name of?"}
    ai -- "room" --> label
    ai -- "home or storey" --> label
    ai -- "no room name" --> out
    ai -- "cannot tell" --> q["a question; the name of a space<br/>that prints no other, with that question"]
    label -- "of a room" --> name["a room's name, as printed"]
    label -- "of a home or a storey" --> home["names no room: its area is<br/>checked against the floor's sum"]
    table["the sheet's room list:<br/>rows that end in an area"] -- "by number, or by a name printed<br/>once in both" --> name
    label -- "an area, tied to no name" --> lone["area read, no name:<br/>listed with an id and its place"]
    name --> can{"can the print be this space's?"}
    can -- "over twice the space, or it fits<br/>the whole floor instead" --> no["not used: the space as measured,<br/>assumed, a question with both"]
    can -- "yes" --> check["the area to check against, with its source,<br/>to the BIM model validator: room-area"]
```

- **Every number is the page's own text, and carries its source:** printed at the name; from the sheet's room list; calculated from printed sizes
  (width x length, multiplied by code); or summed, naming each part.
- **The AI says which text is a room's name; no list of words does (W1.337, [ADR 0152](../../decisions/0152-the-ai-says-by-id-which-text-names-a-room.md)).** `asked` gives every line on the plan that is words an id. Only its shape
  leaves a line out: a tag (letters stuck to a number), a level, a measure, a load, a scale, or more than six words. `label.py names` asks once a reading, before
  the first build; the looks again use the same answer (`names.json`). The words are kept as printed, a slip of spelling too.
- **Doubt is a question.** A text the AI cannot tell is asked about: where its space prints no other name it is that room's name with the question on it, else it names nothing. A text code alone reads as a name and the AI says is none is asked about too; it names no room.
- **A second text in a named space.** Such a text, doubted or denied, inside a space that has its name may be a second room behind a missed wall. The space keeps its name and is not sure: one question a storey, as for [a second space](#second-space). A printed area that fits does not clear it.
- **One question a storey for each cause:** names in doubt, second texts, prints that are not the space's own, prints larger than the space. Each names its rooms.
- **A home's area is never a room's.** A line the AI calls a home's or a storey's keeps its words, so it stays apart from the room's name printed above it ("Floor area 91.5 m2"). A line that is only GIA or NIA (or in full, gross or net
  internal area) and a number is no room's whatever the AI says: a home's when the AI says so, else an area with no name. "Area: 4.04 m2" under a name is still that room's.
- **With no answer file** (a reading made before W1.337) code decides alone, as it did: by the sheet's style and the word list, and reads the same names as before. One hole is left there: "GIA" on a line of its own, its number under it, below a room's name.
- **The style** (code alone, and told to the AI as S1, S2 ...): a sheet writes its room names in one font, height and colour. The same words on an outside dimension
  string or in a note are written in another. With no area and no number on the plan, the style is the one most room words are written in.
- **A printed area that cannot be the space's (W1.337)** is not used as its area: one over **twice** the space (`PRINT_MOST`), since then more than half of what it
  measures lies somewhere else; or one that does not fit its space (5%) and fits all the floor's spaces together. The space is held as measured, assumed, with a question that gives both.
- **A print larger than its space by over 5%, up to twice,** may be right: a false wall may cut the room. The floor's number is still our outline, assumed, with a question that gives both
  ([floor area](bim-model-inside.md#the-quantities)).
- **The label of a home or a storey** names no room. The homes' areas are added up and compared with all the floor's spaces; more than 5% apart is one question, since a home may have more than one floor.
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
- **The words are data** (`room_words.json`). Where the AI was asked, no word makes a text a room's name; the words still read the rows of the sheet's room list, say which names take no printed size (a lift, a shower, a stair), and find the names code reads that the AI denies or was not asked about, which are questions. No word is added for a new sheet.
- **Limits.** A row of the room list that no name on the plan matches is kept in the output, not asked about; one number with two areas in the list
  leaves its room not checked. A bare decimal printed with a name, such as a level, reads as the room's number. Text inside a picture is not read. Width x length is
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

**Built (W1.332): each room's ceiling height, and storey levels, from printed numbers: [heights.md](heights.md).** The rest of this section, wall heads by part and heights measured at the
scale, is designed only.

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

**What of this is built** (W1.318, W1.325, a prototype step on held outside walls): the place and the width from the plan, the size from the schedule by
its tag, the labels by id from a longer list, the add. Where it differs from the design here, [as built](#outside-openings) holds. A height off an elevation is now [two numbered lines](heights-off-elevations.md), named by two looks: its checks are built, nothing calls them (W1.437). **Not built:** the boxes on the elevations,
so no height or sill from them; arched heads; an opening in a gap wall; the look-again round. [The list](quantities.md#windows) counts its windows (W1.389), not its outside doors (P890).

This shows the sources and where they meet, as designed: the plan gives the place and the width, the schedule or the elevation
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

<a id="outside-openings"></a>
### Windows and outside doors, as built (W1.318, W1.325)

**The one rule: an opening is one place in an outside wall, on one storey's plan.** It is counted by where it is, never by its tag and never by a schedule row
([ADR 0141](../../decisions/0141-an-outside-opening-is-a-place-in-a-wall.md)). Three earlier tries counted tags; an opening with no tag, or with no row, fell out in silence.

This shows the two lists, places and tags, that must explain each other. What one list has and the other has not is a question.

```mermaid
flowchart LR
    held["outside walls held"] --> k{{"places K: from jamb to jamb.<br/>A jamb is a line across half the<br/>wall's thickness or more, or the wall's end"}}
    lines["the plan's lines"] --> k
    text["the plan's words"] --> t{{"tags T: letters and a number,<br/>on one line or one over the other;<br/>a word is part of one tag only"}}
    k --> ai["the AI, by id.<br/>K: window, outside door, garage door,<br/>curtain wall, open way, inside door,<br/>wall, wall and opening, cannot tell.<br/>T: names a window or outside door,<br/>an inside door, a roof light,<br/>something else, cannot tell"]
    t --> ai
    ai --> cut{"code: is a strip under 0.25 m<br/>a pier? Yes when each part<br/>has a tag of its own"} --> m{"code: which tag stands<br/>at which place, or straight<br/>out from it?"}
    m -- "one and one" --> size["the size the schedule<br/>prints for the tag, by<br/>the words beside it"]
    m -- "a place with no tag" --> q["question"]
    m -- "a tag with no place" --> found["listed as found,<br/>in no wall"] --> q
    size --> add["add_opening:<br/>BIM model validator"]
    size -- "any doubt" --> q
    q -- "the place is known" --> add
    rows["the schedule's rows"] --> size
    rows -- "a row on none of the<br/>plans read" --> job["one question of the job,<br/>every row by name"]
```

- **The place** (`openings.py`). Lines within 30 degrees of square across the wall, and within 60 mm of each other along it, are taken together; when they cover half its thickness or more they are a jamb. A line that runs on past both faces is a grid or
  dimension line, and none. Each stretch between two jambs, 0.25 m or longer, is a place K, the solid ones too: the AI says which are wall. Two openings are parted by wall: places of one kind with less than 0.25 m between them are taken together, for such a sliver is no place and nobody says what it is. Two walls that lie over each other give one place, not two.
- **A thin pier, or a door's leaves?** (W1.325, `apart`.) The tags tell: when every part between two slivers has a tag of its own beside it, the slivers are piers and each part is an opening, also when the tags are the same (a type). Three windows with 150 mm piers are three;
  a door whose leaves stand 180 mm apart has one tag and is one. Fewer tags than parts, or a tag at the pier: they stay together, and two tags at one place are a question. An opening made across a sliver over 60 mm is asked about ("one, or two beside each other?"), unless a sure printed width fits the whole of it.
- **A bay** has one window a face: each face is a wall of its own, or a place of its own in one wall. Its tag goes to the face it stands beside; when it fits none, it is a question, and the faces are held with theirs.
- **The tag** (`opening_tags.py`). No schedule is needed to see one, and no list of letters: every printed code of letters and a number is a T, and the AI says what it names. A figure printed right before the letters belongs to the tag ("1 Q-07" is not "Q-07"): the longest reading of a line wins, and each word is used once.
  Signs do not part two tags (Q07 is Q-07).
- **Whose tag it is.** A tag stands at the nearest place it lies beside, within 1.5 m of the wall. A place with no tag so takes one printed straight out from it, up to 8 m, when that tag stands at no place: some sheets print it on the dimension line only. That one is always a question, and its size `assumed`: it may be the tag of an opening across the house, in a wall not held. A tag about as near to two openings (0.2 m) is given to neither: a question on both.
  A second print of a tag is the same opening only when it stands in line with its place, on the same side of the wall as the first, and no more than 8 m out; the run lists each (`second_prints`). The same tag at another place is another opening: some sheets tag types. Anywhere else, so also far across
  the building in line with its place, it is a question. Two tags at one place: a question, and no tag.
- **What the sheet says of it** (`opening_words.json`). "Existing", "removed" and such, printed by the tag, in its row or in its card, make the opening a question; a card that says so and prints no size counts too. Words that stand together are read together, also over the end of a line: "blocked up", "bricked up". One tag on the plans of two storeys: a question on each.
- **The size** (`opening_schedule.py`). A size belongs to the tags that stand in one frame with it: a row of a ruled table, or a card (a line "Reference: ..." and the lines under it at the same left edge, down to the foot of its ruled box, or to a gap of 15 mm where no box is drawn; a card, and a row, may name many tags and ranges). A row or a card that names a tag and prints no size we can read is kept, so its tag can be asked about. What it is of is said by the words beside it: the column's heading or the card's line, by the words of [the door schedule](#inside-doors) and those of `opening_words.json` (`plain`: "window", "overall").
  **A size is sure only when we know every word that says what it is of (W1.325).** No list of the things it may be instead decides this: "sill", "head", "reveal" and "trimmer" are simply words we do not know there.

  | What the frame prints | What is held |
  |---|---|
  | one size whose words name the hole in the wall, every one of them known | that, `schedule`; other sizes there name other things |
  | no such size, but one other (frame, leaf, or no words); or a width by height with a word we do not know | that, `assumed`, with its words as the question |
  | a width or a height alone, in a column whose heading holds a word we do not know ("Sill height", "Head height") | never taken. When the opening's own is not printed: a question, and the side that is printed is `assumed` with it; the same for a frame's or a leaf's side. When it is: nothing |
  | a height alone under a heading of size words only ("Height"), right beside the hole's width | the hole's height; so for a width |
  | two sizes for the hole, or two others and none for the hole; one tag with two rows that differ | no printed size: the drawn width, `scaled`; the height `missing`; a question |
  | words of doubt ("TBC", "omitted", "approx", "≈") beside the size, or on a line of its card, or in another cell of its row, that speaks of a size or an opening | `assumed`, with those words as the question; "colour TBC" is not about the size |
  | any line under the tag's row with no tag of its own: a pair, one side, a note, whatever its shape (W1.325) | `assumed`, with the line as the question: it may be more of that row. The same heading printed again is no such line, but where the tags' column has no printed heading it is asked about once too |
  | the tag in no schedule | the drawn width, `scaled`; height `missing` |

  **Known limit, decided (W1.325, P415): what stands beside the tag, in its own row, under a heading we do not know is not asked about when the opening's own size is sure.** A panel's size in a note, or a sill's height, is not the opening's. Asking about every such cell that
  prints a size took the five known houses from 10 asked to 13 of 156, the 3 more on F-012; asking about every cell not used took them to 88, for most rows have a room or a note. A line under the row is asked about because nothing says whose it is; a cell in the row has a heading that is not the opening's size. A doubt about the size there ("Size TBC") still counts. A card's other lines are treated the same.

  A printed width more than 15% off what is drawn is a question. What is drawn is a range (`widths`): from the narrow face of a splayed jamb to the slivers under 0.25 m on each side, which may be a closer or part of the frame.
- **One cause, one question.** No size on any sheet, no tag on the whole plan, sills not read: one question for the storey, not one an opening.
- **A schedule row on no plan** (W1.325). Each storey's run lists the rows it does not see (`rows_seen_on_no_plan_here`) and the marks it does (`marks_seen`); most are another storey's. Once every storey is read, `--storeys` asks one question of the job that names every row on none of them (`job_questions`). It must be run for a job of one storey too.
- **A code the AI cannot tell** (W1.325). At an opening it is its tag, with a question, and its size is `assumed`. At no opening, all such codes are one question for the storey, by name, and are counted as nothing.
- **Beside the plan.** Tags outside the plan's box that stand straight out from no opening (a schedule or a note on the same sheet) are one question for the storey, and are counted as nothing.
- **No wall held there:** the opening is listed with its tag and storey, and asked about. It comes off no wall. A tag printed at several such places is listed once, with every place (`prints`); `again` says one of that name is held too.
- **Roof lights** are counted by their tags, each tag once. An open way (an arch of a porch) goes in as kind `opening`. A curtain wall is one question and is not held.
- **Known limits.** An opening in a wall we do not hold and with no tag is not found, and nothing says so. A bay's own slanted walls are often not held: its tag is then a question. A table that goes on overleaf without its headings is read only where the finder's list is given ([which sheets](#which-sheets-print-the-sizes)). Roof lights with no tag are not counted. The least and the most a place may be wide can differ by half a metre, so a wrong printed width that near passes. Picture pages: no lines, so no places.

Run by `proto/w1232/openings.py`, after `build.py`; prompt `bim/reader/floor/prompts/openings.v1.md`; tests in `tests/test_outside_openings.py`. [What it found on the known houses](../results/outside-and-openings.md#windows-and-outside-doors-by-place-w1318).

<a id="which-sheets-print-the-sizes"></a>
### Which sheets print the sizes (built, W1.415, W1.434, W1.446)

**Code lists the schedule sheets of a job; nobody has to.** (The [single run](run.md) still takes its list from a person at gate 1: P1146.) Two known houses "with no schedule" print one, on a floor plan sheet and on an elevations sheet ([ADR 0195](../../decisions/0195-code-lists-the-schedule-sheets-and-the-drawn-width-picks.md); what shuts a page: [ADR 0232](../../decisions/0232-a-quotation-is-told-by-its-title-and-an-amount.md)).
This shows how a page becomes a schedule sheet, and how one of two printed sizes is picked. No AI call in it.

```mermaid
flowchart TD
    pages["every page of the job:<br/>its words and rules"] --> w{"any words?"}
    w -- no --> none["counted and named:<br/>not read"]
    w -- yes --> price{"does it print a price,<br/>or is it of a quotation?"}
    price -- yes --> out["left out, not read; named, with<br/>the tags of ours it prints a size for:<br/>their sizes stay a question"]
    price -- no --> apart{"does a table say it is of rooms,<br/>finishes, revisions and such?"}
    apart -- "yes: that table" --> elsewhere["left out; named, when it prints<br/>sizes for tags of ours"]
    apart -- "no: the rest of the page" --> t{"a table or a card<br/>of tags and sizes?"}
    t -- "only a doubt, for<br/>a tag of ours" --> doubted["listed apart: the doubt<br/>goes with that tag's size"]
    t -- "rows of our tags under<br/>no headings we can read" --> headless["named: not read"]
    t -- "a door schedule numbered with no<br/>letter, under 'Door no', 'Ref' and<br/>such, one of them on a plan read" --> plain["its file goes to the inside doors;<br/>named, with its numbers"]
    t -- "the same, but under<br/>a bare 'No'" --> bare["not taken; the run asks<br/>if they are doors' numbers"]
    t -- no --> no["no schedule"]
    t -- yes --> ours{"is one of its tags<br/>on a plan read?"}
    ours -- no --> named["named: is a plan missing?"]
    ours -- yes --> copy{"the same tags and<br/>sizes as another sheet?"}
    copy -- yes --> one["one sheet, two places"]
    copy -- no --> sheet["a schedule sheet"]
    one --> sheet
    sheet --> size{"for one opening's tag:<br/>do the sheets print<br/>different sizes?"}
    size -- no --> use["that size"]
    size -- yes --> fit{"which widths agree with<br/>the opening as drawn?"}
    fit -- "one size" --> use
    fit -- "none" --> q["question: names the sheets"]
    fit -- "two or more" --> title{"does a title say inside<br/>doors, and the other outside?"}
    title -- yes --> use
    title -- no --> q
```

- **A page counts by what it prints, never by its name.** The table readers are the two we had: [`read_rows`](#outside-openings) and [`read_pages`](#inside-doors). A page is a schedule sheet when they read a size on it for a tag that stands on a plan of this job. So every plan must be in the finder's config; a table whose tags are on none of them is named (it may be of steel, or of a floor not read).
- **A table of something else is not taken** (W1.446), though its tags stand on the plan and it prints sizes: rooms, finishes, revisions, radiators. It says so itself, in its title, in the heading of its tags, or in the heading of every size it prints
  (`opening_words.json`, `something_else`), and no word in it or above it is a window's or a door's (`ours`). A word of rooms or finishes alone is not enough: a window schedule may have both columns. The run names each such table that prints a size for a tag of ours. One with no title and no such heading ("Ref, Finish, Size") cannot be told from a window schedule, and is taken.
- **A door number with no letter ("101") counts only by its schedule** (W1.446). A plan is full of plain numbers, so one is never a tag by itself: the finder gets the plans' plain numbers apart from their tags, and holds them only against rows that the [doors' reader](#inside-doors) read.
  Where that reader takes the table for a door schedule, the heading of the numbers is more than a bare "No", "Number" or "ID" ("Door no", "Ref"), and one of them stands on a plan, the file is listed for the inside doors, and the run names the page and its numbers, whether their sizes are read yet or not. Under a bare "No" the page is not taken, and the run asks whether these are the doors' numbers; one whose numbers are on no plan is named too. A table of levels, areas or prices is no door schedule, whatever numbers it holds. A window numbered with no letter is not seen (P1233).
- **A page that prints no size we can read and a doubt for a tag of ours** ("Q-01: to be confirmed", one side under words not known, or "existing"; `unsure` says what is a doubt) is no schedule sheet, and is not lost: it is listed apart (`doubted`), the run names it, and what it says goes with that tag's size.
- **A sheet is a page.** The same page again inside a joined set, with the same title, sizes, doubts and status words for the same tags, is one sheet. A file of door schedules is left out as a repeat only when its rows are the same word for word: the AI may still say what a heading means, and two files may differ under it.
- **A price** is money written as such: a pound sign, a euro sign, "GBP" or "EUR" anywhere on the page, or an amount ("1,450.00") close behind "price" or "cost", or under it in one table (`opening_words.json`). It shuts its own page, never its file; and the page whose table goes on from it. An amount overleaf counts by the headings of the page before: "1,457" in a column headed "Price" there shuts its page; so does one under "Net area", which is no price. So does a table right after a page left out, on the same uprights, whose headings name sizes and no column of tags ("", "Width", "Height"): what page 1 calls a price may stand under them.
- **Nothing lets a page back in; in doubt it is left out and told.** A unit behind a number, a heading that sounds like a measure, or headings of its own on a page that goes on: each such exception let a price through, and all are out. What the rules never look at is in the [rules register](rules-register.md#which-page-is-a-quotation).
- **A quotation is told by what it is, not by the word** (`left_out`). A page that calls itself one in a short line and prints an amount ("Total 450") is left out by itself. One that has the word for its title may print the amount up to 3 pages on (`REACH`): these pages go together, and any right after with an amount.
  **A page with the word for its title, above its table or in a row of its own inside it, needs no word beside the amount**: any number with two decimals, or with a comma for its thousands, is one, a size in metres too; and so is a whole number alone in a column, of a table with a heading of a size, whose heading we do not know as a tag, a size, a count or another word of a schedule (`no_money`): "Supply", "Value", "Supply & glazing".
  On the page right after a quotation, in a table with a heading of a size only, two decimals count, and so does a number alone in a column under a heading we do not know: a drawing there prints levels and dates. There a column of U-values or g-values alone (`measure`) may have its two decimals, as true schedules print them. A whole file is left out only where its first page has the word for a title:
  near the top, in no table, printed larger than the ordinary words or as the very first line. A label "QUOTE" on an elevation, or "Refer to the supplier's quote" broken over the lines of a narrow cell, shuts nothing by itself: only a page that also prints an amount.
- **A page left out is not read, and its sizes stay a question.** It is named, by file, page and reason, never with an amount. The tags that it prints a size for, or that stand in a door schedule there, are named where they have a letter and stand on a plan; door numbers with no letter are only counted, as one may be an amount.
  A door or a window whose size stands on such a page alone has no printed size: the steps after it say so and ask, and put nothing in its place. A person cannot have such a page read yet: P1240.
- **A table that goes on overleaf** with no headings of its own is read under those of the page before (`overleaf`), as the [doors' reader](#inside-doors) does: it is the first table there (a title block may stand under the other), its columns stand at the same places, and nothing is printed above it that was not above the other. A tag written another way than those before is in doubt. A line first thing overleaf with no tag ("TBC") puts the last row before it in doubt. A line of words alone in one cell there ("Rooflights", "Frame sizes") may be another table's title, or belong to the last row. The code does not try to tell: that row and every row under the line are held in doubt, on the pages after it too, till there is a heading. So are the rows overleaf where such a line ends the page before. A floor's name between the rows is no such line.
  Where that does not hold, rows with a tag of ours beside a size are named as not read. So is a door number with no letter, beside a size, one side of it or a word of doubt, the first of its row that stands on a plan, but only after a door schedule with such numbers in the same file.
  **What goes on from what is told by both readers**, each by its own rule (`Page.on`, `ds.OnPage`): the openings' reader knows no tag without a letter. A page that goes on, for either, from a page left out is left out whole, and told in the same way. A list by hand alone is read as before, each page by itself.
- **A file nobody may open** stands by name in `never_open.txt` in its own folder. Capital letters make no difference. It is skipped before it is opened, by the finder and by the two steps after it, from a list by hand and among the other plans too, and the run names it. A name there with no such file is said too. A file that cannot be read (damaged, or behind a password) is named, and the search goes on.
- **The drawing picks between two sizes** (`pick`). The printed width must be within 15% of the opening as drawn (`OFF`, the limit [a single size](#outside-openings) is held against).
- **One rule over all:** any doubt on any sheet that prints the tag goes with the size, whether that sheet's size is used or not, and names its sheet: [when a printed size is unsure](#when-a-printed-size-is-unsure). A sheet that prints no size and no doubt says nothing; its status words ("existing") still count. Where the sheets differ and no size is held, the question on the sizes says which of them is in doubt, and why.
- **Every way the sheets can agree or not,** the same for two sizes on one sheet as for two sheets. "Held" is sure; "held, asked" keeps the size with its question; "asked" holds no printed size. Each row is a drawn case in `tests/test_sheets_that_agree.py`; one more test tries nine kinds of sheet three at a time.

  | The sheets print for one tag | The width drawn | Result |
  |---|---|---|
  | one size, once or on every sheet that prints one | fits, or not known | held |
  | the same, and some sheet has a doubt ("TBC", a word not known, a cell not read) | fits, or not known | held, asked |
  | one size, and it does not fit | fits not | held, asked: [a doubt on a size](#outside-openings), not a choice |
  | one sheet the width, another the height | fits | held, both together |
  | two or more sizes | fits one | held; the source says which sheet, and names every other size with its sheet |
  | the same, and any of those sheets has a doubt | fits one | held, asked |
  | two or more sizes | fits two or more, and the titles say inside and outside doors | held; the source says "by its title" |
  | two or more sizes | fits two or more with no such titles, none, or not known | asked: every size with its sheet, never the nearest |
  | the tag twice on one sheet, with two sizes | any | asked, whatever the other sheets print |
  | no size on any sheet | any | asked |

- **A structural opening wins over a frame or a leaf,** on one sheet or two, when that frame goes into it: no more than 10 mm larger and no more than 0.2 m smaller, each way. One on another sheet that does not is another size, and the drawing picks. The two limits are a guess. What is held says which size it is: the structural opening for the hole in the wall, and the frame beside it as the window's own (`size_of`, `frame`).
- **A title only breaks a tie:** one sheet's heading says it is a schedule of inside doors, the other's of outside ones, and both widths fit. The source says so. A finishes schedule, or "see the internal door schedule", is no such heading.
- **Inside doors** take their sizes from door schedules only, by the same rule (`pick_door`). Where nothing picks, no size of either file is held, and no rooms or fire mark they differ in. Where the drawing picks a leaf that both files print and they differ in the hole beside it, that side of the hole is not held, and the question gives both numbers; one that a single file prints is held, asked. A door schedule that prints no size for the tag still says its rooms and its fire mark. The order of the files decides nothing. A card, or another table, that prints a size for the same tag is held against it (`other_sizes`), hole with hole, leaf with leaf, a leaf or a frame with the hole it goes into: one that fits the door as drawn and is not the same is a question naming both, and the door schedule's stays, `assumed`; one that does not fit is another opening's. A doubt on a card that fits, or whose size is not read, goes with the door too.
- **No sheet wins by its date, its revision letter or "superseded".** Two issues that differ and both fit are a question.
- **A list by hand still works** (`schedules` in the sheets file). **Alone, it gives what it gave before there was a search, line by line** (W1.446): the pages are read as one sheet, by the readers' own rules, and nothing on this page of picking and doubts holds. With the finder's list (`found`) beside it or in its place, all of it holds.
- **A doubt is asked once.** An inside door's schedule page is read twice, by the doors' reader and by the reader of cards. The doors' reader says where on each page the rows it read stand, reading a file's pages in order (`read_doors`): a second page may not say "door", or have no headings, and read alone it is no door schedule. The reader of cards then reads the page without those rows (`rest_of`), so a card beside the table keeps its own doubt. The same page issued alone in another file counts as that page. A file is told by its whole path: two folders may each have a "schedule.pdf".
- **Known limits.** A page of a quotation inside a joined set that prints no amount is looked at like any other, unless it lies between the quotation's title and its first amount, 3 pages on at most. A quotation that does not call itself one, or does so only in small letters lower on the page, and prints its amounts under words we do not know, is looked at too, and a line under its rows may then be quoted with its amount. A true schedule right after a quotation, with a number of two decimals ("1.08 m2") or a column of numbers under a heading we do not know, is left out, and so is a window schedule on the same uprights as a priced door schedule before it; that is told (P1279, P1280). A legend's note that breaks over two lines, so that "quotation" stands alone on the second, is taken for a title, and its page is left out and told: 12 pages of one known house (P1281). The rules on quotations and on the page overleaf were made on what one known house showed (F-005), so that house proves nothing new. Pages that are pictures are counted and named, not read. A new layout of table is not seen: "no schedule found" says how many pages were looked at. Where a schedule's heading names a leaf and words we do not know, the [doors' own question on headings](#inside-doors) is asked for a found sheet as for a listed one.

The words files are read as [UTF-8 on every machine](code-guidelines.md#4a-text-files) (W1.487): read another way, a pound sign is not known and a price shuts nothing. Run by `proto/w1232/schedules.py`, once a job (what a plan prints: `plan_words.py`), before `doors.py` and `openings.py`; tests in `tests/test_schedule_sheets.py`, `tests/test_sheets_that_agree.py`, `tests/test_every_unsure_size.py`.

#### When a printed size is unsure

**One function says it for all three, `unsure` in `opening_schedule.py`** (W1.446), wherever the finder's list is given. It takes every sheet that prints the tag, from either reader, and gives every reason, with the sheet's name when there is more than one. A window and an outside door are one path in the code, so one column.

| Beside the size the sheet prints | Window, outside door | Inside door, its door schedule | Inside door, a card or another table |
|---|---|---|---|
| words we know, that name the hole | sure | sure | gives no size: held against the schedule's |
| words we know, that name the frame or the leaf, or nothing | asked: taken for the hole; on another sheet than the hole's, nothing when it goes in, else another size | the leaf: sure. A frame, or nothing said: gives no size, asked | as above |
| a word of doubt ("TBC") | asked | asked | asked |
| a word not known, beside the number or in the heading | asked | asked. A heading that names a leaf or a hole goes to the AI first, and is asked about also then | asked |
| what is not read ("1110 by site") | asked | asked | asked |
| a line under its row with no tag | asked | asked | asked |
| one side alone, under words not known that name the opening ("S.O. width, site") | asked | asked | asked |
| one side of something else ("Sill height") | nothing, unless that side of the opening is printed nowhere: then asked | asked: every cell of a door schedule must be read (W1.259) | nothing |
| the tag twice, with two sizes | asked, none held | asked, none held | asked; the schedule's stays |
| two columns that differ for one thing | two sizes: the drawing picks | asked, none held | two sizes: each is held against the schedule's |
| a word of status ("existing") | a question on the opening, not on its size | nothing: whether a door is new is asked of every one already | the same |

- **Where the doubt stands makes no difference:** on the sheet used, on one that agrees, on one not used, on one with no size.
  Two sets of exceptions, each because the sheet itself says it is of something else: on a sheet that names the hole in words we know, the words of its other sizes do not count (the [limit decided in W1.325](#outside-openings)); and a card whose size does not fit the inside door as drawn is another opening's by the same tag, with its doubts.
- **What the drawing says makes no difference to a doubt,** only to which size is held. A size held that does not fit the drawing is asked about by itself.
- **Cannot happen:** an inside door with nothing drawn: it is found by its swing or by the break in its wall, and both have a width.
- **The test goes through the whole table,** `tests/test_every_unsure_size.py`: every kind of sheet in every state, alone and beside every other, with a drawing that fits, one that does not, and none (26,775 cases). What is expected is worked out there from what was printed. Three sheets at a time are nine kinds in `tests/test_sheets_that_agree.py`.

<a id="inside-doors"></a>
### Inside doors (built, W1.254)

This shows how a door gets its wall, its kind and its size. Code does every step but two: the AI says, by id, what stands at each place, and what a schedule's heading code does not know holds.

```mermaid
flowchart LR
    plan["the plan's lines<br/>and curves"] --> sw["door curves:<br/>hinge, width, leaves"]
    held["walls held"] --> k{{"places K on a held wall:<br/>a curve that shuts in it,<br/>or a break in both faces"}}
    sw --> k
    ink["the page as seen:<br/>is the face drawn here?"] --> k
    held --> two_j["two jambs a door apart,<br/>and a sign the wall is not whole:<br/>door_openings.py"] -- "no place<br/>there yet" --> k
    k --> ai["the AI, by id: single, pair, sliding,<br/>no door, outside, lift, not a door,<br/>cannot tell"]
    sch["door schedule:<br/>headings name the numbers"] --> size["size, with every doubt"]
    sch -- "a heading that names a leaf or<br/>a hole, and words we do not know" --> col["the AI, by id: that size,<br/>neither, cannot tell"]
    col -- "code reads the number;<br/>always a doubt" --> size
    tags["tags on the plan"] --> near["the one door<br/>clearly nearest"]
    two["another plan of the floor<br/>that prints the tags"] --> fit{{"do the sheets fit?"}}
    fit -- yes --> near
    fit -- no --> q["question"]
    near --> size
    ai --> add["opening add:<br/>BIM model validator"]
    ai -- "not a door, but a swing<br/>is drawn, and no place stands<br/>where else it may shut" --> q
    size --> add
    size -- "any doubt;<br/>one from the schedule on<br/>many doors: asked once" --> q
```

- **The curve** (`doors.py`). Short lines joined end to end, all turning one way, on one circle 0.35 to 1.4 m in radius and open 50 to 200 degrees. A true curve is cut into short pieces first
  (`door_sheet.py`), so both are found alike. A part hidden by another leaf is bridged, up to 0.15 m.
- **Looked up by place (W1.387).** The pieces that carry a curve on are looked for in the squares of 0.1 m its circle passes through, not among every line of the sheet; the dashes that carry on from a dash are worked out once. This changes the time only, never what is found.
- **A curve drawn dashed (W1.260).** The dashes are joined first; then every test above applies, as for a whole curve.
  - A dash is a piece, or a few joined end to end, 6 to 300 mm long, free at both ends: no other line ends there.
  - The next dash is the nearest one ahead, within 0.15 m, in line with the last and on the circle of those before it. So a line that crosses, or a second swing, does not lead it astray.
  - Four dashes or more. Three quarters of the dashes, and of the gaps, are within 1.6 times of the middle one: even, but one may be hidden, and the first and the last may be cut short, never longer. Each dash runs along the circle, within 8 degrees and 1 mm at each end: a hatch or a stair's treads do not.
  - Dashes that go on for 0.5 m on no circle are a straight line. A curve that goes on, evenly dashed, in another size is no swing.
  - Limit: one dash over 0.15 m, drawn in four pieces or more, was carried on along its circle by the older rule before; there the two-sizes test does not hold.
- **Its wall.** Hinge and shut edge stand within 0.12 m of a held wall and run along it. Where a leaf opens against a second wall, the wall that is open there wins.
  Two leaves that hang on one side and shut against each other are a pair.
- **When the AI says it is the wrong wall (W1.307).** "Not a door", said of a place found by a swing, takes the place away, not the swing. A swing can shut along two lines from its hinge; code looks at the other one.
  If a place that stands is within 0.3 m of its middle, that door has its own answer (a break with no tag in an outside wall is none: it passes for a window). If not, the run saves it (`elsewhere`, saved as `loose_swings`), and [the list](quantities.md) asks there if a door is missing, unless a lost door, or a tag at no door, is
  asked about within 0.75 m already. Nothing is held from it. Known limits: a curve that is no door (a winding stair, a round corner) is asked about too: on six known houses 7 new places on 17 floors, one of them a door; on the unseen one 2, one of them a door. A pair
  with no tag is asked about once a leaf.
- **Is the wall open there?** This is read off the page as it looks, not off the file's lines: a file may hold the wall right through, clipped or painted over. Label or threshold in the doorway: still open. Drawn right through: a question.
- **A break with no curve** in both faces, 0.45 to 2.6 m wide, is a place too. The AI may call it a door; without a tag that stays a question.
- **An outside wall** with a room held on one side only is not asked about: that is an outside door. The saved run lists it with its tag and the hole its schedule row prints, and each tag at no door saved, with its place, also one given to a place the AI then calls a lift's door: [the list](quantities.md) reads both (W1.272).
- **The schedule** (`door_schedule.py`). Two rules, one for a column and one for a table (W1.256):
  - **A column counts only for what its own heading says.** Hole, frame, clear way, leaf, fire, room or mark: it counts only when every word of the heading is known for that kind (words in `door_words.json`). A count (number of leaves, quantity) or a thickness is no size, no mark, and no word about a width. A heading that names a leaf or a hole and more than we know is a question.
  - **A heading with words we do not know goes to the AI, once a schedule (W1.316, [ADR 0139](../../decisions/0139-the-ai-says-what-an-unknown-heading-holds.md)).** Only one that names a leaf or a hole, not both nor another sized thing, a size, no number, and stands once in its table.
    The AI sees the headings and four cells, and says by id: structural opening, door leaf, neither, cannot tell. Code refuses an answer the heading does not name, and reads the numbers by the same rules. "As per survey" and "incl. lintel" have one form and two meanings: no rule of code tells them apart.
    A size let through this way is never sure: the heading is its doubt, one question for all its doors. The answer is saved (`columns.json`) and stands for that heading in that file; a run with `--saved` and no answer reads nothing there, as before.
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

    - **One size with words beside it (W1.316)** is read, and the words are its doubt: "820 x 2100 TBC" gives the size and the note "TBC", as printed. Any word is a doubt; there is no list of them. Not read: two sizes, any number left over, a word that names another
      thing (frame, clear, leaf in a hole's column), a single number with words. Such a size only fills a gap: where the row prints one with no words, or two of these differ, it stays unread. It is held as `assumed` with its question, an outside door's too.
    - A line with a number and no mark of its own may belong to the row above it or below it: both are questions.
    - The price is known: a column we do not understand that prints any number makes every door in it a question. Teaching the column its word is the way out, never a softer rule.
  - **A heading in two storeys (W1.316).** "DOOR LEAF" over "WIDTH" and "HEIGHT" belongs to both when the table's own rules show it: a level rule in the heading row, no upright above it between those columns, and one under it. Its words then go before each lower heading.
    Rules that do not show it, or a rule between the storeys that runs over half the table or more (it then parts two rows): a question, as before. A column understood without this keeps its reading.
  - **Every page of a file is read, in order (W1.258).** A page's first table goes on from the last table of the page before only when its columns stand at the same places and no other line is printed above it; then those headings hold. Overleaf, a mark written in another form than those before makes it and the rows after it questions.
  - A line between the rows with a word we do not know may be another table's title: the rows after it are questions. A floor's name is not, nor a row with only its mark filled.
  - **One cause, one question (W1.316).** The saved run lists apart what the schedule itself puts in doubt on each door (`by_schedule`). The same words on two doors of a storey or more are one question on the list, about all of them; each door still carries the doubt. Older doubts of an outside door's row do not reach the list yet (P381).
  - Not trusted: a second heading row that speaks of sizes, a mark with two different rows (over all schedules of the job), two columns that differ, a size wider than high. Where two rows or two columns differ, the first row or the smaller size is held, `assumed`; on the finder's list neither is (W1.446), for nobody chose between them.
  - **A pair** is held as both leaves together. Where the heading does not say one leaf or both, the printed hole and the drawn pair settle it when both are known and both agree within 15%; the door's source says so. Else it is a question.
  - Leaves wider than the hole, a hole more than 0.2 m wider than its leaves, or a width more than 15% off the drawn leaf: a question. With no leaf drawn, the break in the wall is the measure (W1.289): the printed hole, or the leaf where no hole is printed, more than 15% off it is a question. So is one leaf printed over 1.4 m.
- **The tag** (`door_tags.py`). To the door clearly nearest: within 1.2 m, and the next door 0.3 m further and twice as far. The same holds the other way round, tag against tag. A sign between two digits counts (5.66 is not 56.6); two marks that differ only in other signs take only a tag printed exactly so. A tag in two parts is joined when they stand side by side, or one right under the other in letters as high (W1.258); a part beside and a part below: neither. On the plan's own sheet a tag inside one door's swing is that door's.
  Two tags for one door or one tag for two: a question. The rooms in the row are checked against the names on the door's two sides: disagree is a question; not readable is one too when the tag came from another sheet.
- **Another sheet** (`sheet_fit.py`). Labels both sheets print (grid lines, room numbers) propose shifts; the held walls choose. More than half of the wall length must be drawn there, and 1.5 times as much as at any other shift. No fit: its tags are questions. On B-004 the eight right sheets fit at 58% to 76%;
  the ground floor's sheet laid on the first floor, 17%.
- **What is held** (`door_offer.py`). A sure size is the schedule's. A doubted one is `assumed` with its question, so no count by size takes it for sure. None printed: the drawn width, `scaled`, and a question. Status, the foot on the floor and heights are one question each for the storey.
- **Not found this way:** a door in a wall we do not hold (P440), unless its swing and leaf are drawn ([a door with no wall](#a-door-with-no-wall)); a swing whose hinge or open leaf stands by another wall that suits it better (P299: asked about when the AI says so, above); two jambs with no sign between them (P292, below). A tag with no door is listed, never dropped.

<a id="a-door-with-no-wall"></a>
#### A door with no wall (built, W1.377)

**Why.** Every place above is on a held wall. A door drawn in glazing, in a thin screen, in a single line or in a wall we did not trace has none, and was lost. What is drawn as a door is a door ([ADR 0174](../../decisions/0174-a-door-drawn-with-no-wall-held-still-counts.md)).

```mermaid
flowchart LR
    sw["a swing on the plan,<br/>its leaf drawn from the hinge"] --> p{"does a door<br/>stand there?"}
    p -- yes --> no["nothing"]
    p -- "no place, or its place<br/>is 'not a door'" --> pic["one picture of 3 m,<br/>a red line where it shuts"]
    pic --> ai["the AI, by id"]
    ai -- "inside door,<br/>cupboard door" --> f{"does it hang in front of<br/>an opening we hold, the<br/>sides between them closed?"}
    f -- no --> add["add_lone_door:<br/>place, width; assumed;<br/>one question"]
    f -- yes --> one["not held: one question<br/>on that opening"]
    ai -- "outside door,<br/>cannot tell" --> q["a question"]
    ai -- "screen or<br/>shower door" --> name["said by name"]
    ai -- "not a door" --> none["as before"]
    add -- "a held wall runs<br/>along it: refused" --> q
```

- **The sign** (`lone_doors.py`). A swing whose leaf is drawn: a line as long as its radius, from its hinge to one end of its curve. The leaf shuts at the other end. With a line at both ends, it shuts at the one nearer a held wall. A curve with no leaf is no sign: most are furniture.
- **A pair**: two such swings that shut against each other in line, within 0.15 m. One door, from hinge to hinge.
- **A door stands there** when the swing is that of one of our places, one that is not "not a door" and not an opening with no door; a file may draw the leaf shut, and then its line says nothing. Or when such a place runs the same way (within 45 degrees) no more than 0.5 m from the middle of the shut leaf. Some files draw a leaf's curve twice, or hang a pair clear of its wall.
- **In front of an opening** (`in_front`). A pair may hang at the front line of deep units, with the opening in the wall behind it. Whether that is the opening's door or a second one, as at the two ends of a small lobby, the drawing does not tell code. So the door is not held, nothing we hold changes, and one question stands on the opening: "the same door, or a second one?". All of these must hold, and none is a distance from the wall:
  1. the shut leaf runs as the opening's wall does, within 10 degrees, and lies clear of its face;
  2. along the wall it covers at least half of the narrower of the two;
  3. no other held wall crosses between them;
  4. at both sides drawn lines square to the wall close the passage, all the way from the leaf to the wall's face, and no further out than half a door's width beyond the two. A corridor is open there: its two doors are two. Its own open leaves can be such lines (P762).
- **The words**: `inside door`, `outside door`, `screen or shower door`, `cupboard door`, `not a door`, `cannot tell`. A cupboard's door counts, as it does in a wall: a cupboard, a store or a riser built into the house. A wardrobe and a kitchen unit are no door.
- **What is held**: the shut leaf as drawn, `assumed`, with the question "a door is drawn here and we hold no wall: is there a wall?". No wall is made up.
- **Its tag**: a tag no other door took, by the same rule of the nearest. Its size is the drawn one still (P760).
- **Saved** as `alone` in `doors.json`, and the AI's words in `near.json`. A saved run with no `near.json` lists the places as "not asked", and [the list](quantities.md) asks there.
- **Known fault** (P763): with no limit on how far, a real door across a narrow room lined with units is taken to be in front of the door opposite. One on F-012, 2.63 m away: asked about, not counted.
- **Not found this way**: a door with no swing (sliding, folding, shut), and one whose leaf is not drawn.
- [Result](../results/inside.md#result-of-a-door-with-no-wall)

<a id="between-two-jambs"></a>
#### An opening between two jambs (built, W1.328)

**Why.** A swing and a clean break are two ways to draw a door; a door part open, shut, sliding or in a pocket is drawn in others. One rule covers them all: **an opening is two jambs a door's width apart. What stands there is evidence, and one sign is enough.**
No list of door kinds, and no tag: a door placed at its tag was tried and stopped (W1.315). Why this way: [ADR 0144](../../decisions/0144-an-opening-is-two-jambs-and-a-sign.md).

```mermaid
flowchart LR
    w["a held inside wall"] --> j["jambs: lines square to it<br/>from face to face, but for<br/>a panel's slot"]
    x["not jambs: grid and dimension<br/>lines, a label's ground"] -. "left out" .-> j
    j --> o{"two jambs that follow<br/>each other, a door apart:<br/>is there a sign?"}
    o -- "a face is not drawn" --> k["a place K"]
    o -- "a panel ends in it" --> k
    o -- "a leaf stands at a jamb" --> k
    o -- "filled beside it, empty in it" --> k
    o -- none --> n["a piece of wall:<br/>no place"]
    k --> ai["the AI says what it is;<br/>code measures jamb to jamb"]
```

- **Where it stands.** After the swings and the breaks (`with_openings`, `door_openings.py`). A place they found stays as it was. Only breaks less than half as wide as the opening they lie in give way to it: a line down the middle of a wide opening parts it in two.
- **A jamb.** Lines within 10 degrees of square to the wall, within 50 mm of each other along it, that together reach from face to face; they may stop 30 mm past a face (a frame stands proud).
  A slot of at most 80 mm, and at most 0.7 of the wall, may be open: a panel runs through it. The wall's own ends count.
  A line that runs on past both faces, whole or in dashes, is a grid's or a dimension's, unless a piece of it stops at a face (a wall that meets this one). A box drawn with its diagonal, wider than 0.2 m, is a label's ground laid over the wall.
- **Width:** 0.45 to 3.1 m, jamb to jamb: one narrow leaf, to two of the widest with their frame.
- **The signs.** One is enough, none is a must:
  - *A face is not drawn* over a fifth or more of the opening, as seen on the page.
  - *A panel ends in it:* a thin bar (12 to 70 mm) inside the wall and along it comes in past a jamb and ends there. The longer part lies in its pocket; so the pocket itself is no second opening.
  - *A leaf stands at a jamb:* a line 0.75 to 1.1 times the opening's width, at any angle, from a jamb off the wall. Its far end is free, or meets only short lines: the bar's end, or its curve, however short.
    A line that lies on the leaf itself, either way round, is the leaf drawn again and no other line: a PDF may draw a line twice (W1.344). Not a line of a held wall, nor the leaf of a swing found already.
  - *Filled beside it, empty in it:* hatch or fill on both sides, none between. This finds a threshold drawn along both faces.
- **After that nothing is new:** the same labels, tags, sizes and doubts as a break ([above](#inside-doors)). With no tag, a door here is a question.
- **Not found:** a doorway with both faces drawn through, no leaf, no panel and no fill in the wall. It looks like a piece of wall between two studs (P292). Outside walls are left alone.
- **Two jamb rules.** [Windows and outside doors](#outside-openings) have a jamb rule of their own (`openings.py`), looser on purpose: there every stretch goes to the AI, here only one with a sign. The two are not joined (P580):

  | A jamb | Here, inside walls | Outside walls |
  |---|---|---|
  | off square, at most | 10 degrees | 30 degrees |
  | lines taken together | 50 mm | 60 mm |
  | how much of the wall's thickness | face to face, but for a panel's slot | half |
  | past both faces, no jamb | 30 mm, unless a piece stops at a face | 150 mm |
- What it found on five known houses: [results](../results/inside.md#result-of-openings-between-two-jambs).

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
- **What list 3 found.** A height typed under the width. Against a drawn leaf it was a question already; a place with no swing has none to compare. There a printed leaf over 1.4 m is now a question, and since W1.289 so is a width more than 15% off the break in the wall.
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

### Roof lights (W1.419, element built, reader designed)

A roof light is a hole in the ceiling of the room it is drawn in. It cuts no floor. The BIM model can hold one now; no reading offers one yet and nobody is asked, so that ceiling is too large: 27.6 m2 on three of five known houses.

```mermaid
flowchart LR
    plan["the lines and words<br/>inside a held room"] --> box["code: the boxes drawn there<br/>(the one finder, W1.420)"]
    box --> c{"a candidate?"}
    c -- "a cross in it" --> id["ids K1 ..., a picture of each"]
    c -- "no cross, and a roof light's<br/>word or tag in it" --> id
    c -- "neither" --> drop["dropped, counted in the report"]
    id --> ai["the AI says by id: roof light,<br/>hole in the floor, a machine or furniture,<br/>something else, cannot tell"]
    ai -- "roof light" --> m["code measures the box"] --> add{"BIM model:<br/>may it be held?"}
    ai -- "cannot tell" --> q["one question,<br/>nothing comes off"]
    ai -- "anything else" --> no["not ours"]
    add -- Accepted --> hole["a hole in that room's ceiling"]
    add -- Refused --> q
```

**The three ways it is drawn** on the known sheets:

| How | Where seen | Candidate by |
|---|---|---|
| a box with both diagonals, mostly dashed | F-005 (6), F-009 (4) | the cross |
| a plain box, dashed or whole, with a word or tag in it | F-012 (3 large, 4 under 1 m2), P-003 (4) | the word; every box round it, each with an id: the AI says which |
| an oval with a cross in it | F-009 (1) | not found: the last step (P1130). Until then its cross, drawn whole, is a candidate with no box: a question |

- **The words only help to find a box; they never decide.** They are data in one list: roof light, rooflight, skylight, RL, RFL, with a number or none. A word with no box round it is a question: "a roof light is printed here and we found no outline".
- **What the AI is asked:** one picture a candidate, with the room round it, and its id. It gives a word of the closed list and no size. A machine with a cross on it, 0.6 x 0.6 m, is a candidate too; that is what the question is for.
- **What is measured:** the four corners of the box, on the plan. Least size offered: 0.3 m2. The smallest seen is 0.41.
- **The box is the glass, the kerb or the opening?** The plan does not say. We take the box as drawn, `scaled`, and the line says so.
- **Seen from two floors: start from the ceiling.** A light comes off the ceiling of the room it lies in, on the plan where that ceiling is the roof. The attic's plan may draw the light of the landing below again, and the
  landing's plan may draw one that is seen through the opening of the stair. So:
  - an **upper** light in a room with a ceiling always comes off that room; no doubt about a lower one keeps it on;
  - the **lower** one is the one in doubt. Where the two storeys are [laid over each other](quantities.md#by-place): clear of the floor above, it lies in a lower roof and comes off; under the floor above it never does;
  - under the floor above with none drawn at that place there, or partly under it: asked. Where the storeys are not laid: nothing comes off below, and one question gives its size and how many like it are drawn above.
- **In a space read as having no ceiling** (a stair, a void) nothing comes off, so it is asked about: the space may be read wrong. One F-005 light of 0.9 m2 is in a room in one reading and in such a space in the other.
- **When it is offered:** in `held.hold`, once every storey is held: only then is it known which ceilings are a roof. The add is refused on a closed storey today; the reader's commit opens it for ceiling holes alone.

**In the BIM model** (built, [the element](bim-model-inside.md#a-hole-in-a-ceiling), `CeilingHoleIn`):

- It belongs to a **room**, not to a ceiling element. So it does not wait for how a slope will be held: the BIM model holds no sloping ceiling yet (parked, P1060).
- Checked at the add: it lies in its room and over no other one. A box over a wall or in two rooms is refused, and that is a question. Over a stair or a void only what is ceiling comes off.
- `ceiling_area` takes it off as it takes a hole in the floor above, and every size comes off there. Which small ones stay in the list's line is [the standard's](measuring.md#holes): 1 m2 or less, inside, stays in.
- **In a sloping ceiling** the plan's size is less than the true one. It is held as drawn, `assumed`, with one question. No pitch is guessed. Once the slope is read, the true size follows from it.
- **Count and size stay available**, also under 1 m2: a roof light is work of its own. No line in the list yet, only a row (P1131).

**Tried on the known sheets**, with the finder alone and no AI (30 Dec 2026): all 10 crossed ones found on F-005 and F-009. F-012's three large ones are missed: the gaps between their
dashes are a little wider than the finder's 0.15 m. No wider number is chosen: the finder is to learn the gap from each line (W1.420, P1132).
The 10 found, and F-009's landing light drawn again on the attic, were offered to the BIM model by a trial script, in both readings: each lies in one held space and none is refused.

[ADR 0198](../../decisions/0198-a-roof-light-is-a-hole-in-its-own-room-s-ceiling.md), [brief](../../requirements/briefs/W1.419.md).

<a id="roofs"></a>
## 7. Roofs (built, W1.330, prototype step)

**The AI's choice of a roof's sides is never sure by itself.** On six known houses it missed two of its four marks ([the numbers](../results/roofs.md)): lengths by kind held on 3 of 6, and one reading drew a small roof short with no question.
So every slope, area and length that rests on its picks is `assumed`, with one question a roof: "Is this the roof?". It becomes sure only by a person's yes, or by the person's own picks (`offer_roof(..., person=True)`). The checks and the measuring are the same either way.

Two earlier tries stopped too ([28 Dec](../results/night-28-dec.md)). Both failed on lines, not on the idea: a side drawn as several short pieces did not close, and a side had no id. This mends those two.

```mermaid
flowchart TD
    rp["roof plan"] --> j["pieces that run on in one another:<br/>one line, one id (L)"]
    j --> c["even rows of tiles or boards:<br/>set apart, still with ids"]
    se["sections, elevations"] --> v["lines at a roof's angle,<br/>measured (V)"]
    all["every sheet given"] --> pr["pitches in print (P)"]
    c --> ai{{"the AI, by id: the outline;<br/>each slope's sides, their kinds,<br/>and the P or V that shows its pitch"}}
    v --> ai
    pr --> ai
    ai --> k["code: a corner is where two sides<br/>cross; corners that are one point<br/>are knitted"]
    k --> p["code: the pitch, printed first,<br/>then measured, then from the<br/>slope across a hip or valley"]
    p --> b[("BIM model:<br/>add_roof, add_roof_part,<br/>close_roof")]
    b -- "Refused: which rule, where<br/>(3 rounds at most)" --> ai
    b --> q["one question a roof:<br/>is this the roof?<br/>and what else is in doubt"]
    q --> h{{"a person: yes,<br/>or their own picks"}}
    h -- "read again, now sure" --> k
```

| Step | Rule | Code |
|---|---|---|
| **One side, one line** | the longest piece leads; others join when both their ends lie on its line and the gap is no more than a dash. Pieces that meet end to end and hardly turn are one line too: a wavy tile edge. A line in an even row is a tile course, unless another way's line ends on its end: the last course is often the eaves | `roof_lines.py` |
| **What the AI may say** | ids, part kinds and side kinds from [the closed sets](bim-model-roof.md#what-it-holds). `L3+L4` is one side: two pieces that run on, or the two edges of a band, whose middle line counts | `roof_sides.py` |
| **Corners** | where two sides in a row cross as whole lines. A line may run on at most 1.5 m past its end to get there; further, or two sides that run the same way: a side is missing, and it is said which. What a chimney or a dormer hides of the way does not count: a hip runs on under it | `roof_sides.py` |
| **A side with no line** | the AI says `missing`, with its kind. Code closes the shape straight across between the free ends beside it; the part is `assumed`, with the question on the shape. Two in a row are said back, never closed. **A missing side hides nothing else** (W1.341): a roof with one is always closed with a question, and such a close runs no check of the cover or the shared sides; so the reader asks both itself, each apart, and says back what they refuse | `roof_sides.py`, `roof_offer.py` |
| **A part that is not held** | it hides nothing else either (W1.347): the reader asks both checks of the whole roof, each apart, also when a part was refused or has no outline. What such a part does to them is [below](#roof-part-not-held) | `roof_offer.py` (`_gap`, `_alone`) |
| **Where the roof is short** | a gap in the cover, its size and place, is said back to the AI and put into the one question on the shape, for the person, on every roof. A trial on a copy finds it first | `roof_offer.py` (`offer_roof`) |
| **Knitting** | hips and a ridge as drawn seldom cross in exactly one point. Corners of different parts within 0.15 m are one, nearest first; a corner that near another part's side is laid on it. Never two corners of one part, and never onto a line the part itself has: what one part shows apart is apart | `roof_sides.py` |
| **Ridge or top** | one drawn line can be a ridge and then the edge of a flat. Code cuts it where another part has a corner on it; a flat across makes the piece `top`, a slope `ridge` | `roof_offer.py` |
| **Pitch** | printed words first (`dimensioned`), else the line measured on a section or an elevation (`scaled`). An angle needs no scale. Two that differ by over 1 degree: `assumed`, one question with both. Neither: worked out over a hip or a valley ([below](#roof-pitch-over-a-hip)); else `missing`, a question. Never a usual pitch. Each slope's source says which, with the sheet | `pitches.py`, `roof_offer.py` |
| **Slopes that do not meet** | two sure pitches that cannot both be right along a shared hip or valley (over 2 degrees): every slope in such a clash is `assumed`, one question. Code cannot tell which is wrong. A pitch worked out from one of them is as doubtful | `roof_offer.py` |
| **What stays in doubt** | one question on the shape, for the whole roof: "Is this the roof?" for the AI's picks, always, naming the parts to look at first; for a person's picks only where a side is missing or a check fails. Where the slopes do not cover the outline it says so, with size and place, and it names every part that is not held. One on dormers whose own roof is not read, or is refused: such a dormer is `assumed`, and so is the slope it takes area off. Then the pitches. Every total that rests on a doubt says `assumed` or `missing` | `roof_offer.py` |
| **What was left out, listed** | every tile course set aside, by id; every line inside a slope that no part uses (`loose_lines`). `check` shows the loose lines to the AI; the courses are in the pictures of `look` (`plan-courses`) and in what `read` writes. They raise no question of their own | `roof_sides.py`, `proto/w1330/roof.py` |

<a id="roof-pitch-over-a-hip"></a>
**A pitch worked out over a hip or a valley.** Two flat slopes rise the same along the line where they meet, so the line's direction on plan and one pitch give the other
([the sum](bim-model-roof.md#roof-checks)). The eaves need not be at one level for that. What it needs is that the drawn line is where the two slopes truly meet. Code takes that as sure (`calculated`)
only where the line starts at the corner of both slopes' eaves, which also puts both eaves at one level there. Anywhere else the pitch is `assumed`, with a question. Worked out from a guess, it is the same guess, also when the doubt is found later.

<a id="roof-part-not-held"></a>
**A part that is not held, and the checks of the whole roof** (W1.347). One fault is said once, and it hides no other.

```mermaid
flowchart LR
    n["a part the AI named<br/>that is not held"] --> o{"has it an outline?"}
    o -- "yes: the BIM model<br/>refused it" --> c["it counts as if it lay there:<br/>its own gap is not said again"]
    o -- "no, or it is said to be on<br/>a dormer it is not on" --> m["the gap is said once:<br/>all or part of this may be S1"]
    c --> k["cover, and shared sides:<br/>what is still wrong is another fault"]
    m --> k
    k --> ai["said back to the AI"]
    k -- "a gap in the cover" --> q["in the person's question"]
    n -- "which part, and its size" --> q
```

- **The person is told of each part that is not held, once**, after any gap: which part, its area on plan if it has an outline, and that it is not held in the roof. A part the gap may be is named there already. The roof held is short by these parts too, and after
  the third round nobody else would say so. To the AI nothing is added: the refusal is said back at the part. Only where a gap counts a refused part do the AI's words say so. A roof where every part is held has neither.
- **Two slopes that do not agree on a side** (`sides-shared`): a side is not said when it is alone only because the slope across it is not held. A wrong side kind, a wrong pitch or a lost line of that slope is said already, at the slope itself, and "give both the same kind" could send the AI to mend its neighbour instead.
  The side is asked about again once the slope is held. A side between two held slopes is always said; so is one beside a slope left out, unless a part with no outline may be that slope. Code stands in, for that one check, a neighbour that agrees; nothing of it enters the BIM model.
- **A part with no outline may not be the whole gap.** Code cannot tell it from a slope left out beside it, so it says "all or part".
- **A loop of the outline that cannot be made:** slopes that then lie outside the outline are said once, with "this may be a loop of the outline that could not be made".
- **Not seen:** a slope left out where a refused part, with a side picked too far, already lies. It shows once that part is right.

- **Known gaps:** a slope whose only level side is a foot on a flat roof is refused, and asked about (P450). An outline and its slopes that are drawn short alike pass every check: nothing sets the outline beside the walls or another sheet yet, so only the person who is asked can see it (P451).
- **The person's yes is not wired:** `roof.py show` draws the picks on the plan, but nothing yet takes the answer or lets a person pick (P457).
- **A curved roof is not measured as curved.** The AI may give it as a flat (a barrel dormer): it is then held with its area on plan, so its area is short. No question of its own says so: the person asked "Is this the roof?" must look for them (P456).
- **An elevation shows a pitch only end on.** Seen from any other side the same slope looks steeper or is not seen as a line at all. Code cannot tell; the AI picks, and `slopes-meet` and the second sheet check it.
- **No digit of the AI's enters.** Its answer is ids and words; the pictures and the check are in `proto/w1330/` (`roof.py`, `prompts/roof.v2.md`, `score.py`).
- **Not read:** picture pages, a roof drawn on an elevation as a shaded picture (its pitch is then a question), altered houses. Dots shorter than 1 mm with no longer piece among them make no line.
- **What the draft needs next** (not built): the slope area, and the lengths by kind, from `roof_totals`; each carries its basis and its question (P455).

Tests: `tests/test_roof_reader.py`, a hipped house drawn by code: sides in 1, 3, 12 and 17 pieces, a wave, a band, tile courses, lines that stop short, hips that miss each other, a hip under a chimney, a missing side alone and with each slope left out, two in a row, the AI's picks beside a person's, a dormer with and without its own slopes, a thin strip beside a ridge, a ridge that becomes a flat's edge, each wrong pick, each way to a pitch; each slope refused in three ways, alone and with each other slope left out; each slope with no outline; a part on a dormer it is not on; a loop of the outline that cannot be made.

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
| 5 (built ahead in part, W1.318, W1.325: [as built](#outside-openings); not the elevation boxes) | openings: plan gaps and schedule rows, fixed labels | window and door symbols in the walls, tags, a schedule table; boxes on the elevation | every opening on its wall with its size; the "found but not held" cases |
| 6 | gap candidates | a wall that is all sliding door; an open car port side | the gap wall offered with assumed faces and its opening; the open side listed |
| 7 | the drawing list by code: boxes, title blocks, the crop | title blocks; two drawings on one sheet; a later revision | the list equals the hand-given one of step 1 |
| 8 | the answer shape for every id kind in `labels.py`; the checker's doubtful rules | nothing new | refused answers: a digit, an unknown id, a label from another kind's set |
| 9 | the scale check: **built** for one drawing in its box ([as built](#page-scale), W1.335); `from the plan` is not | printed dimensions; a sheet printed at twice its stated scale | the wrong stated scale caught; a scale from the plan's width accepted only on a standard scale |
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

- **Windows and outside doors on plans.** Both inside doors ([as built](#inside-doors)) and, since W1.318, windows and outside doors ([as built](#outside-openings)) are found by code and named by the AI. There is no survey of how the work jobs draw windows and doors, so code looks for
  jambs, not for window symbols, and the AI says by id what stands between them. It has run on five known houses only.
- **Window schedules.** The door schedule reader is built ([inside doors](#inside-doors), `door_schedule.py`). Tables and cards of windows
  and outside doors are read by `opening_schedule.py` ([as built](#outside-openings)), built on the sheets of four known houses.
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
| `bim/reader/job/boxed.py` | step 3: [a wall with a line on one face and an arc on the other](#walls-curved-on-one-face), as short pieces, **built** (W1.383); tests in `tests/test_boxed.py` |
| `bim/reader/job/hatched.py` | step 3: [a wall with a hatch and no line behind it](#walls-with-a-hatch-and-no-line-behind-it) (built, W1.394): plain geometry in paper mm |
| `bim/reader/job/meets.py` | step 3: [slanted walls that end at one point, met face to face](#slanted-walls-meet), **built** (W1.367); tests in `tests/test_wall_meets.py` |
| `bim/reader/job/grid_step.py` | step 3: [the step of a sheet's grid](#the-step-of-a-sheets-grid), **built** (W1.354); tests in `tests/test_grid_step.py` |
| `bim/reader/job/settle.py` | step 3: found pieces and traced walls settled into one set, **built** (W1.237); tests in `tests/test_settle_walls.py` |
| `bim/reader/job/ends.py` | step 3: a wall's end run on over a slit to the wall it meets, **built** (W1.246), or through an opening by its label (W1.356); tests in `tests/test_wall_ends.py` |
| `bim/reader/job/corners.py` | step 3: outside walls run to where their middle lines cross, and scraps a longer one covers left out, **built** (W1.247); tests in `tests/test_outside_corners.py` |
| `bim/reader/job/ring.py` | step 3: an open ring cut another way at its corners and thicker stretches, kept only when `walls-close` accepts it, **built** (W1.331); tests in `tests/test_ring_shut.py` |
| `bim/reader/job/open_lines.py` | step 3: how far an open line goes, the wall an edge lies along, and which rooms rest on an open line, **built** (W1.244, W1.245, W1.336); tests in `tests/test_open_lines.py` |
| `bim/reader/job/left_open.py` | step 3: a gap the AI calls "already closed" that still stands open, and the spaces it runs through, **built** (W1.250); tests in `tests/test_left_open.py` |
| `bim/reader/job/screens.py` | step 3: lines that could be a thin glass screen, and the rooms not sure beside one, **built** (W1.249); tests in `tests/test_screens.py` |
| `bim/reader/job/stairs.py` | step 3: stairs by their treads: the places, the signs, the outline (W1.320); tests in `tests/test_stairs.py` |
| `bim/reader/job/stair_lines.py`, `stair_labels.py`, `stair_cut.py`, `stair_offer.py` | step 3: the lines at a place with their ids, a stair measured off the lines the AI names, its outline up to the break line, and its opening offered to the BIM model, **built; no reading calls `offer`** (W1.326); run by `proto/w1232/stairs.py`, which writes `stairs.json` (with `opening`) for [the list](quantities.md#stair-opening) (W1.372); tests in `tests/test_stair_labels.py`, `tests/test_stair_offer.py` |
| `bim/reader/job/second_space.py` | step 3: signs that a second space stands in a room held under one name, and of a void in a space, **built** (W1.265, W1.336); tests in `tests/test_second_space.py` |
| `bim/reader/job/layers.py` | step 3: an outside wall found in several layers made one wall, or a question, **built** (W1.266); tests in `tests/test_wall_layers.py`, and the whole rough step on a made-up floor in `tests/test_rooms_step.py` |
| `bim/reader/job/doors.py`, `door_sheet.py` | inside doors: curves, whole or dashed, breaks and their wall; a page's lines, words and ink, **built** (W1.254, W1.260); tests in `tests/test_inside_doors.py` |
| `bim/reader/job/lone_doors.py` | a door drawn with no wall held, and one in front of an opening, **built** (W1.377); its look is `proto/w1232/near_look.py`; tests in `tests/test_lone_doors.py` |
| `bim/reader/job/door_openings.py` | inside doors drawn without a usual swing: two jambs and a sign, **built** (W1.328); tests in `tests/test_door_openings.py` |
| `bim/reader/job/door_schedule.py`, `door_words.json`, `door_tags.py`, `sheet_fit.py`, `door_offer.py` | the schedule by its headings, whose tag it is, two sheets lined up, what is offered and every doubt, **built** (W1.254); same tests |
| `bim/reader/job/room_names.py`, `room_words.json` | room names, areas, sizes and the room list, from the page's text, **built** (W1.240, W1.241); which texts are a known room's name ([used by the list](quantities.md#walked-into), W1.462); tests in `tests/test_room_names.py` |
| `bim/reader/job/roof_lines.py`, `roof_sides.py`, `pitches.py`, `roof_offer.py` | [roofs](#roofs): lines, corners, pitch, what is offered, **built** (W1.330); tests in `tests/test_roof_reader.py` |
| `bim/reader/job/parts.py` | step 4: the overlay, the patches, storey names |
| `bim/reader/job/level_sheet.py`, `levels.py`, `level_finders/` | step 5: the level finders, **built** (W1.230); the picks, the datum and the agreement of drawings are not |
| `bim/reader/job/heights/` | step 5: ceiling heights and storey levels, **built** (W1.332): [heights.md](heights.md); tests in `tests/test_heights.py` |
| `bim/reader/job/openings.py`, `opening_tags.py`, `opening_schedule.py`, `opening_sheet.py`, `opening_words.json` | step 6, windows and outside doors: the places in a held outside wall, whose tag it is, the size the schedule or a card prints, a page's words and rules, the words as data, **built** (W1.318, W1.325); tests in `tests/test_outside_openings.py` |
| `bim/reader/job/schedule_sheets.py` | steps 5 and 6: which pages print the sizes, and which of two printed sizes is an opening's, **built** ([W1.415, W1.434, W1.446](#which-sheets-print-the-sizes)); tests in `tests/test_schedule_sheets.py`, `tests/test_sheets_that_agree.py`, `tests/test_every_unsure_size.py` |
| boxes on the elevations (heights, sills, arched heads) | step 6, the rest: planned |
| `bim/reader/job/offer.py` | the adds in order, the rebuild per round, the run report |
| `bim/reader/labels.py` (changed) | the id kinds, their closed sets and the `picks` block, as data |

The one-sheet core (`bim/reader/core/`) is closed and is not changed by any of this.

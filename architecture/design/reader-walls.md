# The walls of every storey (the drawing reader, a whole job)

**What this page is for:** how the walls of a floor are found, labelled, measured and joined, from the extent of the drawing to the ring of outside walls shut.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [drawing reader](bim-reader.md) → [a whole job](bim-reader-job.md) → **this page**.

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
  It holds for the box a person drew too. Where a person has answered, their box is the drawing, and their answer stands as [above](reader-scale.md#page-scale).
- **Doors** are counted in the person's box, as before.
- **Written down:** `DrawingScale.looked`, and `scale_looked_mm` in a reading's `found.json` and `measured.json`, paper mm.

How often the extent holds the whole drawing (every printed length, 95% of its ink, at most 5% of a neighbour's), with the box drawn 0 to 25 mm too small on each side by chance: 55 of 59 known floor plans, 147 of 165 sections,
elevations and roofs. Known drawings only. Where it falls short, a title or a loose edge is left out; two elevations and sections took a neighbour in. It takes under 1.2 s, on the densest known sheet 1.9 s
(2.3 s on its first run), and only where the box proves nothing and nothing in it disagrees.

Result: [the drawing's extent](../results/reader.md#the-extent).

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
- **At its ends** (`run_together`, and `at_faces` in `bim/reader/floor/lines.py`, the rule of every trace). An arc often ends 50 to 100 mm short of the next wall, for a straight stub goes on from it. Every face stays on its
  own drawn line; a corner moves by 1.6 mm on paper at most (`END_MM`). A stub shorter than that reach is no longer cut to nothing at its other end.
- **A wall left with no length** (W1.553). A round wall of one short piece may have both ends within reach of one held face, and both go to it; or two round walls run both ends of a short straight one to one point. Such a wall
  takes no further part (`Round.alone`): no end meets it, and it cuts nothing. It is offered as it is, and the BIM model refuses it: "A wall face is shorter than 10 mm". The floor is read.
- **The same wherever a wall is cut** (W1.553). A strip or a trace with a face of no length, as it came or after a cut at a wall, a corner or the ring: nothing more is cut by it or meets it, and it stands under "not held". A strip is
  not cut at a side that one of its faces runs along; one that comes out over a km long on paper is "not measured", as a floor with it may never end. A refused wall that is flat, crosses itself or has a corner turned inwards stays a sign of a wall.
  Held by floors drawn at random (`tests/random_floors.py`).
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
  The average depth keeps the floor beside it right: on the drawn case within 0.0005 m2. A step differs from the arc by 25 mm at most (`PIECE_M`), or 10% of a thin wall (`UNEVEN_PCT`); where the arc runs steep, a piece is 15 mm long instead, as none may be as short as a join.
- **Which end the arc needs.** Within 1.6 mm on paper (`END_MM`) of a held wall's face, and running the same way there to 20 degrees (`TURN_DEG`). A door's swing meets its own wall square, and the wall it opens against too.
- **Where the wall stops.** The AI's stretches, end to end along one side of the box, are one wall. An end runs on to the next held wall for as long as line and arc are both drawn, to the further of the two corners of that wall's end,
  or to its side, so that no slit is left. Where the AI traced the solid corner of the box as a pier, the pieces may run into it.
- **Thickness 50 mm to 1 m,** the range of an existing wall (`THICK_EXISTING_M`), as what is behind the arc may be boxing. Hence the question.
- **A pier's side** that ends beside many short pieces is run just into the nearest of them (`boxed` in `bim/reader/floor/lines.py`); before, each piece pushed it further.
- **A pier with both sides on one drawn line** has no thickness (W1.563): it is no pier, and is told as "not measured".
- **Limits.** Seen on one house. An arc that meets a wall square, or whose wall is not held, stays not measured, and is said. One side of the box is 11 to 27 pieces; they are one wall to a builder (P513).

Code: `bim/reader/job/boxed.py` (`boxed_in`), called by `bim/reader/floor/walls.py`.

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

Code: `bim/reader/job/hatched.py` (`hatched`), called by `traced` in `bim/reader/floor/lines.py`.

<a id="slanted-walls-meet"></a>
### Slanted walls meet (built, W1.367)

Code: `bim/reader/job/meets.py` (`slanted`, `meeting`), called by `bim/reader/floor/walls.py`. Each trace is measured alone, and an end cut square leaves a gap or a lap where two walls turn at a slant: a bay's corner, or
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
  ([the known exception](bim-reader-job.md#known-exception)). Here faces are only cut at a piece's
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
- **0.45 to 3.1 m** is the width of [an opening between two jambs](reader-doors.md#between-two-jambs) (`WIDE_M`), not a new number.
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
([ADR 0146](../../decisions/0146-the-ring-is-cut-another-way-the-check-stays.md)). No AI call. Used today by the rough rooms reading (`bim/reader/floor/walls.py`). On ten known floors the ring closes on 7 and 6, from 3 and 2: one short of the mark of 7 in the second reading ([result](../results/outside-and-openings.md#result-of-the-ring-shut)).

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

<a id="two-looks"></a>
### The AI is asked for whole walls, then looks again once (W1.242)

Rough, in the rough rooms reading, not in the drawing reader proper. The first look and the looks at the gaps and the spaces are in `bim/reader/floor/` (W1.561); the second look is still in `proto/w1232/look_again.py`. This shows the two questions and what code does between them.

```mermaid
flowchart TD
    find["code: the finders' strips H1 ...,<br/>each shaded from end to end"] --> one["first look (the AI): labels each strip;<br/>traces the whole wall where a strip is one<br/>layer or one stretch, and walls with no strip"]
    one --> build["code: measures every trace, settles,<br/>offers walls and rooms to the BIM model validator,<br/>runs the floor check"]
    build --> open["code: what is still open, with ids<br/>A: spaces and rooms; E: wall ends;<br/>and the walls not held, with the reason"]
    open --> two["look again (the AI), once: an answer for each id;<br/>a new trace, a trace replaced or dropped,<br/>a label changed; or 'nothing there'"]
    two --> again["code: a new, empty BIM model;<br/>the whole job is offered again"]
    again --> left["still open: a question"]
```

- **A wall not held** is shown by ids the AI can answer with: of layers, its strips; a boxed piece not at all (W1.584).
- **The rule is [look again](bim-reader-job.md#look-again-the-whole-job-is-rebuilt)'s:** the same candidates, labels changed or walls repaired, a new BIM model. It uses
  one round of the three: whoever runs it runs it once; no code counts the rounds. Round 1 stays on disk beside it, with what was shown and what was answered.
- **What the AI is shown:** the plan, the walls held, the rooms held (shaded), the open places, and for each wall not held the rule that refused it. The
  names listed are the ones code read. It is shown no count and no number of rooms to expect.
- **A trace is a position to look near**, not a measurement: code finds the drawn lines
  ([faces](#faces-on-one-drawn-line); an end with no line there stays as traced: [the known exception](bim-reader-job.md#known-exception)), settles ([pieces and traces](#pieces-and-traces-settled)) and checks as before. Nothing in those changed.
- **An answer is refused whole** when it names an unknown id or a word outside the set, or leaves out an id asked about. **It is asked for once more** (W1.309), one rule for every step that asks the AI here: the first look, gaps, spaces, look
  again, [glass screens](reader-rooms.md#glass-screens), [doors](reader-doors.md#inside-doors) (`bim/reader/floor/ask.py`, `ask`). The same prompt goes again, with the reason and the ids under it. Refused again, the step stops and names them; there is never a third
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

- **An answer that cannot be read is a refused answer** (W1.362): no JSON object, one cut off, more than one, or a brace after it; so is a call that fails, runs over its time or gives nothing ([the AI busy](model-calls.md#the-one-caller-w1514) is not). It uses the one second call.
  **Of two objects code never takes one**: the AI may have corrected itself, and code cannot say which it means. Words with no brace round one object are let be. What came stays as `NAME_refused_raw.json`, and
  `NAME_refused.json` says why (`not_read`). `once` is for `ask` alone.

- **Gaps and spaces that did not move keep their word** when `look_gaps.py` and `look_rooms.py` are given `--before` (`words.py: kept`, in `bim/reader/floor/`); only the others are asked about again.
- **The prompts** are files with a version: `bim/reader/floor/prompts/`. The first look is v2 (v1: up to W1.241). All ask [one version of the AI](model-calls.md#one-version-w1481).

Result on nine floors, three of them jobs never run before: [rooms](../results/inside.md#result-of-two-looks).

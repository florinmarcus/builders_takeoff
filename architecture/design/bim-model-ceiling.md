# A sloping or stepped ceiling, cut once (W1.424)

**Purpose:** how the BIM model will hold a ceiling that is not flat all over, so that walls, slopes, cheeks and steps can be measured. **Built: the cut and its edges** (step 1) **and a height on each side of each edge** (step 2). Nothing gives an
area and nothing calls it, so no number of any list can change. Step 3 is designed, not built.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [bim model](bim-model.md) → [inside the building](bim-model-inside.md) → **this page**. Code: `bim/bimmodel/ceiling_cut.py`, `ceiling_heights.py`.
> Why it is so: [ADR 0202](../../decisions/0202-a-ceiling-is-the-rooms-outline-cut-once-by-lines.md).

The ceiling is the room's own outline, cut once by the lines drawn on it. So its pieces cover the room with no gap and no overlap, and two pieces side by side share one edge.

```mermaid
flowchart LR
    room["a room held:<br/>its outline, each side<br/>naming its wall"] --> cut
    lines["lines on its ceiling,<br/>by id: where a slope starts,<br/>a ridge, a dormer's sides"] --> cut["cut_ceiling:<br/>1. place each line's ends<br/>2. cut the outline, once<br/>3. check"]
    cut -- "a line does not fit" --> no["Refused: rule, hint"]
    cut --> held["pieces and edges;<br/>the moves, told"]
    held --> h["step 2: a height on<br/>each side of each edge,<br/>or a question"] -.-> q["step 3, not built:<br/>the measuring<br/>only adds up"]
```

## What a cut holds

```mermaid
erDiagram
    CEILING_CUT ||--|{ PIECE : "is made of"
    CEILING_CUT ||--|{ CEILING_EDGE : "holds each once"
    PIECE ||--|{ CEILING_EDGE : "goes round, by edge id and direction"
    CEILING_CUT ||--o{ MOVED : "tells"
    CEILING_EDGE {
        string id "E1, E2 ..."
        points start_end "on plan"
        string left "the piece on its left"
        string right "the piece on its right, or none"
        Edge wall "what the room's outline names there, when no piece is on its right"
        string line "the line it lies on, or none on the outline"
    }
    MOVED {
        string line "its id, and which end"
        float by "metres"
        point to "where it is now"
    }
```

- **An edge is held once and has two sides:** a piece and a piece, or a piece and what the room's outline names there. A piece keeps no corners of its own, only its edges by id. So two sides of one edge cannot hold different points.
- **A line drawn twice**, or drawn along a wall, cuts nothing new. It is named in `idle`, never dropped in silence.

## Where a line's end goes

This is the only place where nearness decides anything. An end is moved 50 mm at most.

```mermaid
flowchart TD
    e["a line's end"] --> c{"a corner of<br/>the outline near?"}
    c -- yes --> cc["on that corner"]
    c -- no --> w{"the outline near?"}
    w -- yes --> ww["on it, straight across; or where<br/>another end was put before, if near"]
    w -- no --> o{"in the room?"}
    o -- no --> r1["Refused: line-outside"]
    o -- yes --> n{"another line's end,<br/>or another line, near?"}
    n -- no --> r2["Refused: line-loose"]
    n -- yes --> j["the ends go to one place: where two<br/>other lines cross, else on the nearest<br/>other line, else where the first was drawn"]
    cc --> p{"a place nearer than 0.1 m<br/>to a side it is not on?"}
    ww --> p
    j --> p
    p -- yes --> r3["Refused: places-close"]
    p -- no --> ok["cut"]
```

- An end on another line waits until both ends of that line are placed. Lines that wait for each other in a ring are refused (`line-loose`).
- **One sheet, one cut.** The lines are placed in an order of their own, by where they lie, each from its lower left end. So neither the order they come in nor which end is called the start changes anything.
- **Points are exact fractions.** What comes in is put on a grid of 0.001 mm; after that nothing is rounded until the cut is given out. So an end put on a slanting wall is on it, not beside it.
- **A line that passes a corner of the outline, or the joint of two walls, within 1 mm goes through it.** A slanting wall held in two pieces is never quite straight, and a line along it would cut a sliver or leave the room by a hair.
- The cutting is `bim/bimmodel/regions.py`'s own, the same that finds the rooms between walls, called as it is.

## Rules and tolerances

| Id | Rule | Tolerance | Must refuse |
|---|---|---|---|
| `bad-geometry` | every line has an id of its own, finite ends, and a length once its ends are placed; every loop of the outline has 3 corners or more, and an area, and the outline touches and crosses itself nowhere | - | one id twice; a line 20 mm long; a column that shares a side with a wall |
| `line-outside` | an end lies in the room or on its outline, and no line runs out of the room between its ends | 50 mm | a dormer drawn 0.1 m past the low wall; a line across the notch of an L |
| `line-loose` | an end stands on the outline, on another line or at its end | 50 mm | a dormer 80 mm short of the wall |
| `line-chain` | not many slanted lines in a row, each ending on the one before: the exact points double in length with each | about five | twelve in a row |
| `line-divides` | every stretch of a line has two different pieces beside it, unless the line cuts nothing at all | - | a line from the wall to a ring of lines standing free |
| `places-close` | where lines or walls meet, and where a line runs past a corner, the place is on a side or this far from it. Judged inside the room and along its walls, never through one; the room's own corners are not judged against its own walls or each other | 0.1 m | two ends 20 mm and 60 mm from one corner; a dormer drawn as a closed ring 80 mm off the low wall; a strip 80 mm wide |

- **A line straight over a free-standing column** leaves the room there, so it is refused (`line-outside`): give it as two lines, one each side.
- **A line that lies along a wall cuts nothing**, so where it ends is not judged.

**Between 50 mm and 0.1 m nothing is moved and nothing is cut**, so a drawing a little too far off is asked about, not measured as if the gap were real. A slope or a boxed step 0.1 m wide or more is cut as drawn.

<a id="heights"></a>
## Step 2: a height for each piece (built, nothing calls it)

`heights_of` in `bim/bimmodel/ceiling_heights.py`. What is printed or read goes in by id; what cannot be worked out waits.

```mermaid
flowchart TD
    w["words by id: a piece is level,<br/>sloping or open above;<br/>a line is a fold or upright"] --> s
    n["heights and pitches,<br/>each with its basis"] --> s["each piece one flat plane:<br/>from its own numbers, then<br/>over a fold from its neighbour"]
    s --> t{"each print taken out in turn,<br/>wherever it is used: do<br/>the others say it too?"}
    t -- "yes, within 25 mm" --> ok["checked"]
    t -- "they say another" --> ask["every piece that rests on<br/>one of them waits, asked"]
    t -- "they say nothing" --> not["kept, told as<br/>'not checked'"]
```

- **A height crosses a line only where the line is said to be a fold.** At an upright line (a cheek, a step) nothing crosses. At a line nobody spoke of nothing crosses, and it is named in `asked`. Were fold the default, a boxed part with no height
  would take that of the flat beside it and be called sure.
- **A plane** is known from: one height, if level; for a slope, a pitch, which side is its foot or its top, and one height; or heights at three places not in one line, 0.3 m apart or more. The place of a line is measured; a height or a pitch
  never is (a `scaled` one is refused).
- **Not known stays not known:** the piece waits with its question, and so do its sides of the edges. The others keep their numbers. Never nought.
- **Each number names its print:** one text in one place of a sheet. A print never confirms itself, however many places it is used in: one "45" said of two slopes is one number, and both may be wrong. The same text in two places is two prints. A sum
  (3.1 + 0.6) names both of its prints. Where a print is spoken against, everything that rests on it waits.
- **Sure before assumed:** an assumed number is used only where the sure ones say nothing, and does not speak against them.
- **An end moved over 10 mm** makes the heights worked out over that line, and a slope's height at either end of it, `assumed`.
- **A dormer's flat ceiling meets the slope at its back:** a fold, so its height is known without being printed, and is checked where it is. Its two sides are upright.
- **"Not checked"** is told of each piece whose height rests on a number that no other says. A number's own error grows with the distance from where it is printed: three heights 0.3 m apart say little 3 m away (P1183).
- **Open above:** a part of a hall with no ceiling. Its height is the floor level of the storey above, less its own: [how we measure](measuring.md#hall-open-above). No fold touches it.
- **Out:** for each edge the height on each side, at both ends. No area.

**On real rooms it missed its mark** ([the look](../results/heights.md)): one wrong pitch for a slope and one height in a wrong place were called sure (P1184, P1185), and two rooms were refused for one line each (P1186).

| Id | Rule | Tolerance | What happens |
|---|---|---|---|
| `ceiling-word` | words and numbers name pieces, edges and lines of this cut, once each; a number printed or read names its print, and one print is one number; a slope has a foot or a top where it has a pitch, and lies all on one side of it; a level piece has neither | 10 mm | refused |
| `height-basis` | a height or a pitch is not `scaled`; one with no number, or assumed, has its question | - | refused |
| `slope-pitch` | 5 to 75 degrees, as [on a roof](bim-model-roof.md#roof-checks) | - | refused when offered; asked when worked out |
| numbers agree | a number against what the others say, and against its own piece as it comes out: one height along a side that a pitch says rises is asked; the two sides of a fold; no place below the floor; a slope's foot is its lowest side, its top its highest | 25 mm | every piece that rests on one of them is asked |

<a id="is-a-line-missing"></a>
## Is a line missing? (designed, not built)

The pieces always add up to the room, so that sum shows nothing. A missing line must be noticed by what else the sheets say. A piece is one flat plane, so two heights and a fall fix it, and every further height on it must fit: where one does not, a
line is missing or a height is wrong, and the piece is asked about. That works only where more is printed than needed. So three more signs are looked at, and each gives a question, never a line. (1) A section through the room bends once at each edge
it crosses: more bends than edges is a missing line. (2) A room whose sheet says "sloping or stepped" and that has no line, or level pieces of one height only. (3) A line the finder offered on that ceiling that was neither used nor said to be
something else. A piece with none of these to check it is "not checked", and the list says how many are: a line on no sheet cannot be found by any of them.

## Next steps, designed, not built

- **Step 3, measuring:** pieces for the ceiling, edges on a wall for the wall, upright edges for cheeks and steps. It adds up what is there; it has no "nearest", no nought and no default. An opening that rises above its edge needs a question,
  whichever is added first.
- **Reading such lines off a sheet:** nothing does yet (P1063).

## Tests

`tests/test_bim_ceiling_cut.py`, drawn by code, invented sizes: the plan shapes of 28 cases a fresh check wrote for the first design, given as lines; each rule broken on purpose; each limit just inside and just outside; and random rooms with
random lines, where the pieces must add up to the room, none may overlap, and every edge must have two sides. The random ones measure with code of their own, not with the cut's.

`tests/test_bim_ceiling_heights.py`: the same 28 cases with heights, every edge against a sum by hand; one slope given three ways; every print taken out in turn, and read wrong in turn (30 mm, 5 degrees) wherever it is used, there and in random rooms.

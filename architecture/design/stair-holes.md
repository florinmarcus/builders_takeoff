# The hole beside the steps (W1.420)

**Status: built and tested on drawn cases (30 Dec 2026); the cut run on 15 real upper floors, no AI yet: the open wells were found, and 68 of 85 pieces were plain floor, which "What is no edge" below is for.** Where a run hands no `holes.json` over, the list is as before. This page stands on [a stair drawn in a room](quantities.md) (W1.372, W1.393), which takes the steps themselves off.

**Purpose:** on an upper floor, find the open piece beside or between the flights, or a void with no stair, and take it off the floor it is counted in today: once, assumed and asked.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. Why: [ADR 0199](../../decisions/0199-the-hole-beside-the-steps-is-a-hole-of-its-own.md). What a hole takes off: [how we measure](measuring.md#holes).

## The rule

**The whole piece inside the closed edge has no floor on that storey, steps and hole together.** The edge is a rail, a wall or the side of the stair. The steps are one hole (W1.393), the open piece beside them another. They share no floor, so nothing is taken twice.

| Piece | On this storey |
|---|---|
| the drawn steps | no floor; W1.393's hole |
| open to the room below, inside the same edge | no floor; **this page's hole** |
| the landing where you step off | floor |
| a lift's shaft, or a platform lift | we cannot tell from the plan: floor stays, asked |
| under a loft hatch or a roof light | floor: the opening is overhead |

## The flow

```mermaid
flowchart TD
    st["the stairs of this plan<br/>(stairs.json)"] --> cut
    rm["the rooms of this plan<br/>(answers.json)"] --> low{"the lowest<br/>floor read?"}
    low -- yes --> none["the step does not run:<br/>nothing changes"]
    low -- no --> cause{"in this room: a found stair,<br/>a crossed box, or the word void?"}
    cause -- no --> none
    cause -- yes --> much{"over 2,000 straight<br/>stretches drawn in it?"}
    much -- "yes: the step says so, and the<br/>list asks as if it had not run" --> none
    much -- no --> cut["code cuts the room along its rails,<br/>its stairs and its crossed boxes:<br/>closed pieces H1, H2 ..."]
    cut --> seed{"beside a stair, or crossed,<br/>or the word void in it?"}
    seed -- no --> none
    seed -- yes --> way{"a door opens into it, or<br/>the room's name stands in it?"}
    way -- yes --> none
    way -- no --> look[/"two blind looks, by id: open to below, floor,<br/>lift or platform, overhead, stair, cannot tell"/]
    look --> code{"code: what<br/>the looks give"}
    code -- "both: floor, overhead or stair,<br/>no whole cross and no word" --> none
    code -- "both: open, no sign<br/>against it" --> gate{"validator:<br/>add_hole"}
    code -- "anything else" --> ask["the floor stays;<br/>one question a piece, with its m2"]
    gate -- "refused" --> ask
    gate -- "held" --> hole["a hole of its own, ASSUMED;<br/>one question a piece, with its m2"]
```

Principles 1, 2, 3 and 4: the hole goes in through `add_hole`, the area is read from the BIM model, the AI gives a word by id and no size, and every number here is assumed and asked.

## 1. The pieces (code)

- **The lines.** Those drawn in the room, joined and cleaned as [the stairs' step](bim-reader-job.md#stairs) does it (`stair_lines.offered`: dashes joined, curves whole, hatches and wall fillings out). Not those inside a stair's outline, nor the two diagonals of a crossed box, nor a line within 20 mm of a longer one all its way, nor a door's leaf and swing.
- **The cut.** The room's outline, the stair's outline and those lines cut the room into pieces, by the code that finds rooms (`regions.py`). A line that ends in the open divides nothing, so **a rail with an open end closes no piece**. Two ends up to 150 mm apart are joined: a post stands there.
- **What is no edge** (`_edges_only`), as the known wells and the plain floor beside them show: every well is closed by whole lines, mostly double, that stop at a wall, a post or the stair.
  - **A dashed line**: it is over the floor or under it (a roof light, a dormer, a height line). Only the dashed sides of a crossed box stay, as that box is offered itself.
  - **A line that runs on through a wall of the room**, 150 mm or more on either side of the wall's face (`THROUGH_M`), whole or not: the grid, a height, a ceiling. A rail in line with a wall's face is not such a line.
- **Only a room with a cause is cut**: a found stair in it or along it, a crossed box, or the word void within 1 m of it. The others gave no piece before either, and cost up to four minutes a floor.
- **A plain limit.** A room with over 2,000 straight stretches is not cut (`MOST_LINES`): one of 2,100 took 13 seconds, one of 4,200 a minute. The step prints which room. The stair's question then says that an open space beside the steps is not in it, and the void's stands, as in rows 9 and 10 below: nothing is lost without a word.
- **The rail itself.** A strip under 150 mm wide between the piece and the stair, or along the piece's edge, goes with the piece: its floor ends at the room side of the rail. That is where W1.393's rule ends too.
- **Offered,** if it is 0.25 m2 or more and not narrower than a rail's strip, and one of these holds: it runs along a found stair for 0.3 m or more, a crossed box fills it, or the word void stands in it. **And every piece of 0.1 m2 or more that touches one beside the stair or with the word in it,** across one line, and so on from piece to piece: a dimension line drawn over a hole cuts it in two. Not across a thin strip, which is the rail (a hair under 20 mm is one line drawn twice, and no rail), and not from a crossed box, which is all there is of it.
- **Not offered,** as code knows it is floor: the place 0.3 m inside a door of the room is in it, or the room's own name is printed in it.
- **Put together again,** after the looks: pieces that touch and end alike are one place, with the rail's strips, and with the scraps that have more of their edge on it than on other floor. One place is one hole and one question.
- **One plain outline** (`bim/bimmodel/outlines.py`; **half done**: the mend for F-007 1st, not run on it yet). The pieces are joined on corners that are one place within 1 mm. Where the outline comes back to itself within 5 mm it is parted there: a spur, out and back at a post, leaves nothing; two places that meet in a point are two. An open piece never goes without a word: if no outline closes round the pieces, each stands alone.
- **A crossed box** comes from [one finder](#boxes), shared with W1.419 (roof lights), which asks its own question.
- **A stair that starts on this floor ends at its break line** ([W1.416](bim-reader-job.md#up-to-the-break-line)), here as on the list, so what is past the line is cut into pieces like any other floor. A store there has its door or its name, and is not offered; else the two looks say.
- **Where the drawing does not tell that line, the outline may be too long** and lie over part of the hole. The hole is then the rest of the piece, up to that outline: nothing is taken twice, and no strip is left between.

<a id="boxes"></a>
### The one finder of boxes (built, `boxes.py`)

It gives each box's four corners, and how its sides and its cross are drawn: whole, dashed or not at all. **Never what it is.** The caller gives the least size and the scale.

```mermaid
flowchart TD
    ink["the drawn lines"] --> one["the pieces that lie on one line,<br/>breaks of up to 0.5 m between them"]
    one --> gap{"the same gap three times or more<br/>along it, 7 mm on paper at the most,<br/>no wider than its dashes are long?"}
    gap -- "yes: this line is dashed so" --> run["the line, its own gaps bridged;<br/>any other break stays open"]
    gap -- "too few to say: as another<br/>line of the sheet is dashed" --> run
    run --> pair{"two lines that cross?"}
    pair -- yes --> four{"outwards from the crossing: four lines<br/>that fit one box with those diagonals;<br/>75% of each side and 60% of<br/>each diagonal drawn?"}
    four -- yes --> crossed["a crossed box"]
    four -- no --> long{"two whole lines, as long as each<br/>other, that cross at their middles?"}
    long -- yes --> alone["a cross with no sides"]
    run --> end4{"four lines, each ending<br/>where the next one does?"}
    end4 -- yes --> plain["a plain box"]
```

- **How wide a gap is, the line says itself.** No number is picked: 150 mm for every sheet missed one known house, and a wider one for all lost a cross on another. A short side holds one or two gaps only, so it takes a gap that a longer line of the sheet shows three times. Gaps are alike within 10 mm or a tenth.
- **The short chords of a curve are no ink of a straight line**: a round thing that touches a side would fill a part of a gap, and the gaps would no longer be alike.
- **Marks beside a side, on a slant.** By chance the marks of a plant lie on one line with a part of a side, and that row takes the side's dashes. So a row that bends by over 2 mm also gives the two straight lines most of it is on, and a line goes on past its row's end for as long as its own dashes do. Marks in line with a side, past its corner, still make a plain box of it too long, and it is lost; a crossed one is not.
- **Two boxes nearer to each other than a gap** stay two, as the space between them is not that gap. Where it is, by chance, the same, they are read as one line, and a plain box may be lost; a crossed one is not. Of plain boxes with three sides in common the smallest stays.
- **Dashed** says that a line has more than two and a half stretches on average: a whole line with a tag on it has two.
- **The sides of a crossed box** may be longer lines of the plan: a wall's face, the side of the next box. A plain box's sides must stop at its corners.
- **What it costs:** 20 to 25 seconds on a made-up sheet of 58,000 lines; the most of it goes into joining pieces that lie on one line, the rest into trying pairs of long lines as diagonals.
- **A void's own sign stays as it was**: two whole lines, over 1 m2 (`second_space.crosses`). With dashed crosses in it, every roof light would be asked about as a void.
- **Not found:** corners that are not square; an oval; a dashed cross with no sides; a dashed box on a sheet where no line shows its gap three times. Each side is 0.25 m or more.

## 2. The words (the AI)

Two fresh sessions, neither sees the other. Each gets the plan as printed and the same with every piece in a colour and its id. One word an id:

| Word | Means |
|---|---|
| open to below | you would fall: no floor there |
| floor | you can stand there on this storey |
| lift or platform | a lift's shaft, or a platform lift |
| overhead | something above it: a loft hatch, a roof light |
| stair | steps or a landing of the stair |
| cannot tell | a good answer |

**The printed word helps and never decides alone.** It gets a piece offered, and it keeps the void's question alive when both looks say floor.

**What it costs:** two looks for each room that has a piece offered. The step prints how many pieces and how many looks.

## 3. Where the metres go

Every way out of the code, in one table. "Piece" is one place; its question always gives its m2.

**One kind of question, `hole_beside`, whether the piece is taken off or not:** "is it open to the room below, so that there is no floor to lay?" Its words say what we did. So one place keeps one name and one answer, also when the two readings do not agree on it. `hole_stuck` is the same question where the piece cannot be held.

| | What is found | Comes off | Question | Its answers |
|---|---|---|---|---|
| 1 | both looks: open; no sign against | the piece | `hole_beside`, taken off | "Yes, it is open": settled. "No, there is floor": **the piece goes back**, settled. "A lift": stays off, named, settled |
| 2 | both open, and a word or number for a lift printed in it | nothing | `hole_beside`, not taken off | "No floor there": **the piece comes off**, settled. "Yes, floor": settled |
| 3 | both open, and it is three quarters of the room or more | nothing | `hole_beside`, not taken off | the same |
| 4 | both open, the validator refuses the hole | nothing | `hole_stuck`, and why | "Yes, floor": settled. "No floor there": written down, the line stays a question |
| 5 | the looks differ, or one cannot tell | nothing | `hole_beside`, not taken off | as 2 |
| 6 | both: lift or platform | nothing | `hole_beside`, not taken off | as 2 |
| 6a | both open, a lift there and no word for it: code cannot know | the piece | `hole_beside`, taken off, which adds: "If a lift stands here, there is no floor either way: say lift" | as 1, and "A lift": off, named a lift, settled |
| 7 | both: floor, overhead or stair; no whole cross and no word | nothing | none: **the list is as before** | - |
| 8 | the same, but a whole cross or the word void is in it | nothing | the void's question, as today | as today |
| 9 | a whole cross or the word, and no closed piece round it | nothing | the void's question, as today | as today |
| 10 | a rail beside a stair that closes nothing | nothing | none of its own; the stair's question says that an open space beside the steps is not in it | as W1.393 |
| 11 | the stair is not sure, the piece is | the piece alone | its own, beside the stair's | as 1 |
| 12 | the piece shares 0.01 m2 or more with a hole held already | nothing | `hole_stuck`, and why | as 4 |
| 12a | the same, but the hole was read by eye and covers 90% of the piece | nothing more: it is off already | none | - |
| 13 | a door opens into the piece, or the room's name (not "void") stands in it: not offered | nothing | none; with a whole cross or the word in it, the void's question, as today | as today |
| 14 | a look failed or gave an id we did not offer | nothing | the run stops and says which | - |

- **One piece, one question, one thing taken off or put back** ([ADR 0183](../../decisions/0183-an-answer-that-takes-something-off-takes-off-one-thing.md)). The steps keep their own question: how large the steps are and whether there is a hole are two causes.
- In rows 1 to 6, 11 and 12 the void's own question about that piece goes, and so do the words "is not in it" in the stair's question: the same doubt is not asked twice. Every other doubt of the room stays.
- **Small holes.** One of 1 m2 or less, away from the room's sides, stays in the floor ([the standard](measuring.md#holes)). Steps and piece that touch are **one opening and judged by their size together**: 0.6 m2 beside a 3 m2 stair comes off. Two stairs that touch, with no such piece, are judged as before.
- **The ceiling below** is not opened here. The room below gets the question it has for a stair (`Held.open_up`); W1.404 takes the ceiling off, by the hole's id.

## 4. Handed on

`holes.json`, one for each reading of each storey, named in HOUSE.json as `"holes"`. Left out: the list is byte for byte as before.

| Field | What |
|---|---|
| `id`, `outline`, `m2` | the place: the ids of its pieces, `H2+H3`; metres, y up |
| `room`, `why` | the space it stands in; stair, cross or word |
| `said` | the two words |
| `off`, `against` | it comes off, or the reason it is only asked about |
| `beside` | it runs along a stair, or it is a void by itself |

## Tests

Drawn cases, invented sizes, each red first: beside a straight flight; between the flights of a U; round a landing; each with the word and without; a lift; a loft hatch; a rail with an open end; a piece under 1 m2 beside a stair; a void with no stair; a dashed cross; a stair's outline that is too long and covers part of the hole. The pieces and the looks: `tests/test_stair_holes.py`. The boxes: `tests/test_boxes.py`. The step, whole: `tests/test_holes_step.py`. The rows of the table: `tests/test_joblist_stair_holes.py`.

## Known limits

- A hole that no line closes is not found. With a cross or the word it is asked about, as today.
- A hole whose only edge is dashed, or runs on through a wall, is not found (P1142). No known well has one.
- A whole single line that stops at the walls, as a printed size's does, still cuts plain floor into pieces beside the stair, and so does a dashed curve: the two looks must sort it out (P1141).
- A dashed crossed box with no stair and no word is offered, though it is a roof light on every known floor (P1143).
- A stair the stairs' step does not find, with no cross and no word: silent about the hole, as today.
- Two pieces that touch, one open and one floor by the looks, are cut at the line between them, wherever that line is.
- A half landing between two runs that neither outline holds stays floor (P722).

## Code map

| File | What |
|---|---|
| `bim/reader/job/stair_holes.py` | the pieces (`pieces`); what the looks give (`settle`) |
| `bim/reader/job/boxes.py` | the one finder of boxes |
| `bim/bimmodel/outlines.py` | an outline that touches itself, made plain (`simple`) |
| `proto/w1232/holes.py`, `prompts/holes.v1.md` | the step: find, ask, measure |
| `bim/joblist/stair_holes.py`, `held.py` (`_pieces`) | the holes and their questions |
| `answers.py` (`_opened`, `_piece_names`) | an answer puts one piece back or takes it off, in both readings |
| `lines.py` (`_opening`), `nrm.py` (`_stays`) | steps and piece judged as one opening |

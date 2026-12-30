# The hole beside the steps (W1.420)

**Status: designed, and the manager said go (30 Dec 2026). Built: [the finder of boxes](#boxes) alone; no step calls it.** This page stands on [a stair drawn in a room](quantities.md) (W1.372, W1.393), which takes the steps themselves off.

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
    low -- no --> cut["code cuts each room along its rails,<br/>its stairs and its crossed boxes:<br/>closed pieces H1, H2 ..."]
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
    gate -- "held" --> hole["a hole, ASSUMED;<br/>one question a piece, with its m2"]
```

Principles 1, 2, 3 and 4: the hole goes in through `add_hole`, the area is read from the BIM model, the AI gives a word by id and no size, and every number here is assumed and asked.

## 1. The pieces (code)

- **The lines.** Those drawn in the room, joined and cleaned as [the stairs' step](bim-reader-job.md#stairs) does it (`stair_lines.offered`: dashes joined, curves whole, hatches and wall fillings out). Not those inside a stair's outline, nor the two diagonals of a crossed box.
- **The cut.** The room's outline, the stair's outline and those lines cut the room into pieces, by the code that finds rooms (`regions.py`). A line that ends in the open divides nothing, so **a rail with an open end closes no piece**. Two ends up to 150 mm apart are joined: a post stands there.
- **The rail itself.** A strip under 150 mm wide between the piece and the stair, or along the piece's edge, goes with the piece: its floor ends at the room side of the rail. That is where W1.393's rule ends too.
- **Offered,** if it is 0.25 m2 or more and one of these holds: it runs along a found stair for 0.3 m or more, a crossed box fills it, or the word void stands in it.
- **Not offered,** as code knows it is floor: a door's swing opens into it, or the room's own name is printed in it.
- **A crossed box** comes from [one finder](#boxes), shared with W1.419 (roof lights), which asks its own question.
- **The stair's outline may be too long** (it runs on past the break line, W1.416 mends that) and lie over part of the hole. The hole is then the rest of the piece, up to that outline: nothing is taken twice, and no strip is left between.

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

**The printed word helps and never decides alone.** It gets a piece offered, and it keeps the question alive when both looks say floor.

## 3. Where the metres go

Every way out of the code, in one table. "Piece" is one piece; its question always gives its m2.

| | What is found | Comes off | Question | Its answers |
|---|---|---|---|---|
| 1 | both looks: open; no sign against | the piece | `hole_off` | "Yes, it is open": settled. "No, there is floor": **the piece goes back**, settled. "A lift": stays off, named, settled |
| 2 | both open, and a word or number for a lift printed in it | nothing | `hole_in` | "No floor there": **the piece comes off**, settled. "Yes, floor": settled |
| 3 | both open, and it is three quarters of the room or more | nothing | `hole_in` | the same |
| 4 | both open, the validator refuses the hole | nothing | `hole_in`, and why | "Yes, floor": settled. "No floor there": written down, the line stays a question |
| 5 | the looks differ, or one cannot tell | nothing | `hole_in` | as 2 |
| 6 | both: lift or platform | nothing | `hole_in` | as 2 |
| 6a | both open, a lift there and no word for it: code cannot know | the piece | `hole_off`, which adds: "If a lift stands here, there is no floor either way: say lift" | as 1, and "A lift": off, named a lift, settled |
| 7 | both: floor, overhead or stair; no whole cross and no word | nothing | none: **the list is as before** | - |
| 8 | the same, but a whole cross or the word void is in it | nothing | the void's question, as today | as today |
| 9 | a whole cross or the word, and no closed piece round it | nothing | the void's question, as today | as today |
| 10 | a rail beside a stair that closes nothing | nothing | none of its own; the stair's question says that an open space beside the steps is not in it | as W1.393 |
| 11 | the stair is not sure, the piece is | the piece alone | its own, beside the stair's | as 1 |
| 12 | the piece shares 0.01 m2 or more with a hole held already | nothing | `hole_in`, and why | as 4 |
| 13 | a door opens into the piece, or the room's name (not "void") stands in it: not offered | nothing | none; with a whole cross or the word in it, the void's question, as today | as today |
| 14 | a look failed or gave an id we did not offer | nothing | the run stops and says which | - |

- **One piece, one question, one thing taken off or put back** ([ADR 0183](../../decisions/0183-an-answer-that-takes-something-off-takes-off-one-thing.md)). The steps keep their own question: how large the steps are and whether there is a hole are two causes.
- In rows 1 to 6, 11 and 12 the void's own question about that piece goes, and so do the words "is not in it" in the stair's question: the same doubt is not asked twice. Every other doubt of the room stays.
- **Small holes.** One of 1 m2 or less, away from the room's sides, stays in the floor ([the standard](measuring.md#holes)). Steps and piece that touch are **one opening and judged by their size together**: 0.6 m2 beside a 3 m2 stair comes off.
- **The ceiling below** is not opened here. The room below gets the question it has for a stair (`Held.open_up`); W1.404 takes the ceiling off, by the hole's id.

## 4. Handed on

`holes.json`, one for each reading of each storey, named in HOUSE.json as `"holes"`. Left out: the list is byte for byte as before.

| Field | What |
|---|---|
| `id`, `outline`, `m2` | the piece, metres, y up |
| `room`, `why` | the space it stands in; stair, cross or word |
| `said` | the two words |
| `against` | the sign against it: a lift's word, most of the room |

## Tests

Drawn cases, invented sizes, each red first: beside a straight flight; between the flights of a U; round a landing; each with the word and without; a lift; a loft hatch; a rail with an open end; a piece under 1 m2 beside a stair; a void with no stair; a dashed cross; a stair's outline that is too long and covers part of the hole. The boxes: `tests/test_boxes.py`. And one for each row of the table above.

## Known limits

- A hole that no line closes is not found. With a cross or the word it is asked about, as today.
- A dashed edge that shows the wall of the floor below looks like an edge here: the two looks must sort it out.
- A stair the stairs' step does not find, with no cross and no word: silent about the hole, as today.
- A half landing between two runs that neither outline holds stays floor (P722).

## Code map (to be built, but for the boxes)

| File | What |
|---|---|
| `bim/reader/job/stair_holes.py` | the pieces; what the looks give |
| `bim/reader/job/boxes.py` | the one finder of boxes: **built** |
| `proto/w1232/holes.py`, `prompts/holes.v1.md` | the step: find, ask, measure |
| `bim/joblist/stair_holes.py`, `held.py` | the holes and their questions |

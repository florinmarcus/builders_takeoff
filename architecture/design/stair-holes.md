# The hole beside the steps (W1.420)

**Status: designed, no code yet.** The manager has not read it. It stands on [a stair drawn in a room](quantities.md) (W1.372, W1.393), which takes the steps themselves off.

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
    code -- "both: floor, overhead or stair,<br/>no cross and no word" --> none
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
- **A crossed box** comes from one finder, `second_space.boxes`: four drawn sides and two diagonals, whole or dashed, also where a tag breaks a diagonal. It says where a box is and never what it is. W1.419 (roof lights) uses the same finder and asks its own question.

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
| 1 | both looks: open; no sign against | the piece | `hole_off` | "Yes, it is open": settled. "No, there is floor": **the piece goes back**, settled |
| 2 | both open, and a word or number for a lift printed in it | nothing | `hole_in` | "No floor there": **the piece comes off**, settled. "Yes, floor": settled |
| 3 | both open, and it is three quarters of the room or more | nothing | `hole_in` | the same |
| 4 | both open, the validator refuses the hole | nothing | `hole_in`, and why | "Yes, floor": settled. "No floor there": written down, the line stays a question |
| 5 | the looks differ, or one cannot tell | nothing | `hole_in` | as 2 |
| 6 | both: lift or platform | nothing | `hole_in` | as 2 |
| 7 | both: floor, overhead or stair; no cross and no word | nothing | none: **the list is as before** | - |
| 8 | the same, but a cross or the word void is in it | nothing | the void's question, as today | as today |
| 9 | a cross or the word, and no closed piece round it | nothing | the void's question, as today | as today |
| 10 | a rail beside a stair that closes nothing | nothing | none of its own; the stair's question says that an open space beside the steps is not in it | as W1.393 |
| 11 | the stair is not sure, the piece is | the piece alone | its own, beside the stair's | as 1 |
| 12 | the piece shares 0.01 m2 or more with a hole held already | nothing | `hole_in`, and why | as 4 |
| 13 | a door opens into the piece, or the room's name (not "void") stands in it: not offered | nothing | none; with a cross or the word in it, the void's question, as today | as today |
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

Drawn cases, invented sizes, each red first: beside a straight flight; between the flights of a U; round a landing; each with the word and without; a lift; a loft hatch; a rail with an open end; a piece under 1 m2 beside a stair; a void with no stair; a dashed cross. And one for each row of the table above.

## Known limits

- A hole that no line closes is not found. With a cross or the word it is asked about, as today.
- A dashed edge that shows the wall of the floor below looks like an edge here: the two looks must sort it out.
- A stair the stairs' step does not find, with no cross and no word: silent about the hole, as today.
- A half landing between two runs that neither outline holds stays floor (P722).

## Code map (to be built)

| File | What |
|---|---|
| `bim/reader/job/stair_holes.py` | the pieces; what the looks give |
| `bim/reader/job/second_space.py` | `boxes`: the one finder of crossed boxes |
| `proto/w1232/holes.py`, `prompts/holes.v1.md` | the step: find, ask, measure |
| `bim/joblist/stair_holes.py`, `held.py` | the holes and their questions |

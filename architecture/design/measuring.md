# How we measure (W1.311)

**Purpose:** one page that says what we measure, where it starts and stops, what comes off, and which section of NRM 2 it stands on. The pages it links to stay the source of each rule.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. `bim/joblist/lines.py` and
> `bim/bimmodel/quantities.py` do the measuring; the rule on [holes](#holes) is in `bim/joblist/nrm.py`. The sections named here group the [draft take-off](draft.md).

```mermaid
flowchart TD
    d{"has the drawing<br/>a scale that holds?"} -- "no" --> no["not measured"]
    d -- "yes, also with a<br/>'do not scale' note" --> p{"is the size printed?"}
    p -- yes --> pr["the printed size"]
    p -- no --> me["measured off the lines"]
    pr --> net["net, as really fixed:<br/>from face to face, floor to<br/>where the thing stops"]
    me --> net
    net --> off["less the holes in it,<br/>by size and place"]
    off --> say{"did the drawing<br/>say it all?"}
    say -- yes --> line["a line"]
    say -- "no" --> q["a line with a question,<br/>or 'not measured'"]
```

**The one idea, from NRM 2 3.2.1:** work is measured net, as it is fixed in place. Waste and laps are not added to the quantity.

## What we measure

"NRM 2" is the 2nd edition, October 2021, by section number, in our own words. "Ours" means that NRM gives no such rule.

| What | Starts and stops | Comes off | NRM 2 | When the drawing does not say |
|---|---|---|---|---|
| Room | the space its walls close: [below](#when-a-room-is-a-room) | - | ours | a question |
| Floor | [wall face to wall face](quantities.md#what-each-line-is), as drawn | [the holes in it](#holes) | 3.2.1, 28 | a side in doubt: our outline, assumed, with a question; a printed area is said beside it |
| Ceiling | the same, where it is flat | [the holes in the floor above](#holes) | 3.2.1; 28 its finish, 20 its boards, 30 if hung | not known to be flat: a question; known to slope: its area is a question |
| Floor in a doorway | [the hole's width by the wall's thickness](#doorway), inside doors | - | 28 | a door of no known width: not in it, and said |
| Stair | not measured yet; its space is in no floor, and [its ceiling](#over-a-well) is counted where the well ends | - | 25: counted | none found on a storey: [a question where it can be](quantities.md#what-each-line-is) |
| Lift shaft | the lift is not measured. A shaft held as a hole comes off floor and ceiling | - | 40 the lift; 3.2.1, 28 the floor | a lift printed inside a room, no outline and no size: nothing comes off, and a question |
| Void | no floor; no ceiling in the room under it; [its own ceiling](#over-a-well) where the well ends | - | 3.2.1, 28 | a void printed in a room and not placed: a question |
| Hole in a floor | [its outline](bim-model-inside.md#a-hole-in-a-floor) | - | 3.2.1, 28: [by size and place](#holes) | nothing comes off, and a question |
| Skirting | the sides of the room along walls and boxings | doors and open ways; none on glass screens and open sides | 22 if timber, else 28 | a door of no known width: no line, the room is named |
| Inside wall, length | along its middle | nothing | 14, 20 | an open end: a question |
| Inside wall, area | the length, by the height [to where it really stops](#inside-walls) | two lines: nothing; and openings of known size | 14 masonry, 20 framed | the ceiling's height, assumed, with a question |
| Wall finish: room walls | the skirting's sides, floor to ceiling | the doors, and the windows [where they were read](quantities.md#windows) | 28; 29 paint | no height given, or a slope: no area, and said |
| Outside wall | length along the middle, and round the outside. Its outer face: from corner to corner of the outer face, from the ground line or the floor to the wall's read top, a gable left out by name ([W1.331](bim-model.md#the-outer-face-w1331)); not on the list yet | nothing | 14 if masonry | where it stops at the top: open (P350) |
| Door | counted, by leaf, size and fire rating; an outside door by its hole | - | 24 | the size as drawn, and said |
| Window | counted, by the size of its hole, [where they were read](quantities.md#windows) | - | 23 | a line of its own, by its tag or place, and asked; not read at all: "not measured" |

Every height is one that is printed on a sheet and read with its page ([wall areas](quantities.md#wall-areas)). None printed: no area.

<a id="holes"></a>
## Holes in floors and ceilings (W1.313)

One rule for a stair, a lift, a void and, in its own ceiling, a roof light (W1.419), from 3.2.1 and section 28 ([ADR 0137](../../decisions/0137-holes-in-floors-and-ceilings-by-nrm-2.md)):

```mermaid
flowchart TD
    w["a stair, a lift or a void"] --> k{"is its outline, or its<br/>printed size, known?"}
    k -- no --> d["nothing comes off; the line keeps<br/>its doubt and says why"]
    k -- yes --> e{"at a side<br/>of the room?"}
    e -- yes --> off["comes off, and the line says<br/>how much and by which section"]
    e -- no --> s{"over 1 m2?"}
    s -- yes --> off
    s -- no --> on["stays in, and the line says so"]
```

- **Our readings**, where the standard's words leave it open: a hole within 10 mm of a side of the room is at its edge (two walls that near each other meet, too); a hole that lies in two rooms
  is judged by its whole size, never by each room's share, and is at the edge of both.
- **Where an outline comes from:** a space the drawing closes and that has no floor, or a hole read by eye with two printed sizes. Never from the word "Lift" alone.
- **The ceiling under a space with no floor** comes off only where the sheet itself prints what the space is (void, lift, stair) inside its outline. The AI's label alone will not do: it calls
  a dead space between two walls a void too. With no word nothing comes off, and the question stays: [the whole rule](bim-model-inside.md#a-hole-in-a-floor).
- **A roof light** the BIM model holds goes by the same rule, on the plan of its own room. No reading offers one yet ([design](bim-reader-job.md#roof-lights-w1419-element-built-reader-designed)).
- **Where:** `nrm.HOLES`, handed to `lines.lines`. The BIM model and the plain quantities take every hole off and know no limit.

<a id="doorway"></a>
## The floor in a doorway (W1.319)

A room's floor stops at the wall faces, but its finish runs on into the doorway, so the strip counts (section 28). It was 2 to 16 m2 a house on six known houses.

```mermaid
flowchart LR
    d["an inside door"] --> w{"the width of<br/>its hole known?"}
    w -- yes --> s["width x the wall's<br/>thickness, as drawn"] --> l["one line a storey:<br/>'Floor in the doorways'"]
    w -- no --> n["not in it; the line says how many.<br/>Asked once, as a question on the door"]
```

- **A line of its own, in no room and no total**: which room's finish runs through is on no sheet we read. So the floor totals are still low by this line; add it.
- **What is in doubt on a door is in doubt on this line**, and it is asked at the door, never again here. The one question of its own: the two readings are still apart on
  the doors both have, once what the doors are asked about is left out ([how](quantities.md#two-readings)). That is a wall read thicker, or a hole read wider.
- It moves no question up the order: it goes with the door.
- Outside doors are not in it. A storey where no door has a width has no line; "not measured" says so.
- **Where:** `lines._doorways`.

<a id="over-a-well"></a>
## The ceiling over a stair or a void

The ceiling over a stair or a void is a ceiling. It is counted once, whole, on the storey where the well ends. A room below that is open to the floor above has no ceiling under the opening; the rest of its ceiling is counted.

The manager's rule of 30 Dec 2026 (W1.404). It uses the same sections as every ceiling: 3.2.1 and 28.

```mermaid
flowchart TD
    s["a stair or a void<br/>on this storey"] --> b{"is the storey below open there too,<br/>or a hole taken off its ceiling?<br/>(the lowest storey: yes)"}
    b -- no --> ask["a question: in no line"]
    b -- yes --> a{"is a storey read above?"}
    a -- no --> all["its ceiling is counted here, whole"]
    a -- "yes, and we cannot lay it over this one,<br/>or do not know which part of it is open" --> ask
    a -- yes --> part["counted here, less what is open above.<br/>That part is counted higher up"]
```

- **A void** is one only where the sheet prints it, as for [holes](#holes): a dead space the AI calls a void is asked about.
- **A stair** needs a stair read on the storey above, there or elsewhere. With none, we missed the place where it comes up: a question.
- **A stair on the top storey read, with nothing open below it,** may go on up to an attic, and the room below still has its ceiling in the list. Counted here too it would be there twice: a question.
- **Under 10% left over,** or under 0.25 m2, is two outlines drawn a little apart, and no ceiling. Our own number.
- **A lift or a shaft** has none, and none is asked for.
- **Proven on drawn cases only.** On five known houses six such spaces are left, in ten readings, and all six are asked about: no number moved.
- **A stair inside [a room of the list](quantities.md#walked-into)** is in that room's ceiling already, whole.
- **Where:** `held._wells`; tests in `tests/test_joblist_wells.py`.

## When a room is a room

This is ours: NRM measures floors, ceilings and finishes and does not say what a room is. How code finds one: [rooms](bim-model-inside.md#rooms-found-by-code-from-what-the-bim-model-holds).

| The space | What it is |
|---|---|
| closed by walls, one name in it; a door does not open it | a room |
| closed, no name | held, with a question: a cupboard, a shaft, or a name we did not read? |
| two names, and no wall between them | one room with both names, and a question |
| open to the outside through a gap wider than 10 mm, with no line that may close it | not held: listed as found, not closed |
| a stair or a void | no room of the list: no floor; [its ceiling](#over-a-well) once |
| a stair, a void or a lift with a room's name in it, or a door and floor beside its flight | [a room](quantities.md#walked-into), with a question: how much of it is open? |
| under 0.25 m2 | no room, only a question |

## Inside walls

A stud wall may stop at the ceiling, or run on past it to the joists or the floor above. So one wall has two heights, and each trade its own:

| | Goes up to | Why |
|---|---|---|
| studs and boards | where they are really fixed: the wall's own top | 3.2.1. Section 20 names no top for a partition; that it follows from 3.2.1 is our reading |
| plaster, paint, tiles | the finished ceiling, or the height given past a hung ceiling | section 28 |

- **The sheet does not say where the studs stop:** the ceiling's height, assumed, with one question a storey ([ADR 0128](../../decisions/0128-an-inside-wall-stops-at-the-ceiling-until-answered.md)).
  A height on one side only: that one, assumed, with a question of its own ([ADR 0164](../../decisions/0164-a-wall-with-one-known-side-takes-that-sides-height.md), proposed). A taller door printed in the wall: up to its head, assumed and asked ([ADR 0177](../../decisions/0177-a-printed-door-wins-over-an-assumed-wall-height.md), proposed). Between ceilings of two heights, or beside a slope: up to the highest flat one, assumed, "at least this high", and asked ([ADR 0188](../../decisions/0188-a-wall-between-two-heights-goes-up-to-the-highest-flat-ceiling.md), proposed).
- **Holes:** in a framed partition, one of 1 m2 or less stays in (section 20). A door stands at the wall's foot, so at the edge of the area: it always comes off (3.2.1, our reading).

<a id="do-not-scale"></a>
## "Do not scale" and "not to scale"

| On the sheet | What it means | What we do |
|---|---|---|
| "do not scale", beside a scale | the architect's note. The drawing is to scale | measure it like any other ([ADR 0134](../../decisions/0134-a-do-not-scale-note-does-not-stop-us-measuring.md)) |
| "not to scale", or no scale that anyone knows | a sketch: its lines have no length | [measure nothing on it](bim-reader-job.md#2-the-scale-of-every-drawing) |

On a drawing with a scale, the list goes by a printed size for a door; elsewhere it measures. A floor is our own outline wherever the room has one: [a printed area is a check and a note](bim-model-inside.md#a-print-larger-than-its-space). The scale must still [hold for its paper](bim-reader-job.md#page-scale).
The note makes no question and no doubt, in the list or in the review file (W1.334). A scale that nothing checked is another thing: it is said once for each sheet, on [the first page](draft.md#the-workbook).
Where nobody knows the scale, no list is made (`proto/w1272/house.py`).

## Where we differ from NRM 2

Listed, not settled. Not in order of size: only the doorway has been measured.

| | NRM 2 | We, today |
|---|---|---|
| Small holes in walls | one of 1 m2 or less inside the area stays in, for framed walls (20) and for wall finishes (28); for masonry the limit is half a square metre (14). One at the edge always comes off (3.2.1) | every hole and opening we know the size of comes off, however small (P248) |
| Windows in room walls | those over 1 m2 come off (28) | every one of known size comes off [where they were read](quantities.md#windows), however small (P248); where they were not, they all stay in, and the line says so |
| Openings of no known size | the rule is by size | stay in; the line says how many |
| Reveals round openings | the area the finish touches (28), so they count | not measured |
| Floor in a doorway | the area the finish touches (28), so it counts | [a line of its own](#doorway), in no room and in no total. Under an open way with no door: left out (P422) |
| Pair of doors | two doors, unless supplied as a set (24) | one, called a pair |
| Splitting inside walls | by what they are made of and their thickness; framed ones by steps of height too (14, 20) | by drawn thickness, in five bands |
| Narrow or high work | finishes up to 600 mm wide go by length; ceilings over 3.5 m are kept apart (28) | all by area, in one line |
| Pipe boxing in a corner | at the edge, so it comes off the floor whatever its size (3.2.1, our reading) | comes off only when the reading found it (P361) |
| Rounding | sizes to 10 mm, quantities to whole units (3.2.1) | two decimals |

NRM 1 differs again: it leaves doors in, both in inside walls and in wall finishes. The list says [how much came off](quantities.md#not-measured-nrm-and-the-takeoff-file).

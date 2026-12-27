# The list: quantities of a whole job, read from the BIM model (W1.272)

**Purpose:** what the first list holds, where each number comes from, and what it says when there is no number. Built and tested on small
drawn buildings; run once on one known house (F-007). It proves nothing about accuracy on a new job.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/joblist/`. The BIM model it reads:
> [bim-model.md](bim-model.md), [rooms and inside doors](bim-model-inside.md).

## Where it sits

This shows two saved readings of each storey becoming one list; every number passes through the BIM model, and nothing ends as a silent gap.

```mermaid
flowchart LR
    r1["reading 1, each storey<br/>walls, rooms, doors"] --> h["held.py: one BIM model<br/>through the validator"]
    r2["reading 2, each storey"] --> h2["held.py: a second<br/>BIM model, the same way"]
    h --> l["lines.py<br/>one line a quantity:<br/>basis, source, element ids"]
    h2 --> l2["lines.py"]
    l & l2 --> c["compare.py<br/>over 2% apart, or in one only:<br/>the line becomes a question"]
    n["needs.py<br/>what a house needs"] --> c2{"measured,<br/>or not?"}
    c --> c2
    c2 -- yes --> q["quantities + questions"]
    c2 -- no --> nm["not measured, and why"]
    m["nrm.py: a thin table"] -.-> q
```

## Principles it keeps

Principle 1: both storeys enter through `BimModel.add_*`; a refused element is a question. Principle 2: `lines.py` takes a `BimModel` and
nothing else. Principle 4: a line has a basis and a source, and a guess names its question. Principle 7: no line knows a standard; `nrm.py`
is a table beside the list.

## One BIM model for the house

`held.hold(storeys)` offers each storey's saved walls, doors and rooms again. Ids run on through the house: `W1 ...`, `R1 ...`, `O1 ...`.
A storey's level and height are not on a plan: they go in as **missing**, with one question. The validator allows this, so nothing in it
changed. A storey whose outside walls do not meet is left open, with a question: its rooms still count, its inside area does not exist.

What the reading knows and the BIM model has no place for goes in as a question on the element:

| The reading says | The BIM model holds |
|---|---|
| a space between two rooms has no wall | both outlines assumed: "where should the line be?" The area together is not in doubt |
| "lift", "stair" or "void" is printed inside a room | that outline assumed: is the hole to come off? |
| the house has two storeys or more, and none of a storey's spaces is a stair | its corridors assumed (all its rooms, when none is a corridor): the stair is in one of them |
| a text stands in a room with no name | "no name was read; the sheet prints ... there" |
| a door schedule tag stands at an opening in an outside wall | an outside door, its hole as the schedule prints it; its leaf not said |
| the sheet says not to scale from it | one question for the house: every area and length is scaled |

## What each line is

A line has: storey, item, what (room, type or size), quantity, unit, basis, element ids, source (sheet, page, how) and its questions.
Its status is **sure** or **question**. Sure means: measured, nothing read speaks against it, and both readings agree. It does not mean a person checked it.

| Item | How it is worked out | A question when |
|---|---|---|
| Floor area, by room | the area inside the room's outline, to the wall faces as drawn | its outline is assumed |
| Floor area, total | the sum of the rooms listed | any of them is a question; the sure part is named |
| Ceiling area, by room and in total | the floor area: nothing on the sheet says otherwise. That is a guess, and says so | always, until a ceiling plan or section is read: one question for the house |
| Room perimeter less doors (for skirting) | the outline's sides along walls and boxings, less the hole width of each door on them; a side with no wall is left out | the outline or a door's width is assumed |
| Inside doors | counted by leaf, leaf size and fire rating | the size is assumed, or the door is in doubt |
| Outside doors | counted by the printed size of the hole | the leaf is not said (a note, not a doubt) |
| Inside walls, length | along the middle, doors and openings not taken off, by band of drawn thickness | never by itself; its type is a question of its own |
| Outside walls, length | along the middle: the closed ring; with no ring, the walls held, added up | there is no ring: a rough length |
| Outside walls, length round the outside | the ring moved out by half the thickness | with no ring it is not measured |

Not lines, and named in a question instead: a stair or void (no floor, no ceiling), and a space under 0.25 m2 (a scrap between drawn lines).

Thickness bands: under 60, 60 to 120, 120 to 200, 200 to 280, 280 mm and over, finishes included. The line prints the thicknesses found.
One stud wall is read as 76 or as 89 mm in two readings: a group for each millimetre would never agree.

## Questions

One question for each cause over the whole house, with the elements and the lines it touches. No finish is read against a room today, so all
rooms share one question: what floor, wall and ceiling finish? Refused elements are questions too.

## Two readings

`compare.py` pairs rooms by the floor they share (over half of each), other lines by storey, item and what. Over 2% apart, or in one reading
only: a question on the line, with both numbers. The list prints reading 1.
Two readings that agree can both be wrong: they share the drawing and the code.

## Not measured

`needs.py` lists what a house needs. Each need is met by a line or stands on the "not measured" page with the reason and where to look. A need met on one
storey only is there for the other storey. No line is ever 0 for "not found".

## NRM

`nrm.py`, a table: inside doors NRM 1 2.8.1, outside doors NRM 1 2.6.2, both counted. No other line has a code: the sheet does not say
what the floor, ceiling or skirting is made of, and NRM 1 2.7.1 is an area. No price anywhere.

## Why not the `takeoff/` file yet

The [review file](review-file.md) needs a number on every line, so "not measured" has no place in it; its bases have no "schedule" and no
"calculated"; a line names no element; and a sheet marked `do_not_scale` allows no scaled line, so on this house all would be `assumed`. P309.

## Tests

`tests/test_joblist.py`, on buildings drawn in the test and worked out by hand: areas, totals, perimeters less doors, a pair of doors, wall
bands, two storeys with no height, no ring, a stair, a lift, a scrap, an assumed line, a refused wall, two readings apart, needs with no line.

## Code map

| File | What |
|---|---|
| `bim/joblist/held.py` | saved readings to one BIM model |
| `bim/joblist/lines.py` | the BIM model to lines |
| `bim/joblist/compare.py` | two readings, line by line |
| `bim/joblist/needs.py` | what a house needs; what is not measured |
| `bim/joblist/nrm.py` | item to NRM 1 section |
| `proto/w1272/` | scratch: the run, its checks, the workbook, the marked plans |

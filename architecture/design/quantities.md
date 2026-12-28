# The list: quantities of a whole job, read from the BIM model (W1.284)

**Purpose:** what the list holds, where each number comes from, and what makes a line a question. Run on one known house: no proof.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/joblist/`. Reads:
> [bim-model.md](bim-model.md), [rooms and inside doors](bim-model-inside.md).

## The picture

```mermaid
flowchart LR
    r["one reading of each storey<br/>+ a look at other sheets<br/>+ the estimator's answers"] --> h["held.py: one BIM model,<br/>through the validator"]
    h -- "numbers" --> l["lines.py: one line a quantity"]
    h -- "all not sure, not held,<br/>or possibly there" --> d[("doubts.py: one table<br/>kind, about, what it can change")]
    d --> l
    l -- "state = the doubts<br/>that reach the line" --> c["compare.py: the same for<br/>reading 2; its doubts and<br/>every difference go on too"]
    c --> q["quantities + questions"]
    n["needs.py: what a house needs"] --> nm["not measured, and why"]
```

Principles 1, 2, 4 and 7. `lines.py` reads only a `BimModel` and its doubts.

<a id="doubts"></a>

## Doubts

A doubt has a **kind**, what it is **about** (elements, a whole storey, or not known) and its words. The table `doubts.KINDS` says once, for each
kind, what it can change. No code reads a question's words to know what it does, but for one table, `READER`, that turns a saved
reading's words into kinds. Words we do not know may change every area and length.

| Kind of doubt | Examples | Can change |
|---|---|---|
| what a thing is | finish, wall type, a name, more names in one space, what a screen is made of | nothing: its number stands beside the line |
| where a room ends | a side our code drew, two spaces with no wall between them, a printed area against the measured one | floor, ceiling, skirting |
| a hole not taken off | stair, lift or void printed in a room; a hole we could not place | those, and the ceiling of the room under it |
| a ceiling nobody drew flat | no section, no answer | ceiling |
| a wall not sure | an open end; outside walls that do not meet | that wall's length; skirting along it |
| a wall found, not held | refused by the BIM model | the rooms beside it; the wall length |
| a room found, not held; a space in no room; a storey with no room | | the totals |
| a door not sure | two tags, no swing, a size guessed, no width; not the same in the second reading | its count; skirting on both sides |
| a door or swing found, not held; a tag with no door; a door the second reading alone has | | the count; skirting on both sides, or the storey's total when it has no place |
| the floor check fails, or cannot run | rooms and walls over 2% off the space inside the outside walls; outside walls that do not close | floor and ceiling totals. Never asked: on the first sheet |
| the two readings differ | over 2% apart and by enough to matter, or in one only | that line |

**The one rule.** `Line.basis` alone decides a state: a line is a question when a doubt that can change its item reaches it, and "said" when answers settled them all. `lines._reached` says which
lines those are: the ones on the elements the doubt is about; and the total it would add to, when more may be there or the element has no line.
**Clear** does not mean checked.

**A total is never better than its worst line.** `with_totals` works each out from its lines; a doubt of its own stays on it, and the house
takes its storeys' too. A room listed apart is in no total, only named; its doors and walls stay in their counts, and the line says so.

## By place

`places.py`: rooms, doors and storeys meet by where they stand, never by a wall's id. A door comes off **each side of a room its hole faces**: one
room on both sides loses it twice; a wall read as two leaves makes no difference. Two storeys are laid over each other by the move that puts most
corners of the outside walls on one another; too few, or two moves as good: a question.

## What each line is

| Item | How it is worked out |
|---|---|
| Floor area, by room and in total | inside the room's outline, to the wall faces as drawn, less the holes in it. With an area printed and a side in doubt: the printed one, a question, both areas on the line |
| Ceiling area, the same | less the holes in the floor above; all open: no line, but named |
| Room perimeter less doors (for skirting) | the sides along walls and boxings, less the doors. No glass screen, no open side. A door of no known width: no line, but the room is named |
| Inside doors | counted by leaf, leaf size and fire rating; those in doubt on a line of their own |
| Outside doors | counted by the hole the schedule prints for the tag |
| Inside walls, length | along the middle, openings not taken off, by drawn thickness: under 60, 60 to 120, 120 to 200, 200 to 280, 280 mm and over |
| Outside walls, length | along the middle of the closed ring; with no ring, the walls added up |
| Outside walls, round the outside | the ring moved out by half the thickness; with no ring, not measured |

Only questions: a stair or void, a space under 0.25 m2. Of several storeys, one with no stair space: the stair may be in any corridor (or room).

<a id="read-by-eye-from-another-sheet"></a>

## Read by eye from another sheet

What a look at another sheet finds goes in through the validator as `Basis.BY_EYE`, with the sheet, page and what
was seen. It breaks principle 3: **a trial for this one list, not approved; waits for Florin** ([ADR 0121](../../decisions/0121-a-first-whole-list-on-a-known-house-before-heights.md)).

`Level`: a storey's floor level. `Ceiling`: named rooms are flat, or not. `Bay`: the straight wall across a bay becomes five, and the room runs into
it. `Hole`: [a hole in the floor](bim-model-inside.md#a-hole-in-a-floor), its two printed sizes laid from a corner of the room; if it reaches past the walls round that room it is refused, and a question.

<a id="questions-put-to-the-estimator"></a>

## Questions put to the estimator

Which questions, in what order, and what an answer does: [questions.md](questions.md). Below, those written by hand for one job. Until an answer comes the list stands on a named guess and its lines say they wait.

| Kind | Choices, and what the code does |
|---|---|
| `scaling` | yes; no: every length and area is a question |
| `skirting` | every room; not the wet rooms (left out by name); nor behind units (the line stays a question) |
| `apart` | the room is in the totals; listed apart; or in, without skirting |
| `split` | one line; or two rooms, parted by a straight line from a corner; an area printed for the whole is checked against their sum |
| `ceiling` | flat; or sloping: its area is a question |

- An answer goes into an answers file, never the list; one command makes all again: `proto/w1272/house.py HOUSE.json OUT ANSWERS.json`.
- A name that two rooms have stops the run, as does an unknown storey.
- One that changes nothing says so. Kept outside git: the answer and its date. **Never who.**

## Two readings

`compare.py` pairs rooms when they share over half of each, other lines by name. A line is clear only when **both** readings bear it out: over 2%
apart ([and by enough](questions.md#one-cause-one-question)), in one only, or in doubt in the second reading makes it a question. The list prints reading 1.
**Doors are compared one by one**, never by how many: each with the one in its place, within 0.3 m. In one reading only, or with another tag, size or fire rating, is a
doubt on that door.

## Not measured, NRM and the `takeoff/` file

`needs.py` lists what a house needs. Each is met by a line, or stands on the "not measured" page. Never a 0.
`nrm.py`, a table: inside doors NRM 1 2.8.1, outside doors 2.6.2, both counted. Nothing else has a code yet, nor is the list in the
[review file](review-file.md) (P320).

## Tests

`tests/test_joblist_doubts.py`: each doubt; 40 houses drawn at random. `tests/test_joblist.py`: numbers, answers, the command.

## Code map

| File | What |
|---|---|
| `bim/joblist/held.py`, `doubts.py`, `places.py`, `lines.py`, `compare.py`, `needs.py` | as above |
| `bim/joblist/by_eye.py`, `asks.py`, `nrm.py` | read by eye; questions; NRM 1 sections |
| `bim/joblist/questions.py`, `answers.py` | [questions.md](questions.md) |
| `proto/w1272/` | scratch: run, checks, workbook, marked plans |

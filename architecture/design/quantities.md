# The list: quantities of a whole job, read from the BIM model (W1.272)

**Purpose:** what the list holds, and where each number comes from. Run on one known house (F-007): no proof.
About 1,700 words, over the 1,500 its brief set: the rows on door tags and the rule on totals need them.

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → **this page**. Code: `bim/joblist/`. Reads:
> [bim-model.md](bim-model.md), [rooms and inside doors](bim-model-inside.md).

## Where it sits

```mermaid
flowchart LR
    eye["by_eye.py: a look<br/>at the other sheets"] --> h
    said["asks.py: the estimator's<br/>answers"] --> h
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

Principles 1, 2, 4 and 7: `lines.py` reads a `BimModel` and nothing else; every line has a basis, and a guess names its question; no line knows a standard.

## One BIM model for the house

`held.hold(storeys)` offers each storey's saved walls, doors and rooms again.
A storey's level and height are not on a plan: they go in as **missing**, with one question, unless a section gives a level. A storey whose outside walls do not meet is left open, with a question: its rooms still count.

How doubts and oddities go in:

| The reading says | The BIM model holds |
|---|---|
| a space between two rooms has no wall | both outlines assumed: "where should the line be?" |
| "lift", "stair" or "void" is printed inside a room | that outline assumed: is the hole to come off? |
| two storeys or more, and a storey with no stair space | each corridor (with none, each room) with no hole seen in it assumed: the stair may be in it |
| a text stands in a room with no name | "no name was read; the sheet prints ... there" |
| a door schedule tag stands at an opening in an outside wall | an outside door, its hole as the schedule prints it; its leaf not said. No size printed: a question, and no count |
| a door schedule tag stands at no one door, and the nearest wall is an outside wall at most 1.2 m away | the same, at the tag, its place assumed: "please check this door" |
| any other tag, or a door's swing at an outside wall, with no door found; a lift's door, or an outside door or window, in an inside wall | nothing: a question, and no count |
| something found that no element holds: refused, in a wall not held, a glass screen, a ceiling of no known room | a question, with how many |
| the sheet says not to scale from it | one question for the house |

## What each line is

It has: storey, item, what (room, type or size), quantity, unit, basis, element ids, source (sheet, page, how) and its questions.
Its status is **two readings agree** (within 2%, nothing speaks against it; nobody has checked it, as the list says on top), **read by eye**, **by your answer** or **question**. A line may also **wait** for an answer.

| Item | How it is worked out | A question when |
|---|---|---|
| Floor area, by room | the area inside the room's outline, to the wall faces as drawn, less the holes in it | its outline is assumed |
| Floor area, total | the sum of the rooms listed | any of them is a question; how much is named |
| Ceiling area, by room and in total | the area inside the outline, less the holes in the floor above; all open: no line, but named | no section or answer says it is flat |
| Room perimeter less doors (for skirting) | the outline's sides along walls and boxings, less the hole width of each door on them | the outline or a door's width is assumed, or it runs beside a hole. A door of no known width: no line, but the room is named |
| Inside doors | counted by leaf, leaf size and fire rating; those in doubt on a line of their own | the size is assumed, or the door is in doubt |
| Outside doors | counted by the printed size of the hole | it is placed by its tag alone. The leaf is not said: a note, not a doubt |
| Inside walls, length | along the middle, doors and openings not taken off, by band of drawn thickness | never by itself; its type is a question of its own |
| Outside walls, length | along the middle: the closed ring; with no ring, the walls held, added up | there is no ring |
| Outside walls, length round the outside | the ring moved out by half the thickness | with no ring it is not measured |

**A total is never better than its worst line.** `lines.with_totals` alone gives a total its state, from the states of its rooms' lines; a
room listed apart is in no total, only named. A doubt of a total's own (two readings differ) stays on it and joins theirs; the house takes its
storeys' too. A later doubt goes on by `lines.doubted`, which works every total out anew. The workbook's first sheet says when a house total is a question.

Only questions: a stair or void, a space under 0.25 m2.

Thickness bands: under 60, 60 to 120, 120 to 200, 200 to 280, 280 mm and over, finishes included.

<a id="read-by-eye-from-another-sheet"></a>

## Read by eye from another sheet

No code reads the other sheets yet. What a look at one finds goes in through the validator as `Basis.BY_EYE`, its source the sheet, page and what was seen. It breaks principle 3: **a trial for this one list, not approved; waits for Florin** ([ADR 0121](../../decisions/0121-a-first-whole-list-on-a-known-house-before-heights.md)). The line says "read by eye".

| Seen | What it does |
|---|---|
| `Level` | the storey's floor level |
| `Ceiling` | the named rooms are flat, or not |
| `Bay` | the straight wall across a bay becomes five, and the room runs into it: code, from three printed sizes, sides at 45 degrees |
| `Hole` | [a hole in the floor](bim-model-inside.md#a-hole-in-a-floor): its two printed sizes laid from a corner of the room. Not held: a question |

Each storey is drawn on its own origin: code finds the move that puts most corners of the outside walls on one another. Too few, or two moves as good: a question.

<a id="questions-put-to-the-estimator"></a>

## Questions put to the estimator

As [P276](bim-reader-job.md#one-question-per-schedule-column) says: as soon as the BIM model exists, only what the drawings cannot answer, each cause once.

```mermaid
flowchart LR
    m["BIM model held"] --> a["asks.py: at most about 10,<br/>each with its choices"] --> l["the list stands on a named guess;<br/>its lines say they wait"]
    a --> e{"the estimator"}
    e -- "a choice" --> r["the same run again:<br/>answer kept on its question"] --> n["lines worked out anew;<br/>what changed is printed"]
    e -- "I don't know" --> l
```

| Kind | Choices, and what the code does |
|---|---|
| `scaling` | yes; no: every length and area is a question |
| `skirting` | every room; not the wet rooms (left out by name on the "not measured" page; while it waits, listed apart); nor behind units (the line stays a question) |
| `apart` | the room is in the totals; listed apart; or in, without skirting |
| `split` | one line; or two rooms, parted by a straight line from a corner of the outline; both measured, and an area printed for the whole checked against their sum |
| `ceiling` | flat; or sloping: its area is a question |

- **An answer goes into an answers file, never into the list**; one command makes everything again:
  `proto/w1272/house.py HOUSE.json OUT ANSWERS.json`.
- A question about a room that was not read says so; one about a storey that is not there stops the run.
- What it settles has the basis `said by the estimator` and the question's id.
- Kept outside git: the answer and its date. **Never who.**

**Our own questions** come after, one for each cause.

## Two readings

`compare.py` pairs rooms by the floor they share (over half of each), other lines by name, doors by their count of a size. Over 2% apart, or in one
reading only: a question, with both numbers. What a look at the marked plans finds goes on after that, as a question. Two lines with one key stop the run. The list prints reading 1.

## Not measured

`needs.py` lists what a house needs. Each, storey by storey, is met by a line or stands on the "not measured" page with why and where to look. Never a 0.

## NRM

`nrm.py`, a table: inside doors NRM 1 2.8.1, outside doors 2.6.2, both counted. Nothing else has a code yet.

## Why not the `takeoff/` file yet

The [review file](review-file.md) needs a number on every line (P320).

## Tests

`tests/test_joblist.py` (its house: `tests/joblist_house.py`) and `tests/test_bim_answers.py`: drawn buildings, worked out by hand, and the one command run with invented answers.

## Code map

| File | What |
|---|---|
| `bim/joblist/held.py` | saved readings to one BIM model |
| `bim/joblist/by_eye.py` | what a look at another sheet adds |
| `bim/joblist/asks.py` | the questions to the estimator, and what an answer does |
| `bim/joblist/lines.py` | the BIM model to lines |
| `bim/joblist/compare.py` | two readings, line by line |
| `bim/joblist/needs.py` | what a house needs; what is not measured |
| `bim/joblist/nrm.py` | item to NRM 1 section |
| `proto/w1272/` | scratch: the run, its checks, the workbook, the marked plans |

# Only a part of the job is theirs (W1.543)

**What this page is for:** how a person says that only some floors or rooms are their work, and what the draft then holds. The dry lining firm often prices a part ([ADR 0260](../../decisions/0260-the-list-is-made-twice-for-a-part-of-a-job.md)). Built, and run on drawn houses; on no real one yet.

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → [the single run](run.md) → **this page**. Kinds of work are ruled out [at the first stop](run.md#what-each-gate-shows-and-takes) already.

## What a person says, and what follows

```mermaid
flowchart TD
    q["the first stop: is the whole<br/>job yours, or only a part?"] --> w{"which?"}
    w -- "whole, or<br/>not answered" --> all["as ever: nothing<br/>more is asked"]
    w -- "these floors<br/>are not" --> f["not read; 'not your work'<br/>on the first sheet"]
    w -- "some rooms<br/>are not" --> r["the second stop, a floor at<br/>a time: which, by number?"]
    r --> m[("one BIM model of<br/>the whole floor")]
    m --> a["the list, for<br/>their rooms"] --> d["the draft"]
    m --> b["the same list,<br/>for the rest"] --> s["its sheet<br/>'Not your work'"]
```

- **Asked once.** The second stop speaks of rooms only after a yes at the first, and then each room on the picture has its number, as "room 3", set beside what is printed there, so the room's own name stays in sight. An answer names a room by its place.
- **The list is made twice** from one BIM model, by the same code, for their rooms and for the rest. Neither is found by taking one from the other, so that they add up to the whole proves both. A wall between a room of theirs and one that is not is in their part alone; the sheet of the rest says so, as another firm would miss it there. 
- **No doubt is lost between the two.** Doubts are laid on the list of the whole. A line of a part takes those of the same line there, but for one that names things of that line and none of them in this part. A door or a window is looked up by what it is, as its line there may hold others. A total takes all that the whole's has of its own. Where a part has nothing on a floor, they go on the total of the house; with no such line either, the doubt is a question on the sheet "Questions" that stands on no line. **Known limit:** some lines have a doubt too many, as one that names nothing of its line stands on both lists, though it may be about a far room. Chosen so, as the other way a doubt could go missing in silence.

| What | Is theirs |
|---|---|
| floor, ceiling and walls of a room | where the room is theirs |
| an inside wall, its metres and m2 | for the stretch where one of their rooms stands on either side. Counted on 22 floors of 10 known houses, such walls of a floor together: the metres beside other rooms only are 9 to 45% for one room, 4 to 32% for two side by side |
| an inside wall with [a type that a person gave](wall-types.md) | as any inside wall, in the lines of its type |
| a door, and the floor in its doorway | where one of their rooms is on one of its two sides. Off the m2 of its wall it comes in the list that has the stretch it stands in. Where two walls stand back to back that may be the other list than the one that counts the door |
| a stretch or a door with no room held on either side | theirs, and the line says how many metres. Spaces on no floor line, as a stair, are nobody's rooms here. A wall that stands among other rooms alone goes with them whole |
| the lengths of the outside walls | not parted: of the whole floor, and the line says so |

- **No wall of the BIM model is cut**: only its metres are told in two.
- **A floor that is not theirs** is not read and asks no AI. It is never called "not measured": the first sheet names it as not their work, its amounts not known. A total of the house then says "total of your part of the house", and so does a storey's where some of its rooms are not theirs. The ceiling under it is in doubt, as [under any floor that was not read](run.md#where-the-pieces-do-not-fit-by-themselves).

- **Nobody said which rooms**, after "only a part": all of that floor is taken as theirs, and the first sheet says so.

## The answer files

| Stop | It may hold |
|---|---|
| 1 | `"only_a_part": true`; then `"not_my_floors": ["First floor"]`, names of its own `floors` |
| 2, with "yes" | `"not_mine": "none"`, or the `place` of each room in the question's `rooms`: `["12.30 m2 at 2.50;3.00"]` |

Refused in a plain sentence: floors with no `only_a_part`; a floor that is none of the answer's; every floor; a room by its number or name; rooms where nobody was asked. A refusal goes into the status file, so it never says a room's name.

<a id="the-sheet"></a>

## The sheet "Not your work"

Only where a room is not theirs: the lines of the list for the rest, floor by floor with totals, each with its state and its doubts in few words, and no question's number. None of it is in the draft, and the third stop asks nothing that hangs on it alone.

- **A doubt is a question of the draft** unless it names only rooms, walls or doors that are not theirs, and that sheet says it. One that names the floor, or nothing we hold, may be about their part: it is a question though no line of theirs has it.
- **What is not measured** goes by their part alone: a kind of work with no line there is named, with a word that the other rooms have some, as we can not tell "there is none" from "we could not measure it". A floor where no room is theirs asks for nothing. Of a wall that waits for a height only their metres are named. What could not be measured of the other rooms is not listed: the sheet says so.
- **The checks of each run** ([`house.py`](../../proto/w1272/house.py)) take both lists together: each door and window, and each room's floor, stands in one of them once, and each wall in one at least. Where not, the first sheet says so.

## Code map

| File | What |
|---|---|
| `bim/joblist/scope.py` | which elements of a floor are of the part, and how much of a wall; `PartSaid`, what a person said |
| `bim/joblist/held.py` | `Reading.part` in; `Held.others` and `Held.rest` out: the rooms that are not theirs, by a place in each, so that a room found again is still known |
| `bim/joblist/lines.py` | each line for the part that is asked for |
| `bim/run/part.py` | what the two stops ask and take, and the words of the first sheet |
| `bim/run/listing.py` | `rest`: the list of the rest; `draft`: both into one draft |
| `bim/draft/takeoff.py`, `workbook.py` | `not_theirs`, and its sheet |

## Tests

`tests/test_part_at_the_stops.py`: what the stops ask, take and refuse; a whole job's draft as it was; a floor that is not read, and its words; both sheets add up to the draft of the whole house; no doubt lost; two rooms of one name and one with none, each by itself; a floor where no room is theirs; the same on drawn PDFs with the real steps.

`tests/test_part_of_job.py`, on drawn houses: how much of a wall is beside whom; the two lists add up to the whole, item by item, for six parts of one house and a random part of eight; each room in one list with the line it has in the whole; a wall between the two; a stretch beside no room; a door through two walls back to back; the outside walls; which list a doubt stands on, and that no doubt of 40 drawn houses is lost, nor one on a floor where nothing is theirs; with nothing said, every line as it was.

# Only a part of the job is theirs (W1.543)

**What this page is for:** how a person says that only some floors or rooms are their work, and what the draft then holds. The dry lining firm often prices a part ([ADR 0260](../../decisions/0260-the-list-is-made-twice-for-a-part-of-a-job.md)). **Built: the list, made for either part. Designed: the questions, and the sheet.**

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

- **Asked once.** The second stop speaks of rooms only after a yes at the first, and then each room on the picture has its number, as "room 3". An answer names a room by its place.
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
- **A floor that is not theirs** is not read and asks no AI. It is never called "not measured", and a total of the house says "of your part". The ceiling under it is in doubt, as [under any floor that was not read](run.md#where-the-pieces-do-not-fit-by-themselves).

## Code map

| File | What |
|---|---|
| `bim/joblist/scope.py` | which elements of a floor are of the part, and how much of a wall; `PartSaid`, what a person said |
| `bim/joblist/held.py` | `Reading.part` in; `Held.others` and `Held.rest` out: the rooms that are not theirs, by a place in each, so that a room found again is still known |
| `bim/joblist/lines.py` | each line for the part that is asked for |

## Tests

`tests/test_part_of_job.py`, on drawn houses: how much of a wall is beside whom; the two lists add up to the whole, item by item, for six parts of one house and a random part of eight; each room in one list with the line it has in the whole; a wall between the two; a stretch beside no room; a door through two walls back to back; the outside walls; which list a doubt stands on, and that no doubt of 40 drawn houses is lost, nor one on a floor where nothing is theirs; with nothing said, every line as it was.

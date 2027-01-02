# Only a part of the job is theirs (W1.543)

**What this page is for:** how a person says that only some floors or rooms are their work, and what the draft then holds. The dry lining firm often prices a part ([ADR 0260](../../decisions/0260-a-part-of-a-job-is-cut-from-the-finished-list.md)). Built: the questions at the stops, the cut, and the sheet of the rest.

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → [the single run](run.md) → **this page**. Kinds of work are ruled out [at the first stop](run.md#what-each-gate-shows-and-takes) already.

## One cut, at the end

```mermaid
flowchart LR
    m[("BIM model of<br/>the whole floor")] --> l["the list, answers,<br/>doubts, questions, a<br/>large gap: all of the<br/>whole floor; none<br/>knows of a part"]
    l --> s["listing.draft:<br/>its passes, to the<br/>shared sides"]
    p["what a person said<br/>of each floor<br/>(PartSaid)"] --> c
    s --> c{"scope.parted:<br/>the one cut"}
    c -- theirs --> t["old from new, totals,<br/>'without', 'not measured'"] --> d["the draft"]
    c -- "the rest" --> o["old from new,<br/>totals"] --> r["the sheet<br/>'Not in this draft'"]
```

**The cut asks one thing of each line: where does it go?** Into the draft, or aside, with its reason (`scope.ORDER`): "not yours", or ["not of this home"](run-questions.md#what-is-not-of-this-home-w1571). What stands between two rooms, a wall or a door, goes to the first of these three that one of them goes to, so the draft comes first. What stands beside no room goes with the first that the floor has. A room given two reasons is "not of this home". A floor or a ceiling of a room that goes into the draft is asked one thing more: [is it new work, a new finish, or does it stay as it is](old-work.md#where-each-line-goes)? What stays goes aside, the third reason.

**Everything before the cut works on the whole floor and knows nothing of a part. What comes after it may read the part** (`Cut.floors`). A first build made the list for a part from the start, and five pieces of code that read the list took their part for the whole floor; `tests/test_part_in_draft.py` has a test for each.

| A finished line | Goes |
|---|---|
| of a room | whole, to one list: a place well inside the room says whose it is, so that a room found again is still known |
| of doors, or of windows | by its elements: theirs where one of their rooms is on one of the two sides, or where no room is held |
| the floor in the doorways | door by door, as the doors |
| of inside walls, by [type](wall-types.md) and thickness: metres, both areas | for the stretches where one of their rooms stands on either side. An opening comes off in the list that has the stretch it stands in. Where two walls stand back to back that may be the other list than the one that counts the door |
| of outside walls, and a neighbour's side | theirs, not cut: it says that it is of the whole floor |
| a total | added up again for each list; of theirs it is called "total of your part of the house", or of the storey |

- **Where nothing is said, or every room is theirs, the list is handed on as it is.**
- **A line that is cut keeps the words of how the whole was measured**, then says what is here: "of your part: 4.00 m of these 13.00 m of wall, less 1.89 m2 for 1 opening(s)".
- **A floor where no room is theirs goes to the rest whole**, its outside walls too, as if the first stop had said so; else metres of a floor that is not theirs would stand in the house's total. The sheet of the rest has those walls with the reason, and the first sheet names the floor. Where that floor holds space in no room, it does not say that no room there is yours, but how many m2 are in no room and may be yours (W1.587).
- **A wall between a room of theirs and one that is not** is in their part alone. The sheet of the rest says so, as another firm would miss it there. Counted on 22 floors of 10 known houses: the metres beside other rooms only are 9 to 45% of such walls for one room, 4 to 32% for two side by side. So they are not counted whole.
- **A stretch with no room held on either side** is theirs, and the line says how many metres. Spaces on no floor line, as a stair, are nobody's rooms here. A wall that stands among other rooms alone goes with them whole.
- **How much of a length stands already** ([by the old plan](bim-model-old-walls.md)) is told after the cut, on each list, as no length may move behind it. Of a wall that is parted between the two lists each has the word on its own metres.
- **No wall of the BIM model is cut**: only its metres are told in two.

### A part of a wall

A line of inside walls may hold only some metres of a wall. Then it says which, from where to where along it (`Line.spans`); with none, its walls are whole. Who cuts a line sets them, and who comes after reads them, never the whole wall: the cut of a part, the old plan, an answer that takes a wall out. All sums over them stand in one place, `bim/joblist/spans.py`: how long, how much of an opening stands in them (`share`), and where they lie on the plan (W1.572). Of an opening across the end of a part each part loses its own piece and names it (`lines.parts_of_walls`); one with no size is still in the part that its middle stands in.

## The doubts

- **Laid on the whole list, and cut with it.** A cut line keeps the doubts of the line it comes from, but for one that names things of that line and none of them here.
- **Totals** of both lists take all that the whole's had of their own. Where a part has nothing on a floor, the total of the house takes them.
- **A doubt is a question of the draft**, unless it names only rooms, walls or doors that are not theirs, and the sheet of the rest says it. One that names the floor, or nothing we hold, may be about their part: it is a question though no line of theirs has it.
- **Rather one too many than one too few.** So a line may have a doubt that is about a far room.

## What is not measured

Made after the cut: a kind of work with no line in their part is named, with a word that the other rooms have some, as we can not tell "there is none" from "we could not measure it". What the whole floor leaves out by name, as walls that wait for a height, is named whole. A floor where no room is theirs asks for nothing.

<a id="the-sheet"></a>

## The sheet "Not in this draft"

Only where a person said that something is not in it: a heading for each reason, "Not your work", "Not of this home" and "It stays as it is". Under each the lines of the rest, by kind of work and then by floor, with totals called "total of these rooms", each with its state and its doubts in few words, and no question's number. None of it is in the draft. A total of the whole never stands beside the part without its name.

## The questions at the stops

```mermaid
flowchart TD
    q["the first stop: is the whole<br/>job yours, or only a part?"] --> w{"which?"}
    w -- "whole, or<br/>not answered" --> all["as ever: nothing<br/>more is asked"]
    w -- "these floors<br/>are not" --> f["not read; 'not your work'<br/>on the first sheet"]
    w -- "some rooms<br/>are not" --> r["the second stop, a floor at<br/>a time: which, by number?"] --> p["PartSaid"]
```

- **Asked once.** The second stop speaks of rooms only after "only a part" (`part.QUESTION`, one of [its list](run-questions.md#to-add-a-question)), and then each room on the picture has its number, as "room 3". An answer names a room by its place.
- **A floor that is not theirs** is not read and asks no AI. It is never called "not measured". The ceiling under it is in doubt, as under a floor that was not read: nobody can say what opens it.
- **In the viewer** it has its place among the floors, not measured, with that reason and no drawing.
- **With "only a part" and nothing left out** the first sheet says that the numbers are of the whole job.
- **The saved list** (`list/`) is of the whole floor, and so are its checks; the draft alone is parted.
- **The third stop** does not put a question that bears on lines of the rest alone.

## Code map

| File | What |
|---|---|
| `bim/joblist/scope.py` | `PartSaid`, what a person said; `parted`, the cut; `Part`, where a room, a door or a stretch of wall goes |
| `bim/joblist/spans.py` | [which metres of a wall a line holds](#a-part-of-a-wall), and their sums |
| `bim/run/listing.py` | `Storey.part`, out of what was said at the second stop; `_cut` in `draft`, and what follows it |
| `bim/run/theirs.py` | what follows the cut: the words of the totals, what is asked, what is not measured, and the wall behind what is not of this home |
| `bim/run/part.py` | what the two stops ask of a part, and what they take |
| `bim/run/money.py` | `doubts`: no place that bears on lines of the rest alone |
| `bim/draft/takeoff.py`, `workbook.py` | `aside`, and its sheet |

## Tests

`tests/test_part_of_job.py`, the cut on drawn houses: how much of a wall is beside whom; both lists add up to the whole **line by line**, for six parts of one house and random parts of 40; which list a doubt stands on. `tests/test_part_in_draft.py`: the draft and the sheet against the draft of the whole house; the words of the totals; two rooms of one name and one with none, each by itself; each reader that must see the whole floor. `tests/test_part_question.py`: what an answer may hold. `tests/test_part_at_the_stops.py`: from the first stop to both sheets, also through drawn PDFs.

# What is your work where the old house stands (W1.569)

**What this page is for:** how a person says what their work is on each floor and ceiling of an altered house, and what the draft then holds. Ticket [#586](https://github.com/florinmarcus/builders_takeoff/issues/586), its first piece, by room ([ADR 0277](../../decisions/0277-a-person-says-what-the-work-is-where-the-old-house-stands.md)).

> Where am I: [architecture](../ARCHITECTURE.md) → [the single run](run.md) → [the questions of the second stop](run-questions.md) → **this page**.

On an altered house the draft counted every floor and every ceiling as new work. On four practice jobs the sheets say "new" of 22% of them and nothing of about three quarters. So no rule can read it there, and a person is asked.

```mermaid
flowchart TD
    j{"what the job is:<br/>all new?"} -- "yes, or<br/>nobody said" --> n["no question,<br/>no line moves"]
    j -- "an extension, a<br/>refurbishment, a mix" --> a["second stop, for the ceiling,<br/>then for the floor: what is your<br/>work where the old house stands?"]
    a -- "not answered,<br/>or not known" --> d["as before: 'some of this<br/>may be there already',<br/>in doubt"]
    a -- "all new" --> w["new work,<br/>'By your answer'"]
    a -- "a new finish on<br/>what is there" --> f["lines and a total<br/>of their own"]
    a -- "it stays as it is" --> s["off the draft, on the sheet<br/>'Not in this draft', with its m2"]
    a -- "it differs by room" --> r["each room by its number,<br/>one of the three"] --> w & f & s
```

## The question

One of [the list](run-questions.md#to-add-a-question) (`bim/run/old_work.py`), asked last, once a floor: "What is your work here, where the old house stands?"

- **Only where the job alters an old building** (`AtFloor.all_new`). Not where nobody said what the job is: nothing is known to stand there.
- **Only of what is their work**: no word of the ceilings where these were ruled out at the first stop, and so for the floors. The ceiling comes first, as more hangs on it.
- **The answer**: `"old_work": {"ceiling": "finish", "floor": {"<place>": "stays"}}`, each `new`, `finish`, `stays` or `unknown`, for the whole floor, or by room. A room goes by its place, never by its number, and has the number of [every question that speaks of rooms](part-of-a-job.md#the-questions-at-the-stops).
- **A room that is left out** of "it differs by room" is not answered, and stays in doubt. So is one that is now made up of two rooms with two answers.
- **An answer for the whole floor counts for a new room too.** On an extension "the ceiling stays" may be meant of the old house alone, and would take the new room's ceiling off the draft. So the question says it, and asks for an answer room by room where any room is new; the first sheet and each such line say that it was said of the whole floor. Code can not tell a new room yet (the second piece).
- It holds for every floor and ceiling of it, also for [floor that a person gave](quantities.md#floor-that-a-person-gave) at the same stop.

## Where each line goes

[The one cut](part-of-a-job.md#one-cut-at-the-end) asks it of each floor and ceiling line, whole, by its room (`scope.parted`; what was said of a room: `bim/joblist/old_work.py`). Nothing is measured anew.

| Said | The line goes |
|---|---|
| new | into the draft, where it was. It says so, and is "By your answer" |
| a new finish on what is there | into the draft, apart: a name and a total of its own, section 28 for a ceiling too, as there is a finish and no boards |
| it stays as it is | onto the sheet "Not in this draft", under "It stays as it is" |

- **Two reasons for one room**: not of this home, then not your work, then it stays.
- **All lists together are the list of before**, line by line.
- **A total says what is not in it**: what stays, and the new finish with its own total. A house total that has nothing of a floor names it, and why. "All of it stays as it is" stands there only where that is so, and not where a room of that floor is not their work or is listed apart.
- **What stays is no gap**: "Not measured" does not ask for it. A question that bears on nothing but floors and ceilings that stay is not put to a person, and is on no sheet.
- **A new finish, and what stays, say that a new part of that room was not told apart.** One room may hold both old house and new, and this piece knows only rooms.

## The general doubt

"Some of this may be there already" (`some_there`) leaves each floor and ceiling line that was answered, and each total that has no other. It stays on the rest, but for a length of walls that [the old plan](bim-model-old-walls.md#in-the-run-and-the-draft) parts with nothing unclear: walls, doors, the walls to finish, and the floor in the doorways. It is one question on the sheet "Questions", which names the lines it still stands on. So there are never more questions than before.

## Not built

What lies beyond the old house, told apart by the old plan, also inside one room (the second piece of #586). Notes in the rooms and ceiling codes (#587).

## Code map

| File | What |
|---|---|
| `bim/run/old_work.py` | the question: when it is asked, its words, the answer |
| `bim/joblist/old_work.py` | `WorkSaid`, what a person said, and what that says of one room |
| `bim/joblist/scope.py` | `parted`, the cut: where each line goes |
| `bim/run/theirs.py`, `bim/run/listing.py` | the words of the totals, what is asked, what is not measured, the general doubt |
| `bim/draft/sections.py`, `workbook.py` | the name and the section of a new finish; the heading of what stays |

Tests: `tests/test_old_work.py`, drawn houses.

# The questions of the list, one at a time, and what an answer does (W1.284 to W1.286)

**Purpose:** ask a person what a list of a job still needs, never the same thing twice, and measure how many questions that is and what each was worth.
Run on one known house, with [one person's twelve answers](../results/first-lists.md#the-small-house-with-a-persons-answers-w1292-28-dec-2026).

> Where am I: [architecture](../ARCHITECTURE.md) → [bim](bim.md) → [the list](quantities.md) → **this page**. Code: `bim/joblist/questions.py`, `answers.py`.

```mermaid
flowchart LR
    d[("doubts of both readings<br/>+ where they differ")] --> q["one question a kind,<br/>showing every place it is in"]
    q --> who{"who can<br/>answer it?"}
    who -- "we have not<br/>built it yet" --> nm["never asked:<br/>'not measured'"]
    who -- "the estimator, or<br/>a look at the plan" --> o["the one that can move<br/>most money comes first;<br/>small ones are marks"]
    o --> a["an answer,<br/>place by place"]
    a --> run["the whole list again,<br/>by the same code"]
    run -- "what is still open" --> o
    run --> rec[("which lines changed,<br/>from what to what")]
    rec --> re["the job as if we had<br/>stopped after 0, 5, 10 ..."]
```

Principles 1, 2 and 4. How many questions a job has is measured, not limited ([ADR 0122](../../decisions/0122-no-limit-on-the-number-of-questions.md)); how many are put to a person is
cut by money ([below](#biggest-money-first)).

## Who can answer

One column of the table of doubts, `doubts.KINDS`:

| `who` | What it is | Examples |
|---|---|---|
| `estimator` | scope or taste, on no sheet | new work, finishes, wall types, a flat ceiling, whether inside walls stop at it, skirting beside a hole |
| `plan` | anyone who looks: a picture settles it | a door in doubt, a wall's open end, a space in no room, two readings apart |
| `us` | we have not built it | a height nobody gave, the size of a stair, how steep a ceiling is, kitchen units |

What is ours is never asked. It stands on the "not measured" page. Which kinds of work are in the job is asked before the list, once, and saved (not built): [discovery](discovery.md).

## One cause, one question

A kind of doubt is one question; its **places** (`Spot`) are the parts of the plan it is about. Each place takes its own answer, or one answer serves
all. A total that is off by its rooms alone is asked about at the rooms.

**Names that last.** The ids held in the BIM model are handed out in order: a door left out, or a space parted, moves them all. So no doubt and no answer
goes by one. `answers.work` first holds the house with no answers, and names each element once: its storey and the first reading's own id; the second
reading's rooms, doors and walls take the name of the first's in the same spot. Every later run looks an element up by that name (`Work.held`), and a doubt
at a point of the plan keeps the place it had there. This is the one way from a doubt or an answer to an element.

**Too small to matter.** Two readings apart are asked about when they are over 2% apart **and** by over 0.05 m2 or 0.05 m (`compare.LEAST`). Two walls may be
10 mm off and still meet ([bim model](bim-model.md)). 10 mm on each side of a space of 2.5 m2 is about 0.06 m2, and there 2% is 0.05; on the four sides of
a room it is 0.04 m of length. Under that a difference is within what the drawing can say. Counts have no such amount. An answer given to one still holds.

## The order

Biggest first, by [the points a question could move](#biggest-money-first), worked out again after every answer; inside a question, its biggest place first. Then those whose size is
not known, last. A place no answer can bear on any more is not asked about.

A wall's end that stands open is put on the plan by its place, never by the wall's name, which is from before the reading's last numbering. Where
two walls held end on one point there, nothing stands open, and it is not asked.

## Biggest money first

[Principle 9](../ARCHITECTURE.md#principles), [ADR 0124](../../decisions/0124-biggest-money-first.md), [ADR 0132](../../decisions/0132-ask-the-big-doubts-mark-the-small.md): the big doubts are asked, the
rest are marks (W1.298).

```mermaid
flowchart LR
    p["an open doubt<br/>at one place"] --> n["how much is in doubt,<br/>for each item it can change"]
    n --> w["x the points of one unit,<br/>added up"]
    w --> s{"0.5% of the job's points,<br/>or more?"}
    s -- "yes, or its size<br/>is not known" --> ask["asked,<br/>biggest first"]
    s -- "no" --> mark["a mark on its lines,<br/>with its words"]
    mark -. "the person opens it" .-> ask
```

**We hold no prices.** Points rank questions; they stand on no line, page or file. They are one session's round guesses, from the
[rough weighing](../results/money.md). All of them are data in `doubts.py`: `POINTS`, `GOVERNS`, `SHARE`, and two columns of `KINDS`.

**How much is in doubt**, the first of these that holds:

1. the size worked out where the doubt was found: two readings apart, or an outline and a printed area: the difference; spaces with no wall between them: all but the biggest;
   a wall not held: its length; a room not held, a space in no room: its area;
2. the usual size of such a thing (`usual`): a door 0.9 m wide, a stair 3 m2, a lift 2 m2;
3. the size of the smallest things it names: doors, else walls, else rooms;
4. the line's own number, for a doubt about a whole storey or a question written for the job;
5. none of them: **"size not known"**. It is asked, never dropped.

- `part`: how much of that an answer can move, where it is not all. Only a ceiling has one: a slope makes it about a fifth more.
- A length where the item is an area, or the other way: a wall is taken as 2.4 m high; a place of 9 m2 is 3 m across and 12 m round. For the order only, never a quantity.
- **One thing counts once.** A wall's length and its area are one wall; a place that may be an inside or an outside wall is the dearer one. Totals add nothing to their rooms.
- **A question on the whole job that moves no line** (new work, finishes, wall types) weighs what it governs: our own floors, ceilings and walls x its points in `GOVERNS`.
- A doubt that only names a room, or asks for one, moves no number: a mark.

**A mark settles nothing.** The line stays a question, with its words; nothing is assumed because nobody was asked. "I don't know" stays a choice. What is ours to build is no mark:
it stands on the "not measured" page, as before.

## What an answer does

**An answer settles only what its question said.** Two doubts at one place in other words are two places: the first keeps the name, the next has its words
added, and is asked by itself. Doors that differ between the readings are named last, so they never take the place of a doubt asked there before. Sizes, ids held and
counts in the words do not make them other words: they move with the answers. The page says so where a door's size is held as a guess. Known limits: P326.

`questions.ASKED`: each question in plain words, two to four choices, and always "I don't know". Each choice has one of these effects, and the person
reads it in the same words (`THEN`):

| Effect | What the code does |
|---|---|
| `settles` | the doubt goes. The line is "said by the estimator", never better, and still "read by eye" if it was |
| `drops` | the door or open way goes from both readings: count and skirting are worked out again |
| `other` | the second reading's number is taken, for each line of that room |
| `shorter` | the length beside the hole comes off the skirting |
| `less` | the walls named come off the outside length, where it is a sum of walls; an inside wall comes off its length and its areas |
| `names` | the room gets its name; no number changes |
| `kept` | written down, on the line too, and **the line stays a question**: the code cannot work it into the number yet |

"I don't know" changes nothing and is not asked again. An answer that names no question, no place or no choice that was ever offered stops the run and says
which; one that a later answer made needless is read, and does nothing. What the first sheet warns of is a column of the table (`doubts.Kind.warns`), read after the answers. Questions written by hand for one job (`asks.py`) take part
in the same order.

## What it changed, and stopping sooner

`play` runs the list after each answer and keeps the lines whose number or state changed, before and after, with the seconds it took. **Never who.**
`replay` sets the list after 0, 5, 10 ... answers, the rest on our guesses, against the list with all of them: lines nothing speaks against, lines
off by up to 10, 25, 50% and more, the line furthest off. **All the answers are the measure here, not the truth.**

## The page

`proto/w1272/page.py` makes one HTML file from a job's settings, and `page.html` is its shell. It holds the firm's drawing, so it is made outside git and
never published. No server, no outside link (the page's own rule forbids any), no model.

- One question at a time, one place at a time: the plan cut round the place, the place marked, a ring where it is too small to see. Two readings to choose
  between are blue and red. The choices are big buttons, each with what the code does with it, and always "I don't know".
- Only what is asked comes up by itself. The marks are a list, from the first and the last screen: each with its words and the lines it touches, and a button to open and answer it.
- It works nothing out. Which choice makes which other place needless is worked out before, by a run for each choice alone, and the page only skips. A question
  that comes up because of an answer is on the next page made, with `ANSWERS.json` given.
- It keeps the seconds of each question while it is on screen, and no name. What is begun is kept in the browser, for that very page only.
- At the end, or at any stop: a file to save, or the same text to copy. The answers given to an earlier page are in it, first, so one file always holds all.

## Tests

`tests/test_joblist_page.py`: a house drawn by code; every open question and place is on the page, nothing is loaded from outside, and the page's own script,
run without a browser, gives a file that `house.py` reads. How it looks was checked by eye at phone and PC width.
`tests/test_joblist_answers.py`: each effect on a house drawn by code; houses drawn at random, asked until nothing is open: no place twice, none
that is settled, no answer lost, no other door moved, nothing changed by "I don't know", the replay of all answers is the full list, of none today's.

## Code map

| File | What |
|---|---|
| `bim/joblist/questions.py` | the words, the choices, the lasting name of a place |
| `bim/joblist/doubts.py` | the points, the share, each kind's usual size |
| `bim/joblist/answers.py` | `work` (one run), `Work.open`, `asked`, `marks`, `play`, `replay` |
| `proto/w1272/house.py`, `workbook.py` | scratch: the answers file, the sheets "Questions" and "Your answers" |
| `proto/w1272/page.py`, `page.html` | scratch: the page |

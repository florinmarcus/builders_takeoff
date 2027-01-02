# When something breaks

**What this page is for:** how an error goes up through the layers, what it costs, and where its root cause is written down.

> Where am I: [architecture](../ARCHITECTURE.md) → [the single run](run.md) → **this page**. Why: [ADR 0267](../../decisions/0267-what-stops-a-piece-of-work-is-told-by-its-type.md). Tickets: [#585](https://github.com/florinmarcus/builders_takeoff/issues/585), what a fault costs; [#594](https://github.com/florinmarcus/builders_takeoff/issues/594), its cause is always in the log. What is not built yet stands [at the end](#not-built).

## The way up

An error passes every layer and is caught at three places, the **tops**. Each writes the log first, and then does what it has to.

```mermaid
flowchart BT
    m["BIM model, geometry"] -->|"passes through"| r["reader: the steps of a floor"]
    r -->|"passes through"| t1[["TOP OF A STEP: bim/step.py,<br/>round the step's own process"]]
    t1 -->|"the same fault, as data"| a["bim/run/apart.py, which started it:<br/>logs for a step that was killed"]
    a --> f["the floor is not measured,<br/>the others go on"]
    o["what the run itself does for a floor:<br/>laying it down, its pictures, its question"] -->|"passes through"| t2[["TOP OF A FLOOR: _top<br/>in bim/run/run.py"]] --> f
    l["the sums of the house,<br/>the questions, the draft"] -->|"passes through"| t3[["TOP OF THE RUN: go<br/>in bim/run/run.py"]] --> s["the run stops, and says why"]
    t1 & a & t2 & t3 --> log[("faults.jsonl:<br/>every cause, down<br/>to the first line")]
```

| | The rules |
|---|---|
| 1 | **A layer lets an error pass.** No `try` is the normal case |
| 2 | A layer catches for two reasons only. **It can recover**: it has another right way to go on, named in the code. Or **it knows more**: it adds what was in hand and lets the same error go on |
| 3 | It catches the narrowest type, round the one call that may raise it. Never `ValueError`, `KeyError`, `TypeError` or `AttributeError` round our own code: there they are our bugs |
| 4 | An error turned into another kind keeps its cause: `raise New(...) from e`, never `from None` |
| 5 | What was recovered is logged too, as recovered, with its cause |
| 6 | `SystemExit` is raised by a command's own `main`, nowhere below |
| 7 | A "no" of the BIM model's validator is an answer and no error: it is returned |
| 8 | The three tops alone catch everything, and the log itself: nothing is above it that could tell. One more does, `write` in `bim/run/view.py`: what breaks in the [viewer's file](viewer.md#on-disk) never costs the draft, which stands by then. It is logged as recovered. `faults.log_to`, round the whole command, logs what trips before or after the run, and lets it go on. (`ai/tasks.py` catches everything too; no run comes through it, only the scorers) |
| 9 | Each thread and each process has a top: of two floors that break at once, both are logged |

## The kinds

Told apart **by type, never by words** (`bim/faults.py`, which imports nothing of ours, so that every part may use it).

| Kind | It means | What is of it | A person hears |
|---|---|---|---|
| `Unreadable` | the drawing is not one we can read | `NotSupported` | the reason, in its own words |
| `Refused` | the model, an answer or a check said no | `BadAnswer`: an answer of a person that cannot be used, at a gate or in the list; `NoSource`, `NotRead`, `Busy`, `roof_sides.Bad`; a step that ends with a reason in a line | the reason, in its own words |
| ours | every other exception: nobody raises it, it is what is left | | "a fault in the program, ... doing it again will not mend it", its type and the thing in hand |
| `TooHeavy` | ours too, with words of its own; so is a `MemoryError` | a floor that asks for more than the machine has | "this floor is more than our tool can work with, so it was not read" |

The first two stop by plan. A floor too heavy for us is no bad drawing, so it counts among our faults.

**What it costs.** A fault of ours costs the floor it is at. An answer of a person that cannot be used (`BadAnswer`) stops the run, as they can mend it. A fault in the sums of the house stops it too: never half a total. So that one floor's fault
does not turn up there, each floor is laid down alone first, in its own top.

## The log

`faults.jsonl` in the run's folder, one line for each fault, added at once by whichever process it broke. It stays with the job: it may hold a path or a word of a drawing.

| Word | What it holds |
|---|---|
| `time`, `top`, `floor`, `step` | when, and at which of the three tops |
| `kind`, `error`, `text` | as above, its type, what it said |
| `line` | the last line of our own code: file, number, function |
| `things` | what was in hand, the nearest first: a wall, a room, a door |
| `chain` | every cause down to the first, each with all its lines; also one that `from None` hides |
| `printed` | as Python prints it |
| `code`, `mb`, `seconds` | the commit, the most memory and the processor time so far |

- **The thing in hand**: `with faults.at("wall", i):`, in loops over walls, rooms and doors, not in every function. An id of ours, never a word of a sheet. It catches nothing.
- **What was recovered** has its entry too, with `recovered`: how the run went on. So far three: the viewer's file, as the draft stands without it; the second reading of a floor, as the first one stands; and the papers that could not be read, as a person then says what the job is. Of the papers the words are left out: they may quote a paper, and [no word of a paper stays in the run](run.md#what-the-job-is-w1479).
- **A step that was killed cannot write.** What it had in hand stands in a small file that outlives it, and the one who started it logs that. Where a library broke it, Python's `faulthandler` has left the line.
- **The log never breaks the run.** Where it cannot be written, also on a full disk and also by a step, the first sheet of a draft made by that same start says so. The fault then stands on the terminal; a step's, in that step's own text file (`log 04 build.txt`).
- **What may be copied out of a job**: `python -m bim.faults RUN/faults.jsonl` gives kind, type, code line and how often, and no word more.
- **The draft and the [status file](run.md#the-status-file)** are passed on, so of a fault of ours they say its type and the thing in hand, never its words. A reason of another kind that holds a path is left out too: a path may hold a person's name (`Told.shared`). The draft's first sheet has one line for all the floors that are lost.
- **What can be promised**: any error that Python raises ends up in the log with its exact line. Not: power gone, or a full disk.

<a id="not-built"></a>
## Not built yet

| What | Where |
|---|---|
| `faults.at` in the loops of the reader and the list | the next piece of W1.567 |
| A limit on memory and time, and where a step was when its time ran out | #577 |
| A fault beside the numbers (a picture, a note) costs that alone. Built for the [pictures beside the workbook](draft.md#on-the-picture) (W1.587) | #585, step 3 |
| A fault at one wall costs that wall alone | #570 |

## Whose fault is it: the AI's answer, or our check

Here types as wide as `KeyError` are caught round our own code (`ask.py: _why`, W1.574), against rule 3. The other places that catch such types each do it round one reading of data that may have any shape: `tests/caught.txt` names them all. An answer of the AI may have any shape, and our check then trips over it. Our check may also have a bug.

```mermaid
flowchart LR
    c["our check trips<br/>over an answer"] --> s{"has the answer the shape<br/>that the check counts on?"}
    s -- "no" --> r["refused, in the same words as ever:<br/>the AI is asked once more"]
    s -- "yes" --> o["a fault of ours: it goes on up.<br/>The AI is not asked again"]
```

Each question hands in its shape (`fits`): a few words of data beside the check, with everything that the check looks at. What is left out there turns a strange answer into a fault of ours. So `tests/test_shapes.py` finds each question in the code and gives its check thousands of odd answers of its shape: it may refuse them, and never trip. A new question without a shape is red. An answer that the check takes is never held against it, so nothing that was good before is refused now.

## For who starts a command by hand

Below a command a stop is raised by its kind. `with faults.command():` round its work ends it with the reason in a line.

## How it stays true

Two tests (W1.575).

- **A list of every place that catches**, `tests/caught.txt`: the file, the function, what it catches, and why: it goes on another way, it adds what it knows, it is a top, it ends a command, or no run comes through it. `tests/test_caught.py` reads the code of the run
  and is red at a place that is not on the list, at a bare `except` and at `from None`. What catches everything must be a top. What catches types as wide as `ValueError` must say round what: data from outside, and never our own code but for the one place [below](#whose-fault-is-it-the-ais-answer-or-our-check). A command's own exit (rule 6) is on the same list.
- **An error planted in any function**, `tests/test_broken.py`: it breaks as the function begins, and the log must have its very line. A lot picks the functions, some of each folder, and its number is printed: `BT_LOT=NUMBER` gives the same ones again, `BT_LOT=all` takes every one. In the ordinary run and on GitHub the commit is the lot, so the same commit gives the same answer twice; with `-m bim` it is a new one each time.
  In CI a whole run with made-up steps: the list, the draft, the BIM model, the run. With `-m bim` the reader too, on two drawn floors.

The command itself is under the log too (`faults.log_to`, round all that `proto/w1451/run.py` does once the run has its folder). What no log can have: an error while the program is still being loaded, or before the run has a folder. There the terminal has it.

## Tests

`tests/test_faults.py`: the kinds, the thing in hand, a step that trips, refuses or is killed, the places that catch everything. `tests/test_run_faults.py`: a fault at each thing the run does for a floor, in two floors at once, in the
sums, in the log itself; each time the other floor's lines are as without it, and the log has the line.

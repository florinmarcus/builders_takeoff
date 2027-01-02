# Measurements: the definition of done, and where each one stands (W1.455)

**What this page is for:** the five rules every measurement keeps, the two ways each job is measured, and an honest table of where each measurement stands. Read it before any measuring work.
Why: [ADR 0213](../../decisions/0213-a-measurement-is-done-by-five-rules-and-measured-two-ways.md). Kept by `tests/test_measurements.py`.

> Where am I: [architecture](../ARCHITECTURE.md) → [the route](bim.md) → **this page**. How each thing is measured: [measuring](measuring.md). How a result is scored: [the eval standard](evals-standard.md).

<a id="five-rules"></a>
## The five rules: the definition of done for a measurement

A **task** is done by the four parts of [the task contract](../../AGENTS.md). One measurement takes several tasks, so a task can be done while the measurement is not.
The [nine principles](../ARCHITECTURE.md#principles) say how the system works; these five say when the product can really measure a thing. All five, or it is "not done".

1. **In the product.** Its code stands in `bim/`. None of it stands in `proto/`.
2. **Any house, nothing by hand.** No set-up written for one house, no step a session does itself.
3. **Into the BIM model.** Its result goes in through the validator, with its source, its basis and its doubts (principles 1, 2 and 4).
4. **Measured both ways.** Compared with the second measurement on the version on `main`, net and gross, and written on a results page.
5. **Merged.** On a branch it does not count.

**How a session works by them.** Whatever is to be measured, a room, a door, a window, an inside or outside wall, a stair or a roof: its row in the table below first. Few pieces open at once, each on a different measurement. No new folder in `proto/`. A row changes in the same commit as the code. A new item on the list gets a row first.
Roofs, stairs and heights that are already built may be brought in; new work on them still waits ([ADR 0212](../../decisions/0212-one-run-with-human-gates-before-more-reading-rules.md)).

## Two ways, and neither sees the other

Both are part of the product, on every job (Florin, 30 Dec 2026). Longer runs and more tokens are accepted.

```mermaid
flowchart LR
    pdf[("the job's drawings")] --> a["1. THE TOOL<br/>code finds, the AI names by id,<br/>code measures; read twice"]
    pdf --> b["2. THE SECOND MEASUREMENT<br/>works as a person with a ruler:<br/>looks, picks points on the drawn lines,<br/>writes its own small sums"]
    a --> bim[("BIM model")] --> list["the list"]
    list --> c{"compare,<br/>line by line"}
    b --> c
    c -- "agree" --> ok["said on the line"]
    c -- "apart" --> d["a doubt, by money:<br/>a question or a mark"]
```

- **It never sees the tool's answer, and uses none of the tool's code**, so a fault in our code cannot repeat in it. It keeps our [measuring rules](measuring.md).
- **It raises a doubt and never changes a number.** The quantity on the list is the BIM model's ([principles 2 and 3](../ARCHITECTURE.md#principles)). A person settles which is right.
- **What it does not catch:** both look at the drawing with the same AI, and both can misread it alike ([a garage height](../results/heights.md#the-wrong-height)). A person catches that.
- **Not built as a part of the product.** Today a session does it by hand for each house, with scripts written for that house, kept in private storage. To build: one written way of working, one fixed shape for its result, and the comparing.

## Where each measurement stands

30 December 2026. **None is done.** The columns are the five rules, the rows every room, wall, opening and quantity we list. `List items` are the names in `bim/joblist/lines.py`.

| Measurement | List items | Code | 1 product | 2 any house | 3 BIM model | 4 both ways | 5 merged | Done | Missing |
|---|---|---|---|---|---|---|---|---|---|
| Floors and ceilings | `FLOOR` `CEILING` `DOORWAY` | `bim/reader/job/`, `bim/joblist/stairs.py`, `proto/w1232/` | no | no | yes | no | yes | no | set-up by hand; scored on known houses after the joined rooms work ([house by house](../results/fresh-measure.md)); a stair comes off a floor where the stairs step was run, by [the single run](run.md#the-stairs-step-w1463) or by hand, always asked about; a sloping ceiling's [cut and heights](bim-model-ceiling.md) are on `main`, not finished: no area, its mark missed, used by nothing |
| Skirting | `PERIMETER` | `bim/joblist/lines.py`, `proto/w1232/` | no | no | yes | no | yes | no | comes from the rooms, as they do |
| Inside walls, length | `INSIDE_WALL` `NEW_LENGTH` | `bim/reader/job/`, `proto/w1232/` | no | no | yes | no | yes | no | set-up by hand; last scored on older code; a type is given by a person and is not read (W1.546), and so is what is new, whose total adds up these lines (W1.589) |
| Inside wall areas | `WALL_GROSS` `WALL_NET` `NEW_GROSS` `NEW_NET` `ROOM_WALLS` `LINING` | `bim/joblist/lines.py`, `proto/w1332/` | no | no | yes | no | yes | no | heights are read by a prototype and put in by hand; under a slope none, as [the cut](bim-model-ceiling.md) is used by nothing |
| Inside doors | `INSIDE_DOOR` | `bim/reader/job/doors.py`, `proto/w1232/doors.py` | no | no | yes | no | yes | no | scored against a count only |
| Windows and outside doors | `WINDOW` `OUTSIDE_DOOR` | `bim/reader/job/openings.py`, `proto/w1232/openings.py` | no | no | yes | no | yes | no | schedule sizes are on a saved branch; [heights off an elevation](heights-off-elevations.md) are on `main`, not finished: the side and its shift by hand, no result on real houses written down, used by nothing |
| Outside walls | `OUTSIDE_WALL` `ROUND` `SHARED_WALL` `SHARED_ROUND` | `bim/reader/job/ring.py`, `proto/w1232/` | no | no | yes | no | yes | no | lengths only, in the draft since W1.516 ([how](run.md#outside-walls-in-the-draft)); a ring that stays open is only added up; a wall shared with a neighbour stands on a line of its own [where a person says so](run-questions.md#a-wall-shared-with-a-neighbour-w1531), else it is counted in, and the line says it; heights are on a saved branch |
| Roofs | none | `bim/reader/job/roof_offer.py`, `proto/w1330/` | no | no | yes | no | yes | no | not on the list |
| Stairs | none | `bim/reader/job/stairs.py`, `bim/reader/job/stair_cut.py`, `proto/w1232/stairs.py` | no | no | no | no | yes | no | not on the list; the BIM model holds only the hole one makes in the floor it is drawn on ([how](quantities.md#stair-opening)); not proven on new houses |

`5 merged` says that a form of it is on `main`. A `yes` under 4 needs a link to its results page in the last column.

## What the test holds, and what it cannot

`tests/test_measurements.py` runs with every push. It refuses: a new folder in `proto/`; product code that imports from `proto/`; an item of the list with no row; "done" with a rule unmet; `yes` under 1 with code outside `bim/`; `yes` under 4 with no results page.
It cannot see whether a house was set up by hand, or whether the two ways were truly blind to each other. The manager checks those two before a merge.

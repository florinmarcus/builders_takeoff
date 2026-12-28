# Results: where the money of a job is (W4.11)

**Nobody has to read this page.** It says how the order of our work was ranked by money ([principle 9](../ARCHITECTURE.md#principles)). The order itself is in the
[work plan](../../requirements/workplan.md#next).

```mermaid
flowchart LR
    c[("our calibrated take-offs<br/>of ten practice jobs")] --> w["quantity x points<br/>for one unit of its kind<br/>(round guesses of size)"]
    w --> s["share of each step<br/>of our work"]
    p["2 published estimates,<br/>by building stage"] -. "roughly agree" .-> s
    r["every weight made up to<br/>3 times bigger or smaller,<br/>1,000 times"] -. "how firm the order is" .-> s
```

## Result (28 Dec 2026)

Per cent of a job's points, the mean over the jobs. "Whole": the five lists that hold every main trade (F-005, F-009, F-011, F-012, F-013).

| What would get a number | Whole jobs | Weights shaken | All ten | Of the lines |
|---|---|---|---|---|
| **rooms and inside doors** (floors, ceilings, skirting, doors): all we list today, at best | 13 | 8 to 17 | 19 | 18 |
| **inside wall areas + wall finishes** (plaster, paint, tiles): need a height | 14 (5 and 9) | 2 to 9, 4 to 14 | 23 | 9 |
| **roof** | 12 | 8 to 17 | 8 | 10 |
| drains, outside works, alterations | 11 | 8 to 14 | 7 | 11 |
| heating, water, waste, electrics | 10 | 8 to 12 | 8 | 11 |
| **floor build-ups**, ground and upper | 9 | 6 to 13 | 7 | 5 |
| **windows and outside doors**, with what goes round them | 8 | 5 to 12 | 4 | 10 |
| **outside wall areas**: need a height, and the windows taken off | 7 | 3 to 11 | 7 | 2 |
| kitchens, bathrooms, fittings | 6 | 4 to 9 | 5 | 9 |
| the rest: stairs, steel, trims | 6 | 5 to 8 | 5 | 10 |
| foundations | 5 | 3 to 8 | 5 | 5 |

- **What needs a wall height is the largest piece we do not give: about a fifth of a whole job.** For the second firm it is over half of both practice jobs.
- Added up on the whole jobs: 13 today at best; 27 with inside wall areas and finishes; 36 with floor build-ups; 51 with windows and outside walls; 63 with the roof.
- Skirting is about 1.

## The small house's questions, by hand

Each question's largest effect on F-007 (quantity it can change x points), by one session: of 23 questions, 11 can each move under half a per cent of the job. Three
of the largest (which finishes, one wall type for each thickness, is it all new) are asked **last** today, because no line of the list moves with them yet (P340).

## What this does not show

- **No prices are in it.** The points are one session's guesses. They rank our own work and are never used in a take-off, a question or a draft.
- **It says what a step could give, not how right it is.** Rooms and doors have not passed their marks; F-002 and F-013 cannot be read at all, so every step
  gives them nothing (P219, P271).
- **The order among roof, outside works, services and floors is not firm.** With outside walls, inside walls and finishes taken apart, the roof comes first most
  often; together the three come first in 9 of 10 shaken runs.
- Site set-up and scaffold, 8 to 11% of the two published estimates, are in no list.
- Only five lists hold every trade. A list with a trade missing makes the others look bigger: a first run on all ten gave walls 28% and first in every run.
  A fresh critic found this, two wrong weights or places, and that one height alone does not give a net outside wall.

Run again: `python -m proto.w411.weigh FOLDER`, with the calibrated take-offs as `FOLDER/<job>.json`, outside git. The published estimates:
[a new house](https://self-build.co.uk/wp-content/uploads/2018/04/Build-It-Sample-Estimate-Assumptions-Cost-Summary.pdf) (2024) and
[an extension](https://www.self-build.co.uk/wp-content/uploads/2017/01/Build-It-Example-Estimate.pdf) (2016).

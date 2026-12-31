# Results: the second blind test, eight new houses nobody had opened (W1.475, 31 Dec 2026)

**Verdict, by the rule fixed before any house was opened: "Not decided."** The first test's rule says the same. New houses: gross 18.3%. The eight known houses of the same kind, run the same way: 3.5%. Nearly all of the gap is two houses that stopped because no scale was found.

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](../design/evals.md#which-jobs-may-we-tune-on) → **this page**. The rule: [the brief](../../requirements/briefs/W1.475.md). Every hash, ruling and slip: [the seals](../../requirements/briefs/W1.475-seals.md). The test before it: [the first blind test](blind-test.md).
> Code tested: `proto/w1451/run.py` at commit dcd6f546, unchanged throughout.

```mermaid
flowchart LR
    s["the score script,<br/>sealed first"] --> m["eight new houses,<br/>measured by an AI,<br/>sealed"] --> r["each run twice,<br/>code frozen,<br/>nobody at the stops"] --> n["18.3% gross,<br/>6 of 8 read whole"]
    k["eight known houses,<br/>run the same way"] --> p["3.5% gross,<br/>8 of 8 read whole"]
    n & p --> v{"the rule"} --> o["not decided"]
```

## The verdict, word for word

> **Not decided.**
>
> - MISSED: gross 18.3%, the mark is at most 10%
> - MISSED: 6 of 8 houses with every floor read, the mark is 7
> - met: silent 0.1% of the true floor, the mark is at most 1%
> - met: gross +14.9 points against the eight known P houses (3.5%), the row asks for 10 or more
> - not met: 5 of 8 houses worse than their middle one (2.8%), the row asks for 7
>
> By the old rule (names, and areas within 5%, against the five known F houses scored anew): **Not decided**. rooms right 63% new, 86% known F; 5 of 8 under the known middle house (86%); the lowest new house 0%. Against their figures in the first test: **Not decided**, the same. rooms right 63% new, 68% known F; 5 of 8 under the known middle house (75%); the lowest new house 0%.
>
> Drawn lines per 100 m2 of floor, the middle house: 6017 new, 1734 known P. Not much thinner: not fewer than half.

The first three lines are the row "It holds on new houses": all three must be met. The next two are the row "It is fitted to the houses we know": both must be met. Neither row is.

## The score

Floor area on the list against our own measure, room by room and by place. The worse of two runs, by gross. A floor that stopped counts as all missed.

**New houses**

| House | Run counted | True m2 | Over | Under | Missed | **Net** | **Gross** | Other run, gross | Silent m2 | Floors read | Lines per 100 m2 | Old rule: right |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P-019 | r1 | 104.0 | 6.0 | 0.0 | 0.0 | +5.7% | 5.8% | 4.6% | 0.0 | 2 of 2 | 6016 | 6 of 7 |
| P-020 | r1 | 83.5 | 0.0 | 0.0 | 83.5 | -100.0% | 100.0% | 100.0% | 0.0 | 0 of 1 | 28765 | 0 of 8 |
| P-021 | r1 | 309.6 | 7.6 | 0.2 | 0.0 | +2.4% | 2.5% | 2.5% | 0.0 | 2 of 2 | 11876 | 16 of 18 |
| P-022 | r1 | 146.8 | 0.0 | 0.0 | 146.8 | -100.0% | 100.0% | 100.0% | 0.0 | 0 of 2 | 8167 | 0 of 13 |
| P-023 | r1 | 200.2 | 8.5 | 0.0 | 0.0 | +4.3% | 4.3% | 4.2% | 1.4 | 2 of 2 | 3774 | 14 of 21 |
| P-024 | r2 | 309.6 | 6.5 | 0.0 | 0.0 | +2.1% | 2.1% | 2.1% | 0.0 | 4 of 4 | 1010 | 14 of 16 |
| P-025 | r1 | 167.3 | 5.8 | 0.4 | 0.0 | +3.3% | 3.7% | 2.0% | 0.0 | 3 of 3 | 4059 | 14 of 19 |
| P-026 | r1 | 147.1 | 0.4 | 0.4 | 3.2 | -2.1% | 2.7% | 2.7% | 0.4 | 2 of 2 | 6019 | 10 of 15 |
| **All eight** | | **1,468.0** | 34.8 | 1.0 | 233.4 | **-13.6%** | **18.3%** | | 1.7 (0.1%) | 6 of 8 houses | | 74 of 117 |

**The eight known P houses, run the same way**

| House | Run counted | True m2 | Over | Under | Missed | **Net** | **Gross** | Other run, gross | Silent m2 | Floors read | Lines per 100 m2 | Old rule: right |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P-003 | r2 | 293.5 | 12.9 | 0.1 | 0.0 | +4.3% | 4.4% | 4.4% | 0.0 | 2 of 2 | 1291 | 29 of 35 |
| P-009 | r1 | 72.9 | 1.8 | 0.0 | 0.0 | +2.4% | 2.5% | 2.5% | 0.0 | 2 of 2 | 5936 | 8 of 10 |
| P-010 | r1 | 194.4 | 5.7 | 0.1 | 0.5 | +2.7% | 3.2% | 3.2% | 0.0 | 3 of 3 | 1660 | 13 of 17 |
| P-011 | r1 | 254.9 | 0.1 | 0.3 | 12.3 | -4.9% | 5.0% | 4.9% | 0.0 | 2 of 2 | 778 | 13 of 13 |
| P-012 | r1 | 91.1 | 2.0 | 0.0 | 0.0 | +2.2% | 2.2% | 2.2% | 0.0 | 2 of 2 | 16315 | 8 of 9 |
| P-014 | r2 | 88.8 | 0.0 | 0.0 | 0.0 | 0.0% | 0.0% | 0.0% | 0.0 | 1 of 1 | 1808 | 4 of 4 |
| P-015 | r2 | 173.0 | 5.9 | 0.2 | 0.0 | +3.3% | 3.5% | 3.5% | 0.0 | 2 of 2 | 4027 | 9 of 10 |
| P-017 | r1 | 39.3 | 0.1 | 0.0 | 0.0 | +0.3% | 0.3% | 0.0% | 0.0 | 1 of 1 | 1189 | 4 of 4 |
| **All eight** | | **1,207.9** | 28.5 | 0.7 | 12.8 | **+1.3%** | **3.5%** | | 0.0 | 8 of 8 houses | | 88 of 102 |

- **For information only: the six new houses that were read** give net +2.5%, gross 3.1%, on 1,237.7 m2. Leaving out the two that stopped is a choice made after the result, so it is no verdict and no proof.
- The five known F houses, from saved readings, for the old rule's line: net +3.1%, gross 3.7%, 119 of 139 rooms right.

## The causes, by house

Houses where the cause makes 0.25 m2 or more, and its m2.

| Cause | New: houses | m2 | Known P: houses | m2 |
|---|---|---|---|---|
| **No scale found, the floor stopped** | 2: P-020, P-022 | **230.3** | 0 | 0 |
| **Stair counted as floor** | 5: P-019, P-021, P-023, P-024, P-025 | 20.3 | 5: P-003, P-009, P-010, P-012, P-015 | 23.8 |
| Void counted as floor | 2: P-021, P-023 | 9.2 | 0 | 0 |
| Boxing or a dead space counted as floor | 3: P-023, P-024, P-026 | 3.8 | not told apart, in "other" | |
| Room missed | 1: P-026 | 3.2 | 2: P-010, P-011 | 12.8 |
| Other, mostly outlines | 4: P-021, P-024, P-025, P-026 | 2.5 | 3: P-003, P-010, P-011 | 5.4 |
| **All that is off** | | **269.2** | | **42.0** |

- Two spaces run together: P-019 alone, one row, with 3.0 m2 in the wrong room. Those m2 are in no line above.
- On P-026 and P-011 the room missed is one thing: a landing held in one space with a void, and taken out whole. The draft names it as not counted.
- Counted by the scorer beside the sealed script. For the new houses by the measure's own outlines of stairs, voids and dead spaces. The reference of the known houses has none, so there "stair" is by the question on the line, and may hold a little else.
- Every stair and void row carries a question. The tool leans to too much floor, and says so.

## The two houses with no scale

Both say 1:100 on the sheet. In each case the run would not take it, asked, and nobody was there to answer.

| Floor | What the run said | What is proved | What is not |
|---|---|---|---|
| P-020 | the scale bar says 1:92.9 | **Our reading of the bar is wrong.** `scale_bars` (`bim/reader/job/scale_check.py`) measures between the middles of the numbers: "0" to "5M" is 53.81 mm, so 1:92.9. On this sheet the numbers stand beside their marks. The bar itself is 50.04 mm for 5 m: 1:100 | how many other sheets letter their bar so |
| P-022, ground | at 1:100 its 6 doors would be half as wide as a door | **The six are no doors.** By their places on the plan they are round corners of two sofas and a desk chair, 0.32 to 0.40 m. The real doors, drawn with dashed curves, were not found | |
| P-022, first | 3 printed lengths say 1:96.7 | The sheet is not at a true 1:100: 19 printed lengths prove 1:98.69 to the measurer | why the 3 lengths we used give 1:96.7 |

This is the largest cause by far, and on two houses only. By the brief's rule a cause is a ticket when three houses show it, so the scale is none. It cost 86% of all the m2 that are off on the new houses all the same.

## Every silent m2

A fault of over 5% on a line with no question about size, extent or what the space is.

| House | Floor | Ours > true | Off, m2 | What |
|---|---|---|---|---|
| P-023 | 1 | R6 > G6 | 0.30 | boxing |
| P-023 | 2 | R15 > F9 | 0.33 | boxing |
| P-023 | 2 | R16 > F6 | 0.37 | boxing |
| P-023 | 2 | R18 > F4 | 0.36 | boxing |
| P-026 | 2 | R16 > F10 | 0.28 | boxing |
| P-026 | 2 | R18 > F8 | 0.07 | outline, too small |
| **New** | | | **1.7** | |
| **Known P** | | | **0** | |

A floor that stopped is never silent, by the rule: the draft says that it was not measured. So the low figure says nothing good of P-020 and P-022.

## How it was run

- **Houses**: P-019 to P-026, the first eight, none left out. All measured, nothing marked as not measurable.
- **Runs**: 32 whole runs, two a house, 0 crashed, none run again. 06:58 to 07:57 UTC. The account's weekly use went from 0% to 3%.
- **The help the tool got**: the page of each floor, as the measurer named it, and a box round each plan, drawn by the runner. "Yes" wherever the run showed a scale of its own. No scale, no answer about a space, no answer to a doubt. So finding the right sheet was not tested, and a person at the stops was not either.
- **The order**: the new houses first, the known ones after, by Florin's word. The new houses' figures came out the same in both scorings.
- **Checked**: every file against its hash before it was scored; the net of each new house worked out a second way without the script.

**Slips, none of which moved a number:**
- On three second runs (P-022, P-023, P-025) the runner wrote the answer to stop 1 up to 1.6 minutes before its question.
- The script's warning "the two runs hold the same reading" can be a false alarm. Known before the seal was pushed; it did not come up.
- The runner was told which building to take on P-014, and to put one box round both on P-003 and on P-020, as the measures hold them.
- After the first scoring the scorer called the six doors of P-022 "not proved". They are proved since, as above.

## What it does not show

- **What a person at the stops would have made of it.** They could have given both scales. The test says nothing of the result then.
- **That the truth is right.** Both measures are an AI's, and no person's. The new one had no second look; the known houses' one is older, by another session, and may read a small rule another way.
- **How it reads a firm's building drawings.** Planning drawings hold about a third of the detail.
- **Anything but floors**: no doors, walls, ceilings, windows, names or money.
- Not run: the reading with another AI, a third run of any house, or P-022's other sheet at a true 1:100.

**The scorer's doubts:**
- "Not decided" is not "nearly holds". Two marks of the first row are missed clearly. The second row fails on the count of houses alone, 5 where 7 are asked. P-026 (2.7%) is just under the middle known house (2.8%); with it the count would be 6.
- The known houses' scales were mended after the first test. So 0 stops of 8 there and 2 of 8 here is what being fitted would look like, for the scale. Two houses are too few to prove it.
- The silent m2 rest almost wholly on one reading of a rule: boxing behind a toilet, drawn as a low line, is no floor. [How we measure](../design/measuring.md) does not say it.
- "Lines per 100 m2" is a rough number. P-020's are mostly roof hatching in the box. The known P houses' middle is 1,734 here, by the boxes the runner drew; the 1,792 in the seals was counted before the runs, by the older set-ups' boxes. Either way the answer is the same.
- Eight houses are few: each is 12 points of the count.

## What follows

- P-019 to P-026 are known houses now ([which jobs may we tune on](../design/evals.md#which-jobs-may-we-tune-on)).
- P-027 to P-029 stay shut. Three are too few for a third test: it needs at least six that fit.
- By the rule of three houses, new and known counted together, three causes may become tickets: the stair counted as floor (10 houses, 44.1 m2); boxing or a dead space counted as floor (3 new houses, 3.8 m2; not counted on the known ones);
  and a room missed (3 houses, 16.0 m2, of which 15.2 m2 is a landing taken out whole with a void, on two of them). The manager decides, and on the scale too.
- **Decided with Florin, 31 Dec 2026:** the scale is a ticket all the same, for its m2 ([#420](https://github.com/florinmarcus/builders_takeoff/issues/420)); the stair is one ([#421](https://github.com/florinmarcus/builders_takeoff/issues/421)); the landing is added to the open ticket on lost landings ([#328](https://github.com/florinmarcus/builders_takeoff/issues/328)). Boxing has none.

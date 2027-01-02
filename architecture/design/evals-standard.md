# Evals standard: is the output better? (W1.269)

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. How to score any result: [what we measure](#what-we-measure). The standard and its five steps are Florin's
> ([ADR 0118](../../decisions/0118-a-reader-change-is-compared-by-job.md)); parts of steps 1, 3 and 5 are changed by the manager ([ADR 0120](../../decisions/0120-holes-closed-in-the-reader-comparison.md)). Step 4's tool:
> [evals.md](evals.md#reader-compare).

**Tests prove the code runs. Evals prove the output is better.** A change to a prompt, a model setting, a tool, a reading step or a
rule needs both. Identical output needs no eval: show that it is identical.

## What we measure

This is how we score: the metrics (each metric below) and the methodology for every evaluation. It is the eval standard for "how do we score?", "how accurate is it?", "how we measure accuracy" and "is it overfitted?".
How a thing is measured on a drawing is another page: [measuring](measuring.md).

**The amount comes first, and always as two numbers: net and gross.** The same for rooms, walls, roofs, doors and every line of a draft ([ADR 0153](../../decisions/0153-score-amounts-net-and-gross.md)).
**Nothing else is a score:** no share of items within 10%, as headline, target or mark ([ADR 0262](../../decisions/0262-scores-are-net-and-gross-alone.md)).

```mermaid
flowchart LR
    t["the true amount,<br/>item by item"] --> c{"ours beside it"}
    o["ours"] --> c
    c --> over["OVER: ours is larger,<br/>or there is no such item"]
    c --> under["UNDER: ours is smaller"]
    c --> miss["MISSED: we have none"]
    over & under & miss --> net["NET = over - under - missed<br/>how wrong the total is"]
    over & under & miss --> gross["GROSS = over + under + missed<br/>nothing cancels: luck shows"]
```

Both as a share of the true amount. One room 5 m2 too large and one 5 m2 too small: net 0, gross 10.

| Net | Gross | It means |
|---|---|---|
| small | small | good |
| small | large | **luck**: the total is right, its parts are not |
| large | about the same size | one way only: look for one cause |

**One principle, three kinds of result:**

| Kind | Such as | Over, under, missed | Beside it |
|---|---|---|---|
| **measured** | floor, wall and roof areas; wall and skirting lengths | in m2 or m | the silent part of the gross |
| **counted** | doors, windows, stairs | over: one that is not there. Missed: one we do not have. Net and gross in number | the silent part of the gross |
| **read** | a room's name, a printed size, a height, a material | none: it is right or wrong, never "nearly" | scored **apart**, never mixed into the amount |

**The rules that go with it:**

1. A net is never given without its gross.
2. Always tell **the silent part of the gross**, wrong with no question: a fault we ask about costs a minute, a silent one goes into the price.
3. Count the items over and under. Nearly all one way: probably one fault, not chance.
4. Never add units together: m2 with m2, m with m, doors with doors. Only money joins them ([principle 9](../ARCHITECTURE.md#principles)).
5. **The house is the unit.** Rooms of one house go wrong together. Show every house, then the total. With five to eight houses only a large difference shows.
6. Known and new houses apart: much worse on new ones is overfitting, and only a blind test can show it. New houses are told in two parts, always together: did it run, and how right it is where it ran ([below](#a-blind-set)).
7. Two spaces run together: one row against the sum of its rooms, and beside it the m2 that stand in the wrong room.
8. Our own outline is scored, never a printed area we copied, and scored [against our own measure](#what-we-compare-with).

<a id="what-we-compare-with"></a>
**What we compare with: our own independent measure, never the number printed on the drawing** ([ADR 0160](../../decisions/0160-our-own-measure-is-the-reference-not-the-print.md)).

```mermaid
flowchart LR
    pe["1. a person looked at the<br/>outline on the drawing"] --> ref{"the reference"}
    ai["2. our own fresh measure:<br/>an AI, by our measuring rules,<br/>made without sight of ours"] --> ref
    pr["the area printed<br/>on the drawing"] -. "a check: more than 5% off,<br/>someone looks" .-> ref
    ref --> sc["net and gross"]
```

- The drawing reader's own number is never its own reference. A fresh measure is made without sight of it.
- **A job the tool has never read** is measured before the run, by a session that builds nothing. The builders do not see the measure; its hash stands on the ticket. No more than that.
- **A known job** needs no seal. The [replay](evals.md#replay) names the rooms that moved, not whether they are right: a moved room is held against a measure, made then if missing, without sight of ours. What a replay cannot play (a prompt, pictures, the AI's version) needs fresh readings, scored against a measure ([ADR 0257](../../decisions/0257-measured-before-the-run-for-new-jobs-only.md)).
- What cannot be measured off the lines is read off the sheet: a name, a height, a level, a material.
- When a reference is put right, the old and the new count are both shown: a better reference is not a better reader.
- Not built: `evals.reader_compare` still holds a room against its printed area (P630).

No pass mark is set here: the brief sets it before the work. The tool that prints them for the floor of rooms: [the table by house](evals-by-house.md); for [walls](evals-by-house.md#walls-metre-by-metre) and [doors](evals-by-house.md#doors-one-by-one) there is one each. The first table made this way: [the blind test](../results/blind-test.md#in-square-metres).

## The five steps

Cheapest first. Stop at the first failure.

```mermaid
flowchart LR
    s1["1. count the problem:<br/>jobs, floors"] --> s2["2. small made-up<br/>drawings"]
    s2 -->|"all pass"| s3["3. three real floors,<br/>three jobs"]
    s3 -->|"no loss in<br/>both readings"| s4["4. all known floors,<br/>two readings a side"]
    s4 -->|"milestones only"| s5["5. a job never seen,<br/>mark set beforehand"]
```

| Step | What | Stop when |
|---|---|---|
| 1. Before building | Count the jobs and floors that have this problem. State the general problem. One job only: allowed, labelled "helps one job only" | no floor has it |
| 2. Small made-up drawings | The fix works, and stays quiet where it must not act | any case fails |
| 3. Three real floors, three different jobs | One with the problem, two without, by a rule set in the brief | a loss, or a new one wrong with no flag, in both readings |
| 4. All known floors, two readings a side | The gross of each house and its silent part, old beside new: [better, worse, not proven](#better-or-worse) | worse, or no gain |
| 5. A job never seen | Against its own mark, set beforehand, not by the tool. Milestones only: a job is unseen once. Never the locked holdout | the mark is missed |

**A missed mark is looked at by Florin before the piece is stopped**: the failing cases as pictures, to see whether the error is ours or the count's ([how](loop.md#florin-looks-first)).

A fix that helps no second job is never "better". Each try on the same floors is counted (`--try`).

## The two measures

<a id="a-blind-set"></a>
**A set the tool had never read is told in two parts, always together** ([ADR 0263](../../decisions/0263-a-blind-set-is-told-in-two-parts.md)):

1. **Did it run?** Floors and houses read, of all; each that failed by name, with its m2 and why. A floor whose outline a person rightly called wrong has no draft: it stands here too.
2. **How right is it where it ran?** Net, gross and the silent part, on the floors that gave a draft. A floor read badly has run, and stays in, however far off.

**It gets two scores, and known houses beside it** ([ADR 0268](../../decisions/0268-two-scores-for-a-blind-set-and-known-houses-beside-it.md)). Each is told in both parts:

- **The tool alone** is the blind score. **With a person's answers** stands beside it, with how many questions it took and how many minutes. One reading serves both: the answers are laid on the saved reading. Only a stop that asks for another reading, as a new scale does, costs one; it is counted.
- **The answers** come from a session that has not seen our measure and did not write the code: from the sheets alone, the biggest money first, and "I do not know" where a sheet does not say. Only for blind sets and before a pilot.
- **Known houses are read anew beside it**, the same version, the same way, the same day, so that a worse reading is not taken for a harder house.

<a id="better-or-worse"></a>
**Is a change better?** The gross of each house, old beside new, and its silent part ([ADR 0262](../../decisions/0262-scores-are-net-and-gross-alone.md)).

**Each kind of quantity by itself:** floor better and inside walls worse are two verdicts, never one. Here a floor that stops, or is not read, counts as all missed: else a change that makes hard floors stop would look better.

A house **moves** when its gross, or the silent part, changes by more than the noise. Saved answers played back: every move is our code's, and under 0.1 m2 or 0.1 m on a house is no move. Fresh readings, two a side: the noise is what the two readings of one side differ, the larger of the two sides.

| Verdict | When |
|---|---|
| **worse**, any one is enough | the gross of all houses together goes up by more than the noise; the silent part of all together goes up by more than the noise; a house under 10% gross goes over 10%; a floor that ran does not run |
| **better**, both are needed | none of the above; the gross of all together goes down by more than the noise, on two houses or more, also if some house goes up |
| **not proven** | all else, with the reason: one house only, or nothing moved |

**By the overall gain** ([ADR 0270](../../decisions/0270-a-change-is-taken-by-its-overall-gain.md)): it is told both ways, all m2 together and how many houses got better and worse; where the two disagree, the architect decides. A house that got worse is always named to Florin, with its m2 and why, as a ticket or a known limit. All this is for a change meant to move numbers: one meant to move nothing may differ nowhere. `verdict` in `evals/net_gross.py` still prints the older, stricter verdict, until W1.577.

**How to get the table today:** for the floor of rooms, [`evals/net_gross.py`](evals-by-house.md); for walls `evals/net_gross_walls.py`, for doors `evals/net_gross_doors.py`. The [replay](evals.md#replay) names what moved; the scoring session, which writes no code, lays it beside our own measure and makes the table by house.

**A change meant to refuse** ("this drawing is not supported", #597) is neither of the two: a floor that stops would always read "worse". It is told by counts: of the floors over 10% gross, how many it refuses; of those under 10%, how many it loses, each by name; and net and gross of what still runs, with the m2 left. The architect rules on it until Florin has agreed.

`evals.reader_compare` still prints the two older measures below. They are no verdict any more (P1461):

- **McNemar.** b = items only the NEW version passes. c = items only the OLD version passes. The rest say nothing.
  p: how often a split this uneven comes by luck.
- **Bootstrap.** Redraw the results 2,000 times and take the mean difference. The margin is the middle 95%. Whole jobs
  first, then floors within them: rooms on one floor rise and fall together.

## What fools us

| Noise | What it is | What we do |
|---|---|---|
| Input | these floors, not others | margin over whole jobs; a job never seen |
| Model | the AI answers differently each time | two readings a side; flips are counted |
| Judge | the count we score against is wrong here and there | see below |
| Judge bias | the count is wrong the same way each time | see below |

<a id="how-far-we-trust-the-count"></a>
Our judge is **an AI count that no person has checked**. Tested with planted mistakes: a second AI caught 49 and 52 of 54, and found 0.6% of the real count wrong, all in one job.
The drawing reader misses the same ones, so nothing had shown it ([the result](../results/evals.md#how-far-we-trust-the-count)).
**A person's look has begun (29 Dec):** Florin checked ten rooms drawn by lot from one known house: all ten outlines right by our [measuring rules](measuring.md), and one area printed on the drawing
that took in the stair, which our outline does not. The same day nine room outlines on six other houses: all nine right, and six of their nine printed areas more than 5% off. A look, not a proof;
from it comes [what we compare with](#what-we-compare-with).

## Rules

1. An example is not the rule.
2. One change at a time.
3. Report where it got worse.
4. A few outputs read by a person are a look, not a proof.
5. Name the eval and the decision rule before the change, and never move them after.
6. To evaluate a change, an amount is reported net and gross, names apart: [what we measure](#what-we-measure).

## The report

First, by house: net, gross and the silent part, old beside new. `evals.reader_compare` prints, for each piece:

```
Floors:              compared, with items; missing
Change, try:         what; which try
Inputs, b / c / p:   how many, seen or unseen; only new passes, only old, McNemar p
Gain and 95% margin: in points of the pass rate
Flips:               between readings of the same version
Wrong with no flag:  of how many that could be checked
Where it got worse:  every floor; fewer sure
Verdict:             better, worse, or not proven, with the reason
```

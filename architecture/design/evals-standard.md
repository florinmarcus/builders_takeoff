# Evals standard: is the output better? (W1.269)

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. How to score any result: [what we measure](#what-we-measure). The standard and its five steps are Florin's
> ([ADR 0118](../../decisions/0118-a-reader-change-is-compared-by-job.md)); parts of steps 1, 3 and 5 are changed by the manager ([ADR 0120](../../decisions/0120-holes-closed-in-the-reader-comparison.md)). After the last step, the result is [saved](#save-it). Step 4's tool:
> [evals.md](evals.md#reader-compare).

**Tests prove the code runs. Evals prove the output is better.** A change to a prompt, a model setting, a tool, a reading step or a
rule needs both. Identical output needs no eval: show that it is identical.

## What we measure

This is how we score: the metrics (each metric below) and the methodology for every evaluation. It is the eval standard for "how do we score?", "how accurate is it?", "how we measure accuracy" and "is it overfitted?".
How a thing is measured on a drawing is another page: [measuring](measuring.md).

**The amount comes first, and always as two numbers: net and gross.** The same for rooms, walls, roofs, doors and every line of a draft ([ADR 0153](../../decisions/0153-score-amounts-net-and-gross.md)).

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
| **measured** | floor, wall and roof areas; wall and skirting lengths | in m2 or m | items within 10% (the headline share), within 5% |
| **counted** | doors, windows, stairs | over: one that is not there. Missed: one we do not have. Net and gross in number | found in the right place |
| **read** | a room's name, a printed size, a height, a material | none: it is right or wrong, never "nearly" | scored **apart**, never mixed into the amount |

**The rules that go with it:**

1. A net is never given without its gross.
2. Always count **wrong with no question**: a fault we ask about costs a minute, a silent one goes into the price.
3. Count the items over and under. Nearly all one way: probably one fault, not chance.
4. Never add units together: m2 with m2, m with m, doors with doors. Only money joins them ([principle 9](../ARCHITECTURE.md#principles)).
5. **The house is the unit.** Rooms of one house go wrong together. Show every house, then the total. With five to eight houses only a large difference shows.
6. Known and new houses apart: much worse on new ones is overfitting, and only a blind test can show it. A house we could not read counts as all missed, never left out.
7. Two spaces run together: one row against the sum of its rooms, and beside it the m2 that stand in the wrong room.
8. Our own outline is scored, never a printed area we copied, and scored [against our own measure](#what-we-compare-with).

<a id="what-we-compare-with"></a>
**What we compare with: our own independent measure, never the number printed on the drawing** ([ADR 0160](../../decisions/0160-our-own-measure-is-the-reference-not-the-print.md)).

```mermaid
flowchart LR
    pe["1. a person looked at the<br/>outline on the drawing"] --> ref{"the reference"}
    ai["2. our own fresh measure:<br/>an AI, by our measuring rules,<br/>blind, sealed first"] --> ref
    pr["the area printed<br/>on the drawing"] -. "a check: more than 5% off,<br/>someone looks" .-> ref
    ref --> sc["net and gross"]
```

- The drawing reader's own number is never its own reference. A fresh measure is made without sight of it.
- What cannot be measured off the lines is read off the sheet: a name, a height, a level, a material.
- When a reference is put right, the old and the new count are both shown: a better reference is not a better reader.
- Not built: `evals.reader_compare` still holds a room against its printed area (P630).

No pass mark is set here: the brief sets it before the work. Not built: no scorer in `evals/` gives net and gross yet (P531); the history only checks and keeps them. The first table made this way: [the blind test](../results/blind-test.md#in-square-metres).

## The five steps

Cheapest first. Stop at the first failure. However it ends, what was measured is [saved](#save-it).

```mermaid
flowchart LR
    s1["1. count the problem:<br/>jobs, floors"] --> s2["2. small made-up<br/>drawings"]
    s2 -->|"all pass"| s3["3. three real floors,<br/>three jobs"]
    s3 -->|"no loss in<br/>both readings"| s4["4. all known floors,<br/>two readings a side"]
    s4 -->|"milestones only"| s5["5. a job never seen,<br/>mark set beforehand"]
    s4 & s5 -->|"better, worse<br/>or not proven"| sv[("save it:<br/>evals/history.csv,<br/>the trend page")]
```

| Step | What | Stop when |
|---|---|---|
| 1. Before building | Count the jobs and floors that have this problem. State the general problem. One job only: allowed, labelled "helps one job only" | no floor has it |
| 2. Small made-up drawings | The fix works, and stays quiet where it must not act | any case fails |
| 3. Three real floors, three different jobs | One with the problem, two without, by a rule set in the brief | a loss, or a new one wrong with no flag, in both readings |
| 4. All known floors, two readings a side | `python -m evals.reader_compare` | worse, or no gain |
| 5. A job never seen | Against its own mark, set beforehand, not by the tool. Milestones only: a job is unseen once. Never the locked holdout | the mark is missed |

**A missed mark is looked at by Florin before the piece is stopped**: the failing cases as pictures, to see whether the error is ours or the count's ([how](loop.md#florin-looks-first)).

A fix that helps no second job is never "better". Each try on the same floors is counted (`--try`).

<a id="save-it"></a>
## Then save it

Florin, 29 Dec 2026: every measurement is kept in git, so that trends can be compared ([ADR 0181](../../decisions/0181-every-measurement-is-saved-in-git.md)). **A result that is not in the table is not reported.**

```mermaid
flowchart LR
    sc["whoever scored:<br/>its rows, by the scorer"] --> add{"python -m<br/>evals.history add"}
    add -- "refused, with<br/>every reason" --> sc
    add --> t[("evals/history.csv<br/>append only")] --> pg["python -m<br/>evals.history page"] --> tr["results/trend.md"]
    tr --> m{"is the scored<br/>piece merged?"}
    m -- yes --> pr["with that piece's<br/>pull request"]
    m -- "no, or it was<br/>on main already" --> mp["with the manager's next<br/>pull request of pages"]
```

- **What**: every amount measured of the drawing reader on real houses: better, worse or not proven, and a run that stopped (100% missed). By floor and by type: rooms, walls, lining, doors, windows, ceilings, openings. A sealed measuring nobody scored yet gets a row too, with no number, so that the page says so.
- **Both ways**: once with what the list left empty counted as wrong, once with it left out; and for floors, the reader's rooms and the list's lines apart.
- **Public houses**: hand them in by house and floor like the others; [git gets their groups only](evals.md#public-houses).
- **Which reading**: both, by floor; the page shows the one that is worse for the whole house.
- **Who**: whoever scores makes the rows, by the scorer, never by hand. The row says whether the version was in `main` when it was scored: `yes` or `no`. It stays so: an old row is never changed. A wrong one is [put right by a new row that names it](evals.md#put-right).
- **How it is read**: [the trend](../results/trend.md); the columns and what is refused: [the history](evals.md#history).

## The two measures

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
7. A result is [saved](#save-it) before it is reported.

## The report

`evals.reader_compare` prints, with a verdict for each piece:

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

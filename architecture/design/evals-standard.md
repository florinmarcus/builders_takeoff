# Evals standard: is the output better? (W1.269)

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. The standard and its five steps are Florin's
> ([ADR 0118](../../decisions/0118-a-reader-change-is-compared-by-job.md)); parts of steps 1, 3 and 5 are changed by the manager ([ADR 0120](../../decisions/0120-holes-closed-in-the-reader-comparison.md)). Step 4's tool:
> [evals.md](evals.md#reader-compare).

**Tests prove the code runs. Evals prove the output is better.** A change to a prompt, a model setting, a tool, a reading step or a
rule needs both. Identical output needs no eval: show that it is identical.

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
| 4. All known floors, two readings a side | `python -m evals.reader_compare` | worse, or no gain |
| 5. A job never seen | Against its own mark, set beforehand, not by the tool. Milestones only: a job is unseen once. Never the locked holdout | the mark is missed |

A fix that helps no second job is never "better". Each try on the same floors is counted (`--try`).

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
**A sample checked by a person waits for Florin:** 6 floors, 221 rooms and doors.

## Rules

1. An example is not the rule.
2. One change at a time.
3. Report where it got worse.
4. A few outputs read by a person are a look, not a proof.
5. Name the eval and the decision rule before the change, and never move them after.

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

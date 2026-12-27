# Evals standard: is the output better? (W1.269)

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. The standard is Florin's, with the five steps
> he said yes to on 27 Dec 2026 ([ADR 0118](../../decisions/0118-a-reader-change-is-compared-by-job.md)). The tool for step 4:
> [evals.md](evals.md#reader-compare).

**Tests prove the code runs. Evals prove the output is better.** A change to a prompt, a model setting, a tool, a reading step or a
rule needs both. Identical output needs no eval: show that it is identical.

## The five steps

Cheapest first. Stop at the first failure.

```mermaid
flowchart LR
    s1["1. count the problem:<br/>jobs, floors"] -->|"two jobs or more,<br/>or a serious fault"| s2["2. small made-up<br/>drawings"]
    s2 -->|"all pass"| s3["3. three real floors,<br/>three jobs"]
    s3 -->|"nothing worse"| s4["4. all known floors,<br/>two readings a side"]
    s4 -->|"milestones only"| s5["5. a job never seen,<br/>mark set beforehand"]
```

| Step | What | Stop when |
|---|---|---|
| 1. Before building | Count the jobs and floors that have this problem. State the general problem, not the example | only one job has it, unless the fault is serious (wrong with no flag, or a crash) |
| 2. Small made-up drawings | The fix works, and stays quiet where it must not act | any case fails |
| 3. Three real floors, three different jobs | One with the problem, two without | anything gets worse |
| 4. All known floors, two readings a side | `python -m evals.reader_compare` | harm, or no gain |
| 5. A job never seen | Against a mark set beforehand. Milestones only: a job is unseen once. The locked holdout is not used for this | the mark is missed |

A fix built on one job must also help on a different job. Else say "helps one job only", and never "better".

## The two measures

- **McNemar.** b = items only the NEW version passes. c = items only the OLD version passes. Items both pass or both fail say nothing.
  p: how often a split this uneven comes by luck.
- **Bootstrap.** Redraw the results 2,000 times and take the mean difference each time. The margin is the middle 95% of them. Groups
  first: whole jobs, then floors within them, because rooms on one floor rise and fall together.

## What fools us

| Noise | What it is | What we do |
|---|---|---|
| Input | these floors, not others | margin over whole jobs; a job never seen |
| Model | the AI answers differently each time | two readings a side; flips are counted |
| Judge | the count we score against is wrong here and there | see below |
| Judge bias | the count is wrong the same way each time | see below |

Our judge is **an AI count that no person has checked**. Two things would show how far to trust it: plant known mistakes in it and see
if they are found, and have a person check a sample. **Neither is done yet.**

## Rules

1. An example is not the rule.
2. One change at a time.
3. Report where it got worse.
4. A few outputs read by a person are a look, not a proof.
5. Name the eval and the decision rule before the change, and never move them after.

## The report

`evals.reader_compare` prints it in this order:

```
Change:              what was changed, in a few words
Inputs:              how many, what kinds, seen or unseen
b / c / p:           only new passes, only old passes, McNemar p
Gain and 95% margin: in points of the pass rate
Flips:               between readings of the same version
Where it got worse:  every floor
Verdict:             better, worse, or not proven, with the reason
```

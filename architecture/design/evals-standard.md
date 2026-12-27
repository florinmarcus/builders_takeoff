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

Our judge is **an AI count that no person has checked**. Two things show how far to trust it: mistakes planted in it, to see if they are
found, and a sample checked by a person. The first is done (W1.270). **The second waits for Florin**: 6 floors, 221 rooms and doors.

<a id="how-far-we-trust-the-count"></a>
### How far we trust the count (W1.270, 27 Dec 2026)

```mermaid
flowchart LR
    count[("AI count,<br/>frozen")] --> copy["copy with<br/>54 planted mistakes<br/>(code, fixed seed)"] --> check["checker: a fresh AI session,<br/>the plan and the lists only"]
    count --> check --> code["code: caught,<br/>missed, false alarm"]
    check -->|"alarms on the<br/>real count"| second["second session:<br/>which of two<br/>statements is right"] --> look["developer looks<br/>at each"] --> again["scores with the mistakes<br/>put right (a scratch copy)"]
```

**Is the checker any good?** 8 floors of 8 jobs, 9 kinds of mistake, two runs. Mark: 80% caught in each run, at most 5 false alarms for
100 items. **Met.**

| Planted | Run 1 | Run 2 |
|---|---|---|
| Clear ones caught, of 36 | 33 | 35 |
| Subtle ones caught, of 18 | 16 | 17 |
| All caught, of 54 | 49 (91%) | 52 (96%) |
| of these, the right kind named | 47 | 49 |
| False alarms, on 616 items listed | 1 | 1 |

Missed in run 1: 2 of 6 missing rooms, 2 of 6 missing doors, 1 of 6 pairs of rooms made one. In run 2: 1 missing room, 1 pair made one.
Every mark too many, moved mark and wrong width was caught. **What is not on the list is harder to see than what is wrong on it.** One big missing
room was named in both runs, but pointed to more than 1 m from the planted place: by the rule it is a miss, and the one false alarm.

**What is wrong in the real count?** One run on each of 20 floors of 9 jobs, 896 rooms and doors: 6 alarms. 5 confirmed (0.6%), 1 not settled: the
second session said no, the developer yes. The 5 are all in one job, one mistake repeated; no room is wrong. Which they are is not written
here until Florin has done his sample.

**Do our results move?** Rooms: no. Inside doors, 18 floors of 8 jobs, two readings, before and after the 5 are put right:

| Inside doors | All: before | All: after | That one job: before | after |
|---|---|---|---|---|
| Found in the right wall | 79.7% / 80.0% | 78.5% / 78.8% | 88.5% / 86.5% | 85.6% / 83.7% |
| Printed width within 10% | 75.6% / 75.6% | 74.3% / 74.3% | 90.8% / 90.8% | 87.7% / 87.7% |

We lose 5 places in each reading and gain none: **the drawing reader misses the same 5, so nothing showed it.** This is the shared mistake we
feared. Mark: at most 2% wrong (met), and no result moves more than 2 points (met for all jobs together, **missed for that one job**, 2.8 to
3.1 points). By the rule fixed beforehand the manager decides if the count is corrected, with a new freeze (P309).

**What this cannot show.** The checker, the count, the second session and the drawing reader are the same AI. A mistake they all make stays unseen, and
planted mistakes are ours, not the AI's own. 91% to 96% is for mistakes like the planted ones. B-002 has no current reading, and one floor of F-002 has
door scores for one reading only: both are checked, neither is in the score table. No floor was fresh.

**What went wrong on the way.** A first round of all 36 sessions was set aside before any alarm was read: file names were not given, so 26 sessions had not
opened every door schedule. Its result, matched later: 50 and 48 of 54 caught, 3 of 6 wrong widths missed, the same 6 alarms on the real
count, and 3 width alarms guessed from the plan that no session raised once it had the schedule. In the planting, 4 of the 54 were no mistake by the counting
rules and were drawn again before any run.

**Code:** `proto/w1270/` (`plant.py`, `match.py`, two prompts). **Tests:** `tests/test_planted_mistakes.py`. Rules and marks: [brief](../../requirements/briefs/W1.270.md).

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

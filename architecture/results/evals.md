# Results: how we score

**Nobody has to read this page.** It keeps what each run found, as written on the day. No rule lives only here: the rules are on the
[evals page](../design/evals.md). What is open is in the [parking lot](../../requirements/parking-lot.md).

<a id="how-far-we-trust-the-count"></a>
## How far we trust the count (W1.270, 27 Dec 2026)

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

<a id="two-verdict-rules"></a>
**Two verdict rules on made-up changes** (`python -m evals.reader_rules_sim`, fixed seed, about a minute). Today's rule against a count of jobs: better when 3 or more jobs go up and none down, worse
when 3 or more go down and none up. Which one we use is open, for Florin (P311). Each touched job moves by a clump of 1 to 7 rooms on one floor: "does nothing" up or down alike, "good" up 9 times in 10,
"bad" down 9 times in 10. Saved: the AI's saved answers on both sides. Fresh: the AI asked again, 5% of rooms differ between two readings. 500 changes a cell; luck moves a number near 5% by 2 points, one near 50% by 4.
**Silent errors are left out:** the made-up changes hold none, so "worse" here comes from McNemar and the margin only. In use, "worse" is said more often than this table shows.

| Jobs touched: a third / half / all | Today, saved | Count of jobs, saved | Today, fresh | Count of jobs, fresh |
|---|---|---|---|---|
| does nothing, called better | 1 / 1 / 1% | 5 / 6 / 0% | 2 / 1 / 1% | 5 / 3 / 0% |
| does nothing, called worse | 20 / 21 / 27% | 5 / 5 / 0% | 13 / 16 / 23% | 5 / 4 / 1% |
| good, found | 9 / 26 / 51% | 40 / 50 / 41% | 8 / 18 / 49% | 21 / 25 / 40% |
| bad, caught | 64 / 80 / 96% | 35 / 55 / 47% | 49 / 71 / 93% | 24 / 32 / 44% |

The count of jobs cries "worse" far less and finds more good changes that touch few jobs. It also lets 45 to 76% of the bad ones pass as "not proven", against 4 to 51% today, and noise costs it more: one shaky room can make a job "down".

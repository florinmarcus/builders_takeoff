# 0120. Holes closed in the comparison of two versions of the drawing reader

Date: 2026-12-27. Status: **the manager's decision**, from a red team's findings, not yet seen by Florin, who can change any point. It changes parts of steps 1, 3 and 5, which he had accepted. Changes parts of
[ADR 0118](0118-a-reader-change-is-compared-by-job.md), which stands for the rest. The tool:
[evals.md](../architecture/design/evals.md#reader-compare). The standard: [evals-standard.md](../architecture/design/evals-standard.md).
Briefs: [W1.271](../requirements/briefs/W1.271.md), [W1.273](../requirements/briefs/W1.273.md).

## Context

A fresh reviewer showed that honest accidents fool `evals.reader_compare`, and that it calls noise "worse". Each finding was made to
happen on made-up values before anything was changed; all did.

## Decision

What ADR 0118 said, and what holds now:

| ADR 0118 | Now |
|---|---|
| Decision 3: anything new wrong with no flag is worse | only if every reading after has it and none before; the others are shown. With one reading a side any new one still counts, and the reason says so |
| (not said) | an item wrong with no flag is no pass. One that is cured, in every reading before and in none after, is a win, also when it becomes a question. Fewer is not cured |
| The verdict for rooms and doors together | none; one for each piece |
| (not said) | no "better", for rooms or for doors, while any floor of the committed list is missing for either, or has no second reading, unless a reason is typed |
| Decision 4: plain "better" is for jobs never seen, on the caller's word | `--unseen` is refused for any job in the list, also for another floor of it |
| The margin is drawn over all jobs | jobs where nothing passes on either side are left out of the gain and the margin, and named |
| Decision 2, step 1: stop when only one job has the problem | allowed, and labelled "helps one job only" |
| Decision 2, step 3: stop when anything gets worse | stop on a loss seen in both readings; the floors are picked by a rule fixed in the brief |
| Decision 2, step 5 | judged against its own mark, not by the tool; each try on the same floors is counted |

Two readings of a side that share a file, or have the same content, stop the run. What is identical before and after is named at the top and not refused.
A fall in sure is counted by item. These and the two on second readings and cures come from the fresh review of the same day.

## Consequences

- The committed list, `evals/reader_floors.json`, holds numbers only, from the published results. It grows by hand when a new job is read.
- Two real readings that agree to the byte would be refused. A rooms score holds measured lengths, so that is unlikely; a run of doors alone
  on one small floor could meet it.
- **Not decided: the verdict rule.** McNemar and the margin stay. On made-up changes a count of jobs (3 or more up, none down) says "worse" (silent errors left out) of a change that does nothing in
  0 to 5% against today's 13 to 27%, and finds more good changes that touch few jobs, but catches 24 to 55% of the bad ones against 49 to 96%.
  [The table](../architecture/design/evals.md#two-verdict-rules). It waits for Florin (P311).
- The same two rules are changed where they are repeated: AGENTS.md, loop.md and the rules register.

# 0118. Evals prove a change is better: five steps, and a comparison that looks at jobs

Date: 2026-12-27. Status: **accepted by Florin on 27 Dec 2026** for the standard and the five steps (his yes, as reported by the
manager). The exact verdict rule, decision 3, is the manager's; Florin can change any point. Builds on
[ADR 0033](0033-keep-a-change-only-when-it-is-more-than-noise.md) and
[ADR 0036](0036-two-runs-a-side-against-measured-noise.md), which stay as they are for draft take-offs.
The standard: [evals-standard.md](../architecture/design/evals-standard.md). The tool:
[evals.md](../architecture/design/evals.md#reader-compare). Brief: [W1.269](../requirements/briefs/W1.269.md).

## Context

Florin asked on 27 Dec 2026 how sure we are that a developer runs more than tests: McNemar, a bootstrap, the strategy decided for evals.
The answer was: not sure at all. The code of ADR 0033 and 0036 reads the firms' lines, so a Claude session may not run it, and it
scores draft take-offs, not rooms and doors. The BIM model route gave counts before and after, with no test of chance.

W1.267 shows why a test over rooms is not enough: 6 rooms won in both readings, 0 lost, McNemar p = 0.031. All 6 are on one
floor of one job, from one wall.

## Decision

1. **Tests prove the code runs; evals prove the output is better.** A change to a prompt, a model setting, a tool, a reading step or a
   rule needs both. Identical output needs no eval, once shown to be identical.
2. **Five steps, cheapest first, stop at the first failure:** count the problem; small made-up drawings; three real floors of three jobs;
   all known floors with two readings a side; a job never seen, for milestones only.
3. **The verdict at step 4** (`python -m evals.reader_compare`):
   - worse: anything new wrong with no flag, or McNemar p < 0.05 against, or the whole margin below 0;
   - better: p < 0.05 for, and the whole margin above 0, and items won on at least two jobs, and not worse;
   - not proven: all else, with the reason.
   The margin is the middle 95% of 2,000 redraws, whole jobs first, then floors within them.
4. **On known floors "better" helps us decide and is not proof.** The tool says so each time. Plain "better" is for jobs never seen.
5. **Kept though not proven:** still allowed by ADR 0033 point 3 (a known, named fault fixed, nothing harmed), and labelled so.
6. **Written rule only.** W4.5 puts it in AGENTS.md and the brief template. No gate checks it. A gate waits for Florin's yes.

## Consequences

- A fix for one job is never "better", however many rooms it wins there.
- "Worse" is easier to reach than "better", on purpose. On made-up changes that do nothing it came up in as many as 18% of runs, so a
  "worse" with no named cause is worth a second look. This and the other
  [weak points](../architecture/design/evals.md#reader-compare-weak-points) are written down for the red team.
- The count we score against is an AI's, checked by no person. Planted mistakes and a checked sample are still to do.
- Results from before this record were not run through it. The manager does that.
- `binom_p` moved from `evals/compare.py` to `evals/paired.py`, which reads no file. The old comparison gives the same numbers.
- Walls, windows and partitions have no saved score by item yet (P308).

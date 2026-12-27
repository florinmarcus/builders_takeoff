# 0118. A change to the drawing reader is compared by job, not by room

Date: 2026-12-27. Status: **accepted** as the manager's decision, 27 Dec 2026; Florin can change any point. Builds on
[ADR 0033](0033-keep-a-change-only-when-it-is-more-than-noise.md) and [ADR 0036](0036-two-runs-a-side-against-measured-noise.md), which stay as they are for draft take-offs.
How: [evals, comparing two versions of the drawing reader](../architecture/design/evals.md#reader-compare).
Brief: [W1.269](../requirements/briefs/W1.269.md).

## Context

Florin asked on 27 Dec 2026 how sure we are that a developer runs more than tests: McNemar, a bootstrap, the strategy decided for evals.
The answer was: not sure at all. The code of ADR 0033 and 0036 reads the firms' lines, so a Claude session may not run it, and it
scores draft take-offs, not rooms and doors. The BIM model route gave counts before and after, with no test of chance.

W1.267 shows why a test over rooms is not enough. Reading 1: 7 rooms won, 0 lost, McNemar p = 0.016. All 7 are on one
floor, from one wall. By floor it is 1 won, 0 lost: p = 1.

## Decision

1. **Every change to what the drawing reader finds** is compared with `python -m evals.reader_compare`, two readings a side, or its
   PR says "no score can change, because ...".
2. **The job is the unit that proves.** "Better" needs a sign test by job under 0.05 and a 95% bootstrap range, whole jobs drawn, above
   zero. The test over items is too hopeful: it can stop a change, never prove one. This is stricter than ADR 0033, where the
   p over lines could prove a gain.
3. **Anything new that is wrong with no flag is "worse"**, whatever else is won.
4. **"Too few jobs to tell"** is a verdict of its own, under 6 jobs, because no result there can reach 0.05.
5. **Kept without "better"**: still allowed by ADR 0033 point 3 (a known, named failure fixed, nothing harmed). The result then says
   "not proved on more than n floors of m jobs".
6. **Written rule only.** W4.5 puts it in AGENTS.md and the brief template. No gate checks it. A gate would be a separate step and waits for Florin's yes.

## Consequences

- With 7 or 8 practice jobs the smallest p is 0.016 or 0.0078, and "better" needs 6 jobs better and none worse. Most fixes touch one
  drawing habit on one or two jobs, so most will be kept under point 5, and will say so.
- A known floor is not blind, and many looks make a small p easy to hit. "Better" here is a reason to try a fresh job, not the proof.
- Results from before this record were not run through it. The manager does that.
- `binom_p` moved from `evals/compare.py` to `evals/paired.py`, which reads no file. The old comparison gives the same numbers.
- Outside walls and partitions have no saved score by item yet; they can be compared once they write a file of records.

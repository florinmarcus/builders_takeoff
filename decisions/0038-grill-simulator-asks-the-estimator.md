# 0038. A grill simulator asks the estimator about gaps; its presumed answers are scored apart

Date: 2026-12-07. Status: **accepted** 2026-12-07 by Florin (beta: a developer does the sample check for now).
Builds on ADR 0004 (review file and two steps), ADR 0030 (NRM 1 is the procedure), ADR 0033 and ADR 0036 (a change
counts only when it is more than noise). Working notes: `requirements/grill-simulator-notes.md` (not committed).

## Context

The judge (ADR 0027, judge v2 in ADR 0032) measures what our take-off covers of the firm's priced lines. On the
8 work jobs, one plain-prompt run on 6 Dec 2026 covered 490 of 1,578 firm lines (31%), with 483 as one-to-one
matches. Many uncovered lines are gaps in the drawings, not our mistakes: a sheet shows an item the draft does not
pick up, or a dimension or build-up is missing. The gap investigation (`requirements/gap-classification.md`) sorted
the 233 uncovered lines into classes. Two classes need a person: 85 lines need an expert answer, and 91 need a count
check on the drawings. Nothing in the pipeline asks the estimator such questions yet; the house step lists them
in `house.json` only (ADR 0028, parking lot P109).

We do not want a model to guess what the estimator would have decided and then count that as coverage.

## Decision (proposed)

1. **A grill simulator** reads the sheets, finds where one sheet looks incomplete against another (for example,
   a plan shows an item that a schedule does not), and asks the estimator a short question. Questions go in
   batches of five, grouped by topic.
2. **A presumed answer** is used only when the estimator says no or gives nothing. It is tagged
   "assumed by simulator" on the line.
3. **Scores:** the headline score counts only lines supported by the drawings and real human answers. Presumed
   answers are scored in their own bucket, so they cannot raise the headline.
4. **Firm work not on the drawings** (for example a provisional sum, or work by others) is logged, not counted
   against us, and its label is checked against the drawing.
5. **Three arms are run together** on the work set, each judged the same way as ADR 0036 requires:
   - **Baseline:** the current draft (6 Dec 2026 plain-prompt run: 31% coverage).
   - **Simulator:** the draft plus the simulator's answers, presumed ones tagged.
   - **Oracle:** the draft plus the firm's own answers. This is the ceiling: the most that filling gaps can add.
6. **The simulator is not a domain expert.** Its presumed answers count as a claim only once they agree with an
   estimator's answers on a sample. Until then the report says "untested".

## Options considered

- **Fill gaps in the drafter only, with no questions.** Rejected: the drafter cannot tell a gap from a choice the
  firm made, so it would guess.
- **Ask the estimator every question and never presume.** Kept as the strict arm. It is slow, and the estimator
  is not always available, so the simulator's presumption is measured rather than banned.
- **Oracle only.** Rejected as a product plan: it shows the ceiling, not whether a simulator gets close to it.
- **Use a vision-model extraction tool (Sparrow) for measurement.** Checked and not adopted: it reads tables
  and schedules well, but does not measure to scale, does not see partial rooms, and does not find missed items.
  Note kept in the working notes.

## Consequences

- A new step, after the draft and before review, with its own prompt version (`*.vN.md`) and its own rows in
  `evals/scores.csv`.
- The ledger gains a column or bucket for presumed answers; no change to existing rows.
- Until the sample check is done, no report may say the simulator's answers match the estimator's.
- The judge's 3-vote and retry rules (ADR 0032, and the parallel-votes change) apply to every arm.

## Tests that settle it

1. The oracle arm's coverage gain over the baseline, on the 8 work jobs (the ceiling).
2. The simulator's presumed answers, checked against a sample of estimator answers: how many agree.
3. Keep a change only if the gain is more than noise (ADR 0033, ADR 0036); the noise is measured from
   repeated baseline runs first.

## Open

- Sample check: a developer answers it for the beta, since resources are small. A business user (estimator) does it
  later, once the beta is past the gap step; the sample check is not claimed until then.
- Whether the simulator belongs in the plugin (ADR 0026) or only in the headless route.

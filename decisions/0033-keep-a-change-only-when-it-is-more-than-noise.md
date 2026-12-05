# 0033. Keep a change only when it is more than noise

Date: 2026-12-05. Status: proposed (Florin's yes, 5 Dec 2026, after asking whether we test with McNemar).

## Context

The keep rule (AGENTS.md "Measuring and scoring", ADR 0030) was: keep a change if mean coverage on the work set
rises and no guard gets worse. It had no test of chance. On 2026-12-05 house v4 (printed notes reach the house)
raised mean coverage 80% -> 85%. McNemar on the same firm lines showed the gain is real on one job (F-002: 3 lost,
26 won, p = 0.00002) and noise on the other seven (65 lost, 66 won). Between any two drafts about 11% of firm
lines flip with no real change. The mean alone overstated the gain.

The quantity guard compared each firm line with the one line of ours the judge paired it with. The firm often
splits one item by room or floor (one floor finish of ours against 18 room lines of theirs), so 27% of area and
length pairs looked more than twice too big. Against the sum of the firm lines paired with ours, 5% do.

## Decision

1. Every change is compared with `python -m evals.compare` (plain code): McNemar on the firm lines (covered =
   same or covers), per job and pooled, exact two-sided p; a sign test over jobs; quantities split-aware (our line
   against the sum of the firm lines paired with it as same).
2. Keep a change when the pooled McNemar p is under 0.05 in its favour and no job is significantly worse
   (p under 0.05 against it). The tool says "better", "worse" or "no clear change".
3. "No clear change" is dropped, unless it fixes a known, named failure (a job whose misses it explains) and harms
   nothing significantly; the commit says which.
4. The job is the honest unit: lines inside one job share one draft. With 8 work jobs the sign test is weak, so
   draft noise is measured once (two more drafts of three jobs) and the noise level is written into evals.md.
5. The quantity guard is the split-aware one.

## Consequences

- A gain on one job no longer reads as a gain on all.
- More drafts per change cost more where a change is close; most changes will be clear one way or the other.
- House v4 is kept under rule 3: it fixes the named F-002 failure (change notes never reached the house) and no
  job is significantly worse; pooled p = 0.02 is mostly F-002.

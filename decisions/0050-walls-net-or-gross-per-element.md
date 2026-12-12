# 0050. Walls net or gross of openings, per element

Date: 2026-12-12. Status: **accepted** 2026-12-12 by Florin (relayed by the coordinating session). Builds on ADR 0030
(NRM 1 is the procedure) and the measures design (W1.34, [measures](../architecture/design/measures.md)). Adds a second
score view beside the headline; the headline itself is unchanged.

## Context

House vocabulary v2 gave wall areas with the openings left in, and the draft used them as they came. On F-011 the
paint came out 941 m2 (gross) against the firm's 668 and our older net 787 (E29). We read how the firm measured each
of three elements on the six work jobs (E30, plain code over the ideal sets; numbers and F-0xx ids only):

| Element | NRM 1 | Firm net of openings | Firm gross | Note |
|---|---|---|---|---|
| Internal walls | 2.7 | 0 | 4 of 4 | always gross |
| External walls | 2.5 | 2 (F-008 deduction lines, F-012) | 2 (F-007, F-011) | split |
| Wall finishes | 3.1 | 3 (F-008, F-011, F-002 weak) | 3 (F-007 perimeter x 2.4, F-012, F-009 weak) | split; F-009 openings not readable |

The firm is one firm but several people, and they do not agree with each other on 2.5 and 3.1. ADR 0030: we never fit
a person's habit; NRM 1 decides. In our reading, NRM 1 takes external walls (2.5) and wall finishes (3.1) net of
openings, and internal walls (2.7) gross, the way the firm always does for 2.7.

## Decision

```mermaid
flowchart LR
    house["house v7<br/>wall areas GROSS<br/>openings apart (each listed)"] --> code["measures (code)<br/>map v4"]
    code --> n25["2.5 external walls<br/>NET"]
    code --> n31["3.1 wall finishes<br/>NET"]
    code --> g27["2.7 internal walls<br/>GROSS"]
    n25 & n31 --> line["line: net quantity<br/>working: gross, each opening, net"]
    line --> head["headline:<br/>the main figure"]
    line --> view["beside it:<br/>right on the gross"]
```

- **2.7 internal walls: gross.** NRM 1 and the firm agree (4 of 4).
- **2.5 external walls and 3.1 wall finishes: net of openings.** NRM 1 says so; the firm is split. The line's
  working shows the gross and each opening taken off, so an estimator who prices gross reads it straight off.
- The house gives the gross wall areas and the openings in them as separate fixed ids (vocabulary v3; window and
  door sizes from the drawings and schedules, listed one by one in the expr). Code computes the net, never a model.
  An opening the house did not give is a question, not a guess.
- **Scoring:** the headline counts only the line's main figure (the net). A second view, plain code
  (`evals/gross_view.py`), scores quantity right on the gross shown in the working. It is reported beside the
  headline and never folded into it.

## Consequences

- Jobs where the firm measured gross will look worse on the headline for these lines; the second view shows how
  much of that is only net against gross.
- The house step must read opening sizes, a new load on it; where the schedules are not readable (F-009) the
  openings stay missing and are asked.
- Vocabulary v1, v2, map v1 to v3 and house v5, v6 stay as they were (new version files only).
- To check on the ladder (Florin): F-011 twice must beat the old 31% / 33% quantity right; F-007 must hold about 62%;
  the wrong-job control stays low.

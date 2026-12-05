# 0032. The judge remembers its verdicts

Date: 2026-12-05. Status: proposed (Florin's yes, 5 Dec 2026: "fix the judge first").

## Context

Judge v2 (ADR 0030) asks Claude, for every ideal line, which of our lines prices it: same, covers or none. It runs
3 times per job and the ledger keeps each run. The runs disagree: on the 2026-12-04 baseline one job moved 23
points between runs, another 8. A ruler that moves hides whether a change helped, and every re-score pays for all
lines again, even when the draft changed in one place.

We first tried pairing lines in plain code (same NRM 1 code, same unit, shared words and sizes), checked free
against the 8 saved judge results (892 "same" pairs). It does not work: the firm's lines are short ("Insulation
GF") and ours are long, so half the pairs share under 12% of their words; code found 15 of 892 pairs, and the
"one line each side of a code" rule agreed with the judge only 42% of the time. The codes themselves are sound: 93%
of the judge's pairs carry the same code on both sides. Pairing needs meaning, so it stays with Claude.

## Decision

1. The judge keeps a memo per job, beside the ideal set on the laptop (`judge-memo.json`, outside git): for each
   ideal line (unit and words), our line (unit and words) and the kind.
2. A saved match (same or covers) is reused while that line of ours is still in the draft, word for word, and a
   covers stays inside its NRM 1 group. A saved none is reused while our lines in the ideal line's NRM 1 group are
   unchanged.
3. Every other ideal line is judged 3 times; the verdict most runs give wins (if none has a majority: the kind
   most runs give, then the line of ours most named within it). That verdict is saved.
4. A new judge prompt forgets the memo.
5. One ledger row per job per scoring (run 1); the ledger also gets nothing new from a re-score of an unchanged
   draft except the same numbers at no cost. `--no-memo` keeps the old way.

## Consequences

- Same draft, same score; a draft change is re-judged only where it changed, so one change at a time (AGENTS.md)
  costs little.
- A wrong verdict, once saved, stays until its evidence changes. The majority of 3 makes that less likely; a
  memo can be deleted to start again.
- A none can go stale when a line of ours in another group would now match it (same is not limited to a group).
  We accept this: a same across groups is rare, and the group rule catches the common case.
- The ledger series breaks here: rows labelled "judge memo" are not compared with the 3-run rows before them.

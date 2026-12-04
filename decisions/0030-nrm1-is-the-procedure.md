# 0030. NRM 1 is the procedure: drafts and scores follow it, not a person's style

Date: 2026-12-04. Status: **accepted** 2026-12-04 by Florin: "No, is the same company, but this is what happens
when they do it manually. Also, there are multiple persons. We follow the official document - procedure." and
"Nrm 1 is the procedure". Builds on ADR 0021 (every step measures to the method) and ADR 0025 (rule cards).
Replaces the `--style` setting added on 2026-12-03 (P109).

## Context

The golden take-offs are one firm, written by hand by several people. One writes a line per build-up, another a
line per material. On 2026-12-03 we added a firm style setting (`composite`, `materials`) to the draft step and
the score went from 68% to 75% on F-012. That was fitting a person's habits, not the method. The ADR 0028 draft
step grouped lines by work section and never used the NRM 1 cards.

## Decision

```mermaid
flowchart LR
    cards["NRM 1 rule cards<br/>nrm1-rules.v1.json"] --> d["draft v5<br/>4 writers by NRM 1 group<br/>every line has a code"]
    cards --> t["tag the ideal lines<br/>with a code (once, cached)"]
    d --> j["judge v2<br/>same, covers, none"]
    t --> j
    j --> s["score: covered =<br/>same + covers in the same group"]
```

1. **One procedure.** NRM 1 is how every take-off is drafted. The style setting is removed.
2. **Draft v5.** Four writers, one per NRM 1 group: (0, 1, 7, 8, 9, 13), (2.1 to 2.5), (2.6 to 2.8, 3, 4), (5).
   Each gets the rule cards for its codes and gives every line its NRM 1 code, measured to the card's unit and
   rules. The section column is the code and the element name.
3. **Ideal lines get a code too.** One cheap call per batch tags each ideal line with its NRM 1 code; the tags are
   cached beside the ideal set on the laptop.
4. **Judge v2.** For each ideal line: "same" (our line is that work), "covers" (our line is the element or
   build-up that, measured to NRM 1, includes that work), or "none". Code drops a "covers" whose NRM 1 group
   (first two levels of the code) differs from the ideal line's.
5. **Scores.** We report "covered" (same + covers) as the procedure score and "same" next to it. Quantities are
   compared only on "same".

## Consequences

- How many lines a person split a build-up into no longer moves the score. Missing work still does.
- "Covers" is looser than "same". The group check stops cross-element matches (the old "within" matched a
  contingency to an asbestos sum).
- The cards are a summary of NRM 1 (ADR 0025); a tag or a "covers" can be wrong where a card is thin.
- The old judge (v1) and `same` scores stay for comparison with earlier runs.

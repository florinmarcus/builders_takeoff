# 0125. The order of work, by money

Date: 2026-12-28. Status: point 1 **accepted** by Florin on 28 Dec 2026 ("restructuring the entire effort towards cost-wise"). Points 2 to 5 are the manager's order
under it, **proposed**: Florin can change them. Brief: [W4.11](../requirements/briefs/W4.11.md). Evidence: [where the money is](../architecture/results/money.md).

```mermaid
flowchart LR
    a["1. one command:<br/>folder to list"] --> b["2. wall heights, small:<br/>inside walls, wall finishes"] --> c["3. floor build-ups"] --> d["4. windows, outside<br/>doors, outside walls"] --> e["5. roof"] --> f["6. drawings that<br/>are pictures"]
```

## Context

The plan went from piece to piece as they came up. About a fifth of a whole job waits for wall heights, which stood fourth. Windows and roof were not on the
list of next pieces, and 78 parked rows were all called "next".

## Decision

1. The whole effort follows [principle 9](../architecture/ARCHITECTURE.md#principles): pieces, parked rows and questions are ranked by money.
2. **The front door stays first**, though it measures nothing: without it every gain shows on one job only.
3. **Wall heights come second, small**: one printed floor to ceiling height for each storey, for inside wall areas and wall finishes, which both firms need. Outside
   walls get no net area before the windows are read. **A test by hand comes before any code**, and can stop it.
4. Then floor build-ups, windows and outside doors, the roof. Drawings that are pictures come before a live tender: two of ten jobs give nothing without them.
5. A parked row is `next` only if one of these steps needs it, or if it lets something wrong through unseen. The rest is `later`.

## Consequences

- Takes the place of the order in [ADR 0112](0112-both-pilot-firms-first.md), points 3 and 4; both firms stay pilots.
- Bays left out (P303) go from second to a question to the estimator: small money, but nobody must be left untold.
- The weights are guesses. A better source, or Florin's word, changes the order, not the rule.

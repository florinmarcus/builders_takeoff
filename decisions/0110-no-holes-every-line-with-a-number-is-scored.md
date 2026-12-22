# 0110. No holes: every line with a number is scored

Date: 2026-12-22. Status: **accepted** (Florin decided, 22 Dec, through the manager). Brief W1.203.
Supersedes only the scoring parts of ADR 0105 rule 4: our line counts only when 2+ independent methods agree,
an "item" line is never scored, and an unagreed line is "a gap, not a number". ADR 0106 rule 4 (the two-part
score: quantities, and gap hits, false confidence and noise) stands. Those ADRs are not edited. Design: [evals](../architecture/design/evals.md).

```mermaid
flowchart LR
    line["key line<br/>(firm or ours)"] --> num{"has a number?"}
    num -- yes --> sc["scored<br/>(defaults and low confidence too;<br/>item scores as a count)"]
    num -- no --> hole["hole: listed per job"]
    ns["firm line the key could not place<br/>(no node, unit differs)"] --> hole
    sc --> view["headline counts all;<br/>a high-confidence view uses the<br/>'2+ methods agree' tag"]
```

## Context

Under ADR 0105 rule 4, our lines counted in the score only when two independent methods agreed within 5%. The
others were gaps with a default, left out of the score, and "item" lines were never scored. On F-013 that left 26
of our 48 lines unscored. Florin: an opinionated default that is wrong gets exposed and fixed; an unscored line is
a hole that hides it.

## Decision

1. Every line of a calibrated take-off that has a number is scored: the firm's lines and ours, including the
   lead's own measure, gap defaults and supplier figures. Confidence stays as a tag on the line.
2. The `headline` tag still says "2+ independent methods agree within 5%", so a report can also show a
   high-confidence-only view. The headline score counts all scored lines.
3. A line in unit `item` that has a number scores as a count: the judge compares `item` and `nr` as one unit.
4. A geometry-check fail no longer means "not scored". Where the firm has a figure in the same unit, our line comes
   out and the firm's line stays as the scored default, named in a gap (ADR 0105 rule 5 stands). Where there is no
   firm figure (scope-basis jobs too), the line stays as a low-confidence default, its quantity the geometry figure
   or ours where better argued, named in a gap, and it is scored.
5. A line with no number, and every firm line the key could not place (no node, unit differs), is a hole. Each
   key lists its holes, with why. No-node lines are closed by adding nodes to the item list (parking row P241).
6. In the key: each line carries `scored`; the key carries `score_rule` and `holes`. A key from before this
   decision keeps its old scoring. Approved keys are converted as a new version in which only these fields change.

## Consequences

- Scores fall where our defaults are wrong, which is the point: the wrong default is found and fixed.
- The gap questions still go to the estimator; a gap no longer removes its lines from the score.
- `answer_key.build` applies the rule to every new key; `answer_key.scored` and the plain judge follow it.

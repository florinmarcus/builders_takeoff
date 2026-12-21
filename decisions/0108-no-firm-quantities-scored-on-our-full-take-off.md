# 0108. A job with no firm quantities is scored against our full take-off; its scope comes from the job card

Date: 2026-12-21. Status: **proposed** (Florin accepts; the manager decided it, 21 Dec). Brief W1.200.
Design: [evals](../architecture/design/evals.md). Builds on ADR 0073 (drawings-only set), 0105 (firm and our lines,
two methods), 0106 (gaps), 0107 (NRM 2 for trade packages).

```mermaid
flowchart LR
    card[("job card scope<br/>package, in and out")] --> team["estimator team<br/>full take-off, two methods per line"]
    team --> key[("answer key v4, basis: scope<br/>our lines only + the scope")]
    key --> ap["approved once:<br/>the key and its scope together"]
```

## Context

B-004's firm priced its dry-lining package as money per line, with no quantities (Florin: the truth will be a
manual take-off, "done carefully"). A drawings-only set filters firm lines; with no firm quantities it has nothing
to filter, so `expected_set.require` would refuse any key for B-004.

## Decision

1. A job whose firm take-off has no quantities is scored against our full take-off: an answer key with basis
   `scope`, holding our lines only (each measured by the estimator team, two independent methods, ADR 0105), its
   gaps (ADR 0106) and the job card's scope.
2. The scope (the package, what is in and out, what is by others) is written into the key, and its hash into the
   key's marker row. Approving the key approves the scope with it; a scope changed after approval is refused.
3. `require` skips the drawings-only set for such a job; every other check stays: approval, hash, the key's checks.
4. Geometry checks apply before freezing to every agreed line that has an independent geometry figure (there is no
   firm figure to compare with): walls against perimeter x height less openings; floors and ceilings against the
   storeys' floor areas; roofs against the roof plan footprint x the slope factor; one-per-dwelling counts against
   the dwelling count. It passes within 10% of that figure. A line with no applicable figure stands on its two
   agreeing methods. A line that fails is taken out and becomes a gap (default: the geometry figure, stated as
   such). Our lines replace nothing. `require` refuses the key when the job is in the approved drawings-only set it is given (a job with firm lines), and when that set is not approved. This checks the job is not a firm-line job; it cannot prove a firm has no take-off elsewhere.
5. **Widens ADR 0073** for this case only: a job with firm quantities is still scored only on its drawings-only
   set; a job with none is scored on the approved scope-basis key.

## Consequences

- B-004 can be scored. Its key is only as good as the team's take-off: there is no firm figure to compare with.
- A job that has firm quantities never takes this basis.

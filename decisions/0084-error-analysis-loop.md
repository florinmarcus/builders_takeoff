# 0084. The error-analysis loop: a frozen ruler, a stage score, a findings register

Date: 2026-12-15. Status: **accepted** (Florin, 15 Dec 2026: "put the design in git first, then the fixes"). Item
W1.71. Design: [improvement loop](../architecture/design/improvement-loop.md). Builds on ADR 0033 and 0036 (compare,
two drafts, noise), ADR 0034 (numbers in git), ADR 0066 (tech golden case per bug), ADR 0073 (drawings-only set),
ADR 0074 (bands), ADR 0079 (line classes), ADR 0083 (target 100% within 10%).

## Context

On 15 Dec we fixed 14 losses, each with a synthetic test first. Nothing moved on the real jobs. An outside review and
our own error analysis found four reasons:

- **The ruler moved.** The scoring rules changed about 10 times in 5 days. Each change moved F-007 by 1 to 3 lines:
  the same size as each fix.
- **The noise is bigger than the fix.** Two drafts of the same job disagree on 21 of 56 lines. A 1 to 3 line fix is
  below the noise of the headline score.
- **A synthetic pass is not a real fix.** 5 fixes passed their synthetic case but did not hold on the real rebuild.
- **The method lived in chat** and on one machine: no register of what was lost, why, and whether a fix held.

## Decision

```mermaid
flowchart LR
    reg[("findings register<br/>gaps.md, causes.md")] --> fix["one fix,<br/>synthetic test first"]
    fix --> ss{"stage score up<br/>on 2 jobs,<br/>no stage worse?"}
    ss -- yes --> held["cause: held on 2 jobs"]
    ss -- no --> reg
    held --> rung["weekly rung:<br/>3 drafts, McNemar within 10%"]
    ruler[("judge and scorer:<br/>frozen")] -.-> ss & rung
```

1. **The ruler is frozen.** No change to the judge or any scorer (judge, compare, ledger, bands, drawings-only set
   rules) without a new ADR and Florin's yes.
2. **A stage score.** Plain code, no model, deterministic: the same inputs give the same number. It measures each
   stage against the drawings-only firm lines (ADR 0073):
   - **inventory**: the share of firm lines with an inventory entry of the right NRM item and unit;
   - **house**: per element and type, our total against the firm total, in the bands of ADR 0074;
   - **draft**: the existing count-once bands.
3. **A fix counts** only if it raises its own stage score on 2 jobs (F-007 and F-012 first), with no stage worse on
   either job.
4. **The findings register is in git.** [`evals/findings/gaps.md`](../evals/findings/gaps.md) (a Markdown table; the take-off-output gate blocks a CSV): one row per firm line lost. [`evals/findings/causes.md`](../evals/findings/causes.md):
   causes with K-ids, each with a class (GENERIC, COMMON-SPECIFIC, ONE-OFF) and a status. A new loss is a register row
   before any fix. A cause is closed only when its status is "held on 2 jobs". The register holds only what ADR 0034
   allows: F-0xx ids, NRM codes, kinds, units, quantities, counts and hashes. Never the firm's text or name. Old route against new, per firm line: [`evals/findings/old-vs-new.md`](../evals/findings/old-vs-new.md).
5. **Synthetic test first stays** (ADR 0066). It proves the code path only, not the fix. The fix is proved by the
   stage score (point 3).
6. **A full rung once a week**: 3 drafts per job, pooled McNemar on within 10% (the verdict band, ADR 0083). It
   replaces a rung per change (AGENTS.md rule 7 still holds for what a rung keeps).
7. **Target.** 100% within 10% stays the aim (ADR 0083). The staged target is the **winnable lines**: the lines the
   drawings can give without inventing a quantity (AGENTS.md rule 4), marked by Florin line by line.
8. **No tuning on F-002.** A wrong-job draft scores the same on it, so it cannot tell a good draft from a bad one. It
   stays scored; nothing is tuned on it.
9. **External walls follow NRM 1 2.5.1**: gross area, openings not deducted; the net area goes in `also`. Our own
   rule card (`plugin/skills/draft-takeoff/method/nrm1-rules.v1.json`, 2.5.1) says so; our draft breaks it today
   (fix: W1.77).
10. **Golden lines are not rewritten**, unless a firm line breaks NRM 1 and the rewrite needs only the firm's take-off
    and the drawings. Then it goes on a logged list that Florin approves, like the removal list (ADR 0073).

## Consequences

- Fixes are judged by a stage score that does not move under them, on 2 jobs, not by the noisy headline.
- Every session starts from the register: the top open GENERIC cause by lines, seen on 2 jobs
  ([improvement loop](../architecture/design/improvement-loop.md)).
- The stage score is built first (W1.72); the fixes W1.73 to W1.78 wait for it.
- Judge and scorer work stops unless Florin opens it with an ADR.
- NRM 1 sections: 2.5.1 (external walls gross); the stage score reads every section the firm lines carry.

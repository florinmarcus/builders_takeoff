# 0126. The job decides what is read, not the firm

Date: 2026-12-28. Status: point 1 **accepted** by Florin on 28 Dec 2026 ("This is supposed to aim at a generic product. We have a discovery stage where we determine the
scope of each job."). Points 2 to 4 are the manager's way to do it, **proposed**: Florin can change them. Brief: none, a manager's planning record (W4.11). Design: [discovery](../architecture/design/discovery.md).

```mermaid
flowchart LR
    up[("a job's drawings")] --> scope["discovery:<br/>which kinds of work<br/>are in this job"]
    scope -- "in, or not sure" --> read["its pages are read,<br/>its lines are made"]
    scope -- "ruled out" --> say["shown as ruled out,<br/>with the reason"]
```

## Context

The manager offered a build order for each firm, as the second firm's jobs are mostly inside walls and finishes. Florin: the product is generic. ADR 0109 designed the
discovery stage and put it off ("measuring comes first"); it is not built, and each practice job's scope was set by hand on its job card.

## Decision

1. One product and one build order. The scope of each job, found at discovery, rules out the kinds of work that do not apply.
2. The scope part of discovery moves up, into the first piece of the plan: which kinds of work are in the job. The rest of ADR 0109 (missing drawings, the full
   register) still waits. This changes its point 5.
3. **Nothing is ruled out unseen.** What is ruled out is shown with its reason and the estimator can put it back; a kind of work we are not sure of stays in, or is asked.
4. The ten job cards test it: a kind of work in a card but ruled out is a fault, whatever its share.

## Consequences

- A job of inside walls skips the roof, windows and foundations; no code asks which firm it is.
- The order of building stays by money over all the practice jobs (ADR 0125).

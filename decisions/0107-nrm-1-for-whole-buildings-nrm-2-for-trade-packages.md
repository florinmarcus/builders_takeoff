# 0107. Measure to NRM 1 for whole buildings, NRM 2 for trade packages

Date: 2026-12-21. Status: **proposed** (Florin accepts; the manager adopted it on his agreement in principle).
Brief W1.200. Design: [evals](../architecture/design/evals.md). Builds on ADR 0105 rule 6 (a published standard,
never a firm's habits) and AGENTS.md rule 2 (NRM is RICS copyright: section numbers and our own words only).
**Narrows ADR 0030** (accepted: "NRM 1 is the procedure"): NRM 1 stays the procedure for every whole-building
take-off; a trade-package take-off follows NRM 2, the published standard for measuring a package of work. Still
one published standard per kind of take-off, never a person's style (0030's point). **Settles the question ADR 0105
rule 6 left open** (which NRM for trade take-offs).

```mermaid
flowchart LR
    card[("job card scope")] --> kind{"kind of take-off"}
    kind -- "whole building" --> n1["NRM 1 elements<br/>(our nodes' codes today)"]
    kind -- "trade package<br/>(e.g. dry lining)" --> n2["NRM 2 work sections<br/>method/nrm2-map.v1.json<br/>evals/nrm2.py"]
```

## Context

The first firm's jobs are whole-building take-offs, priced by element. The second firm prices trade packages (a
dry-lining package, painting, joinery) line by line in m2, m or nr. Under NRM 1 elements its partition types, shaft
wall, MF and grid ceilings and making good collapse into two or three elements, and the scorer loses the split the
firm prices.

## Decision

1. The kind of take-off sets the standard, not the firm: a whole-building take-off measures to NRM 1 elements; a
   trade-package take-off measures to NRM 2 work sections. The job card's scope says which kind a job is.
2. `method/nrm2-map.v1.json` maps our nodes to an NRM 2 work section and an item, by section number and in our own
   words only; no NRM text is written in this repo. Sections used now: 20, 22, 24, 28, 29, 30.
3. A partition or lining item is measured in height bands (`height_banded`). The band edges come from NRM 2 in the
   private repo `builders_takeoff_nrm` and are passed to `nrm2.height_band`; they are never written here.
4. A node the map does not hold is refused for a trade package, never guessed.

## Consequences

- B-002 and B-004 (dry-lining packages) are to be scored on NRM 2 work-section items. **Built so far:** the map
  and its helpers only; no scorer or judge calls `evals/nrm2.py` yet, and B-004 has no firm quantities.
- The map grows with each trade package; a new node needs its section before a trade package can score it.

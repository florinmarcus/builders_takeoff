# 0022. Level of detail from the firm's work-job take-offs, never the holdout

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "yes" (P81). Builds on ADR 0021 (measure to NRM 1) and ADR 0020 (golden v2).

## Context

Our drafter writes 45-80 lines per job. The firm itemises 50-565. Coverage is 4% overall. A plain one-prompt run
on one job wrote 140 fine lines (foundations by the metre, blockwork below DPC, DPC, air bricks, ducts) and got
32% against our 12-14%. The gap is level of detail, not measuring: we lump (all electrics in one line, all windows
in one line); the firm splits (sockets, switches, lights, detectors; one line per window type).

## Decision

```mermaid
flowchart LR
    w[("8 work-job take-offs<br/>laptop only")] -->|"script in scratch,<br/>not in git"| a["item kinds per section<br/>unit, split, how common"]
    a -->|"our words, no ids,<br/>no names, no prices"| j[("detail/items.v1.json<br/>in the skill")]
    h[("holdout jobs")] -. "never read" .-> x["not used"]
    j --> d["drafter: walk the list<br/>before each section"]
    d --> l["one line per kind shown,<br/>split as listed"]
    d --> q["likely but not shown:<br/>a question"]
```

1. **A checklist, not a template.** `plugin/skills/draft-takeoff/detail/items.v1.json` lists per section the item
   kinds a builder prices: name in our words, unit (ours), how to split it, and in how many of 8 work jobs the firm
   priced it.
2. **Built only from work jobs.** The holdout and left-out jobs are never opened for it, so the holdout still
   measures the change fairly. The analysis script stays outside git; only the generic list goes in.
3. **Generic.** No job ids, addresses, client or firm names, brands or prices in the file. A test checks this.
4. **Never invent.** The drafter writes a line only for an item kind the drawings show. Not shown: skipped. Likely
   needed but not shown: a question. Every existing rule (source, working, NRM) still applies.

## Consequences

- Drafts get longer (the list implies about 110-230 lines for a full new house) and dearer to make.
- Built from one firm and 8 jobs: other firms split differently (P81). Measured on the holdout before we keep it.

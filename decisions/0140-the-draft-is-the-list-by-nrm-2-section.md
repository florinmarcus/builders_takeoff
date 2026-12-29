# 0140. The draft take-off is the list, grouped by NRM 2 section, and one workbook

Date: 2026-12-29. Status: **proposed**, by the manager's brief.
Brief: [W1.317](../requirements/briefs/W1.317.md), ended by [W1.322](../requirements/briefs/W1.322.md). Design: [the draft take-off](../architecture/design/draft.md).

```mermaid
flowchart LR
    l["the list"] --> t["a table:<br/>item to section"] --> d["draft lines"] --> x[("one xlsx")]
    d -. "does not fit yet" .-> r[("review file")]
```

## Context

The route ended at a list. An estimator reads a take-off by work section, and needs to see what is missing. The review file of `takeoff/` has no place for much of what the list says (P320).

## Decision

1. A step of its own, `bim/draft/`, after the list. The list and the BIM model do not know it (principle 7).
2. Sections are NRM 2 work sections, by number, from one table that says what `measuring.md` says. Where that page leaves a choice on something nobody read, the item stands under "section not
   settled", with the choices. It is never forced into one.
3. A draft line holds the list's own line, so it cannot change a number. A line with no source, no measure in words or no basis is refused, and with it the draft.
4. "Not measured" is part of the draft, in the order of money. Nothing in it is a 0. A line that would print as 0.00 goes there with its doubts; no open doubt of the list is lost.
5. The output is one xlsx, written with `openpyxl`, which joins the `bim` and `dev` groups. The runtime of `takeoff/` stays standard library only (ADR 0006).
6. The review file is not changed here. What it lacks is written down.

## Consequences

- Ceilings, inside and outside walls and skirting stand under "section not settled" until we read what they are made of, or the estimator says (P400).
- A new item of the list shows up there by itself, until the table gets a row; a test fails to say so.
- Whoever opens the workbook sees one refused line as no draft at all, not as a line short.

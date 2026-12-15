# 0086. The expected set v2: parts of one item, alternatives, two plain checks, dimensions printed or measured

Date: 2026-12-15. Status: **proposed** (the manager's brief W1.87, from the first real build; Florin to accept).
Item W1.87. Design: [evals: the expected set](../architecture/design/evals.md#the-expected-set-w186-adr-0085).
Amends ADR 0085 (accepted, not rewritten): its decisions 1, 2, 3 and 4 gain the rules below; the rest stands.

## Context

The first real build of an expected set (the second work job; shapes only here, no firm data) found 5 faults:

| # | Fault | Effect |
|---|---|---|
| 1 | A supply line and an install line of one item (supply 2 + install 2; a gate supplied 1 + fitted 1) | summed: 4, 2. One item counted twice |
| 2 | Two options priced for one area (option A 350 m2, option B 350 m2) | both kept: 700 m2 |
| 3 | One item split over nodes: a single fire door on the general door node, a pair on the fire rated pair node | the two runs agreed, so no one looked |
| 4 | Two items on one node: an external cavity wall below DPC and internal blockwork; moisture board to walls with standard wall board | the two runs agreed, so no one looked |
| 5 | An m3 line with width AND depth printed, its node in m | `unit_differs`: code converted by one dimension only |
| 6 | A line in another unit than its node, no dimension printed (a foundation wall in m2, its node in m) | `unit_differs`, unscored: the line is lost to the score |

Faults 3 and 4 show the limit of "two runs agree, so accept": two runs of one prompt share its blind spots.

## Decision

```mermaid
flowchart LR
    r["rewrite v2<br/>(2 runs)"] --> d{"diff (code)<br/>+ part_of, alternative_of"}
    d -- agreed --> c{"plain checks (code)<br/>general vs specific<br/>2+ sub-elements"}
    c -- "pass" --> s
    c -- "why" --> v["verify v2"]
    d -- disputed --> v
    v --> m["measure (model, twice)<br/>the dimension a line<br/>does not print"]
    m --> s["sum (code)<br/>alternatives: keep the first<br/>parts: quantity once<br/>1 or 2 printed dimensions,<br/>else measured within 5%"]
```

1. **Parts of one item are ONE quantity.** Lines of one item that differ only by supply, fix, fit, install, labour
   or material: the rewriter marks the later `part_of` the first; plain code also joins lines of one placement whose
   words differ only by those words. Code takes the first line's quantity once; the others join its `from`. A later
   part with another quantity is flagged `split_differs` for Florin, never added.
2. **Alternatives: one, never both.** Two lines priced as options for the same work: the rewriter marks the later
   `alternative_of` the first. Code keeps the first (in take-off order, whichever way it was marked); the other is
   not scored (`alternative`) and flagged for Florin.
3. **Agreed is not enough: two plain checks.** On the agreed lines, code sends to the verifier, with `why` and
   `with` (the lines it goes with): `general_vs_specific`, lines sharing item words (2, or all of the shorter's) on
   a general node and a specific node of one family (`int_door.general_nr`, `int_door.room_pair_fd30`);
   `mixed_sub_elements`, one node fed by lines of 2+ firm NRM 1 sub-elements (x.y.z, the judge's code). The
   verifier places one family by one reading. `part_of` and `alternative_of` take part in the diff: runs that differ
   on them dispute the line.
4. **Prompt v2 rules** (`expected_rewrite.v2.md`, `expected_verify.v2.md`): a node takes a line only when the line's
   item IS the node's item; position words decide between nodes (below DPC vs above, internal vs external, wet room
   vs standard, ceiling vs wall); the most specific node whose words fit (fire rated lines on fire rated nodes).
5. **Two printed dimensions convert.** m3 and m by width x depth, both printed in the line (`"600 x 225mm"`, or a
   list `["600mm", "225mm"]`); m3 and m2 by one, as before. Each given dimension must be in the line's text; a bare
   number with no unit does not count. Never assumed.
6. Schema `expected.v2`. An expected set built with v1 rules is built again before it is approved.
7. **No firm line left unscored for a unit a dimension could convert** (Florin, 15 Dec). A line whose unit differs
   from its node's, that one or two dimensions would convert, and whose text prints none: the dimension is MEASURED
   from the drawings (`expected_measure.v1.md`: the line check's pages plus the section, elevation and detail
   pages), twice, independently, each with page and what it read. Code converts by the mean of the two when they
   are within 5% of each other (`measured`, page and values shown in `expected.md`). Further apart, or only one run
   found it: `measured_differs`, not scored until Florin picks. Neither run found it on any page: `unit_differs`,
   not scored, flagged `not_on_drawings`. Never a usual size, never worked back from the firm's quantity. The sum
   refuses to run without both measuring runs, or with runs made for other lines.

## Consequences

- Fewer agreed lines, more verify calls: the checks trade cost for a set Florin can trust.
- The review table gains a section "alternatives, split quantities": Florin reads each before approving.
- The general-vs-specific check is wide on purpose (shared words like "door set"): it sends a family to the
  verifier, it never moves a line by itself.
- Bench (synthetic T-EX02, opus, 2 runs): 15 / 15 lines, parts and alternatives marked, no false dispute. Measure
  (synthetic T-EX03, opus, 2 runs): foundation wall height and slab thickness read from the section, hardcore
  depth none in both: 3 / 3.
- Two more model calls per job (the measuring runs), only for lines that need them.
- An approved v1 set (F-007) cannot be carried to v2 by code alone: `alternative_of` and a `part_of` in other words
  are only seen by the v2 rewriter, so "no line affected" cannot be proven without running it. It is rebuilt (two
  rewrite runs, the checks, verify, measure) and approved again.
- NRM: units and levels follow the dictionary's nodes (NRM 1, section numbers only); the sub-element check reads
  NRM 1 sub-element numbers (x.y.z) only.

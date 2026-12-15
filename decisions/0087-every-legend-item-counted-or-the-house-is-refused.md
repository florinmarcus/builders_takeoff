# 0087. Every legend item an entry holds is counted or asked, or the house is refused

Date: 2026-12-15. Status: **proposed** (Florin approved the work item, 15 Dec; the manager reviews). Item W1.92.
Builds on ADR 0077 (services counts against the scan: fix turns, then questions) and changes its point 3 for one
case only. NRM 1 sections: 5.8.2 (power outlets), 5.8.3 (lighting points).

## Context

- House-short survey (cloud, 15 Dec; numbers only): 5 of 8 work jobs print a services key with 2 or more socket or
  light kinds. On one (F-007) an inventory entry held 3 socket legend items; the house counted 1 and dropped the
  others (twin sockets 1 vs the firm's 10, the "above worktop" item's 11 symbols left out). Cause F of
  `bt-cloud/house-short/causes.md`; row K30 of `evals/findings/causes.md`.
- The checks of ADR 0077 and W1.60 compare counts with the sheet's legend kinds: "no more than" per entry, "no
  fewer than" per node. Both match an entry's legend item to a sheet kind word for word; when the words differ, no
  kind matches and both stay quiet. No check asked "is each item the entry holds counted at all".

## Decision

```mermaid
flowchart LR
    ans["svc call answer"] --> c{"each legend item named<br/>by a SYM- count or a question?"}
    c -- "yes" --> ok["answer stands"]
    c -- "items left" --> fix["fix turn naming the items<br/>(with the other doubts, at most 2)"] --> c
    fix -- "still left" --> p["house problem: refused<br/>(validate_house, house.failed.json)"]
```

1. **The rule** (`measurement.services.legend_items_uncounted`): an entry with 2 or more legend items whose counts
   cite a `SYM-` sheet: each item is named by one of those counts (its basis, or the part of a ref after the colon:
   the item's words, plurals allowed, its symbol, its own words that no sibling item has, or the key or meaning of
   a sheet kind it matches; longest name first, so "twin socket above worktop" never also names "twin socket") or
   by a question not written by code. An entry with no `SYM-` count, or one item, is left alone.
2. **Fix turn first.** The finding rides the svc call's fix turns (ADR 0077's soft doubts), naming the items left
   and asking to add each item's symbols into the count, naming each in the basis, or to ask.
3. **Then a refusal, not a question.** Still left after the fixes, `validate_house` (facts given) names it as a
   problem and the house is refused. A dropped legend item is a whole kind of work missing, not a count off by a
   room: a code question would hide it among hundreds. Rule 4 holds: code never adds the count.

## Consequences

- A house whose call keeps writing a basis that names no item is refused. Seen on no saved house (it needs a rerun).
- The house allows one quantity per building, storey, room and layer, so the items of one entry are summed in one
  count: the basis carries the split.
- Tech golden T-W192 (`tests/test_tech_golden_w192.py`), golden bug register row.

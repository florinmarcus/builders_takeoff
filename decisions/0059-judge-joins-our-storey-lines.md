# 0059. Judge joins our storey lines for a firm line with no storey

Date: 2026-12-13. Status: **proposed** (night run, coordinator's brief; ADR 0039: Florin reviews in the morning).
Builds on ADR 0033 and 0036 (compare), ADR 0052 (count once), ADR 0053 (count mode recorded). Experiments E41, E49.

## Context

- Draft v13 writes one line per storey for a measured element, keyed `k:<entry>/<building>/<storey>/<part>`
  (for example floor joists on the first and second floors). The firm often writes the same work as one line for the
  whole building, with no storey.
- The pair judge may pair the firm line with one of our storey lines and leave the others unpaired. The group then
  holds only part of our quantity and scores wrong. F-008 R5 (floor joists) has firm 530.3 m2 against our 165 m2
  first-floor line, while our second-floor line (347.7 m2) sits unpaired: 165 + 347.7 = 512.7 m2 is within 25%.
  R31 (skirting) is the same case.
- The old route (sm) writes whole-building lines, so its lines escape this penalty.

## Decision

```mermaid
flowchart LR
    m["judge's match<br/>firm line (no storey) = our FF line"] --> c{"firm lines of the group<br/>have no known storey?"}
    c -- yes --> j["storey_join: our unpaired<br/>siblings (other storeys)<br/>join the group"]
    c -- no --> k["group unchanged"]
    j --> q["qty_right: sum of our<br/>storeys vs the firm line"]
    k --> q
```

1. After the judge's match, in plain code (`judge_flow.storey_join`, flag `--join`, count mode `once+join`), our
   lines join a group when all of these hold:
   - each one is a sibling of a line already in that group;
   - it is in no other group;
   - the group's firm lines have no known storey (area tags).
2. A sibling is the same work on another storey:
   - **keyed lines (v13):** the same line id without its storey segment, with the same layer and unit;
   - **un-keyed lines (old route):** the same NRM 1 code, unit and layer, and the same words once storey words are
     removed (ground / first / second floor, GF / FF / SF / TF, level n; finish codes such as FF-07 are not storeys).
3. Firm lines never move. A sibling the judge grouped elsewhere stays there. A firm line with a known storey keeps
   our line of that storey only.
4. Until Florin accepts this ADR, the headline McNemar stays on the plain match. The join is reported beside it as
   the "with storey join" view.

## Why it is fair to both routes

- The rule is the same for both routes, and an un-keyed old-route line gets the same chance by its words.
- The old route names a storey on 36 to 45 lines per draft (F-008, F-012), but no two share the same words once the
  storey is dropped. So it has 0 joins on all 6 work jobs: it has no split lines to mend.
- The rule removes a penalty on how our lines are split. It does not reward any firm habit: the firm's lines and
  groups are never changed.

## Evidence (13 Dec, pair judge, count once, hg-golden-v3; sm-r1/r2-g3 against v13)

| Route | Jobs | Joins per draft | Old vs new, by line |
|---|---|---|---|
| sm (old route) | 6 work jobs | 0 | lost 0, won 0 |
| v13 rung 3 (v13d) | F-008, F-012 | 7, 4 | lost 1, won 5, p 0.22 |
| v13 rung 2 (v13c) | 6 work jobs | 0 to 4 | lost 4, won 2, p 0.69 |

- With the join, rung 3 F-008 scores 14 and 11 of 50 (was 7 and 7). The old route scores 12 and 13.
- Rung 3, sm against v13 with both views joined: lost 14, won 18, p 0.60.
- Rung 2, sm against v13 with both views joined: lost 100, won 63, p 0.005. Rung 2 stays worse; the join does not
  hide a worse draft.

## Risk

- **The sum can overshoot.** When the firm's line covers only one storey but carries no storey words, the join adds
  our other storeys and the group goes over 25%. Seen on F-012 R98 (rung 3) and three F-011 lines (rung 2 d2).
- These losses roughly cancel the gains: across both rungs the net is +2 lines, not significant. So the rule mends
  a named failure (R5, R31) at the cost of a new one.
- Watch: a wrong-job v13 draft that gains from the join would show it favours a habit, not the work. That control
  has not been run.

## Consequences

- `qty_compare rescore --join`, `money_right` and `ledger add-qty --join` carry the view. The count mode
  `once+join` is recorded, and readers refuse to mix it with `once` (ADR 0053).
- Rules register row "Storey join scope (E49)".
- To accept it: Florin's yes, after a wrong-job control. The headline then moves to `once+join`, and every baseline is
  rescored before it is compared.

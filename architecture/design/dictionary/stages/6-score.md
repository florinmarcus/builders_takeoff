# Stage 6: score, and the short circuit before measuring

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [2-keyset.md](2-keyset.md) (the short circuit reads the frozen key set),
[5-judge.md](5-judge.md); AGENTS "Measuring and scoring".

```mermaid
flowchart TD
    frz[("keyset.json<br/>FROZEN")] --> sc{"short circuit (evals only)<br/>firm lines on the job's nodes<br/>at least 90%?"}
    sc -- no --> fix["stop: fix the list<br/>no house, draft or judge"]
    sc -- "yes, or no firm take-off" --> house["3 house"]
    judge["5 judge"] --> score[("6 score<br/>ledger")]
```

## Inputs and outputs

| Reads from the key set | Writes |
|---|---|
| nothing new | ledger rows |

## Short circuit before measuring (evals only)

Per job, compare the frozen key set with the firm's take-off: the share of firm lines that fall on a node of the
job's list. Below the bar (start at **90%**, a [rules register](../../rules-register.md) row), stop and fix the list:
run no house, draft or judge for that job. The firm's take-off is used only to **test** a list, never to build a
job's list. On a firm's own job (no take-off to compare) there is no short circuit.

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | one change at a time, two runs a side, McNemar (AGENTS "Measuring and scoring") | `evals.compare` (ADR 0033, ADR 0036) | exists |
| Never | mix node and pair judges in one comparison | McNemar refuses a mixed side; `test_readers_refuse_mixing_judges` | exists |
| Never | run house, draft or judge on a job below the short-circuit bar | `short_circuit(job)` writes `short-circuit.json`; the house refuses to start without a pass | to build |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every ledger row comes from two runs a side and one judge mode; no job below the bar was run past the key set.

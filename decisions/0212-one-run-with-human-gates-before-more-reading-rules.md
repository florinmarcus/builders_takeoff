# 0212. One run with human gates, before more reading rules

Date: 2026-12-30. Status: **accepted** by Florin on 30 Dec 2026. Asked: "Do we change the order: freeze new reading rules, then build one simple run with your human gates, for floors, ceilings, inside walls and doors first?"
Florin: "we follow what you and architect agree on".
Design: [the single run](../architecture/design/run.md). Order of work: [work plan](../requirements/workplan.md#next).

```mermaid
flowchart LR
    f["freeze the reading rules"] --> r["one run with three<br/>human gates, and a clock"] --> u["four unseen houses"] --> e["an estimator, timed:<br/>our draft against<br/>measuring by hand"]
    e -- "half the time or less" --> k["keep this way"]
    e -- "not" --> a["a person marks, code measures;<br/>automate only the slowest clicks"]
```

## Context

An architect from outside the work read the repo on 30 Dec. The aim and the core are right; the order is not. No single run goes from drawings to a list. On eight new houses the floor area was
42% low net, 46% gross, because four gave nothing ([blind test](../architecture/results/blind-test.md)). A house had about 16 places to ask a floor, for a target of 4
([night of 28 Dec](../architecture/results/night-28-dec.md)). Nobody knows whether checking our draft is faster than measuring.

## Decision

1. **The reading rules are frozen.** A change to what the drawing reader finds is made only to stop a silent wrong number. Roofs, stairs and heights wait.
2. **The human gates are the product, not a safety net**: the sheets and the scope; the scale and the outline; the biggest doubts, ten a job at most. The rest are marks on the draft.
3. **A narrow first draft**: floors, ceilings, inside walls and inside doors. The rest is named as not measured, never left out in silence.
4. **Every minute a person spends is counted**, by gate. The gate that costs most is automated first.
5. The parked pieces stay saved and are not reviewed one by one now. None is dropped before Florin has looked at it.

Changes in part: the order in [ADR 0125](0125-the-order-of-work-by-money.md); "about three a floor" in [ADR 0132](0132-ask-the-big-doubts-mark-the-small.md) becomes ten a job at most, by money.

## Not chosen

- The AI reads sizes straight off the sheet: it drops measured lines, our best safety. It may name, count and spot what is missing.
- Buying a measuring engine: a yardstick in the timed test, not a foundation.

## Consequences

- A gate asks for things code could sometimes find by itself. That costs minutes, and the clock shows how many.
- Four houses and one or two estimators give a direction, not proof.

# 0213. A measurement is done by five rules, and every job is measured two ways

Date: 2026-12-30. Status: **accepted** by Florin on 30 Dec 2026. On the five rules: "Yeah, but I would like to enforce that the 1 to 5 [...] that has to be a rule that every session picks up if they start doing measurement work."
Later the same day they asked that it not go into AGENTS.md, and named it for what it is: "that's actually what we need is the definition of done".
On the second measurement: "both should be in place because they are complementary. I don't want to compromise. I don't care it takes longer. I don't care it consumes more tokens. It stays in."
Design: [measurements](../architecture/design/measurements.md).

```mermaid
flowchart LR
    e["finished as an<br/>experiment"] -. "no longer<br/>counts" .-> d
    m["a measurement"] --> r{"five rules,<br/>all of them"} --> d["done"] --> g["joining them into<br/>one run is plain work"]
```

## Context

By 30 Dec about 65 branches held measurements built as separate experiments. Their scores came from different versions of the code, and the step from a drawing to its rooms was a prototype run by hand. Joining them became a project of its own.
Beside the tool, a session measured the same houses as a person would, blind to the tool. Laying the two side by side found faults on both sides: in at least 15 of 241 rooms the expected number was wrong and the tool right (7 looked at, 8 by the same rule); far more often the tool was wrong ([the count](../architecture/results/fresh-measure.md#who-was-wrong)).

## Decision

1. A measurement is done when it is in the product, runs on any house with nothing by hand, goes into the BIM model with its source and doubts, is compared with the second measurement on `main`, and is merged. All five. This is the definition of done for a measurement; the task contract in AGENTS.md stays the one for a task and does not change.
2. Every job is measured two ways in the product: by the tool, read twice; and by a second measurement that uses none of its code and sees none of its answers. The second raises doubts and changes no number.
3. Order of work: bring in the finished measurements; measure all known houses again on that one version, both ways; turn the prototype into product code with no number changed; only then new measurements.
4. A test holds what can be held by code; the manager checks the rest before a merge.

This changes the order in [ADR 0212](0212-one-run-with-human-gates-before-more-reading-rules.md): the measurements come before the joining, so the single run waits as it is. Its line "Roofs, stairs and heights wait" is lifted for what is already built and only has to be brought in. Its freeze on new reading rules and its three gates stand.

## Consequences

- No measurement is done today. The table says so.
- A job costs more time and more tokens.
- Both ways use the same AI to look, so they can be wrong together.

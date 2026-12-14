# 0065. The push review always uses sonnet

Date: 2026-12-14. Status: **accepted** (Florin, 14 Dec: "I use Sonnet. I don't think Haiku is smart enough to be
very constructive and adversarial in a balanced way."). Changes the model choice of
[ADR 0005](0005-team-and-review-loop.md) ("haiku for small code and test changes"). Flow: [loop](../architecture/design/loop.md).

## Context

14 Dec, cloud session, a 12-file change of 123 lines: the push gate picked haiku. Haiku read files for all 6 turns
(153,000 input tokens) and never gave its verdict (`error_max_turns`): the gate said "reviewer unavailable" on every
try and nothing could be pushed. The same review by hand with sonnet gave a checked verdict in 17 s and found a real
mistake (a doc said 3 houses where the rules register said 4).

```mermaid
flowchart LR
    diff["diff"] --> before{"ADR 0005:<br/>small code change?"}
    before -- yes --> h["haiku: 6 turns reading,<br/>no verdict"] --> blocked["push blocked"]
    diff --> now["ADR 0065: sonnet,<br/>every push"] --> v["ship / fix first"]
```

## Decision

1. `tools/review.py` `pick_model` returns sonnet for every review. Never haiku, not even by hand (Florin, 14 Dec:
   "haiku does ordinary work, nothing to do with reviewing"); `--model opus` by hand for a stronger read, and any
   other model raises.
2. Nothing else changes: same rubric, same 6 turns, same time limit, same verdicts.

## Options considered

1. **More turns for haiku (6 to 15).** Rejected: more of the same reading, and Florin wants a reviewer strong enough
   to be adversarial and fair.
2. **Skip the review when it is unavailable.** Rejected: the gate must not pass a change nobody reviewed.
3. **This decision.**

## Consequences

Each review costs more than a haiku one; a push is still one or a few calls. The one-week haiku vs sonnet
comparison of ADR 0005 is closed: sonnet.

The same branch (`claude/gates-guidelines`, W1.34) also makes the code-guidelines check of
[ADR 0067](0067-code-guidelines-and-early-validation.md) live: rule 7 of the code rubric, with `extract/` and
`evals/` reviewed as code.

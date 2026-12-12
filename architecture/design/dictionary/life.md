# Node life (one key set entry)

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md); moved by [stage 2](stages/2-keyset.md), [stage 3](stages/3-house.md), checked by [stage 4](stages/4-draft.md).

```mermaid
stateDiagram-v2
    [*] --> candidate: key set stage lists it
    candidate --> question: key set check (unknown type or code)
    candidate --> not_on_job: key set stage, with a reason
    candidate --> measured: house, with sources
    candidate --> question: house cannot measure it
    question --> measured: estimator answers (step 2, later)
    measured --> [*]
    question --> [*]
    not_on_job --> [*]
```

| Move | Stage | Check that fails if a node is left `candidate` |
|---|---|---|
| candidate to question or not on job | 2 key set | `check_keyset` (to build): every entry has a dictionary node, every schedule row is used once, counts equal the schedule, `not_on_job` has a reason |
| candidate to measured or question | 3 house | `check_house` (to build): every entry ends `measured` (each quantity with sources) or `question`; an entry still `candidate` after the house fails the house |
| none (reads only) | 4 draft | `keyed.check_ks` (exists) and `check_draft` (to build): every measured entry is in exactly one code line; every line is on a node or `<group>.other` |

A node of the dictionary that the key set does not list is simply not on this job; it is not an entry.

# Node life (one inventory entry)

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md); written by [stage 2](stages/2-keyset.md) and [stage 3](stages/3-house.md), checked by [stage 4](stages/4-draft.md).

Two files, two outcomes (changed 12 Dec after the deep dive, M1): the **frozen inventory** holds `listed`, `question`
or `not_on_job`; the **house's own output** holds `measured` or `question` per listed entry. After deep dive 2 (N1):
an unclear type is **listed** with type `to_confirm` and a type question, and is measured; `question` as an inventory
outcome is only for usual items with no evidence; `not_on_job` only for things the documents mark omitted or by
others. Nothing writes into the frozen file. `query` joins the two ([query.md](query.md)).

```mermaid
stateDiagram-v2
    state "inventory (frozen)" as KS {
        [*] --> listed: drawn or specified (type confirmed or to confirm)
        [*] --> question: usual item, no evidence
        [*] --> not_on_job: omitted or by others, with its page
    }
    state "house output" as HO {
        measured
        hquestion: question
    }
    listed --> measured: house, with sources
    listed --> hquestion: house cannot measure it
    question --> [*]
    not_on_job --> [*]
    measured --> [*]
    hquestion --> [*]
```

| Move | Stage | Check that fails |
|---|---|---|
| to listed, question or not on job | 2 inventory | `check_keyset` (to build): every entry has a dictionary node or `<group>.other`, every take-off schedule row is used once, counts equal the schedule, `not_on_job` has a reason |
| listed to measured or question | 3 house | `measurement.validate_house` (`every_listed_entry_has_a_result`; W1.36): every listed entry (not `other`) has a house result, `measured` (each quantity with sources) or `question` |
| none (reads only) | 4 draft | `keyed.check_ks` (exists) and `check_draft` (to build): every measured entry is in exactly one code line; every `other` entry is one item line; every line is on a node or `<group>.other` |

A node of the dictionary that the inventory does not list is simply not on this job; it is not an entry.
An estimator's answer to a question (step 2, later) is a new house result, not an edit of the inventory.

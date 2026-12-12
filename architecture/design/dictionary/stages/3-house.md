# Stage 3: house

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [levels.md](../levels.md) (measured_at, room ids, storeys), [life.md](../life.md),
[freeze.md](../freeze.md), [2-keyset.md](2-keyset.md). Next: [4-draft.md](4-draft.md).

```mermaid
flowchart LR
    frz[("keyset.json<br/>FROZEN")] --> house["3 house<br/>measures ONLY the listed entries<br/>at each node's measured_at"] --> res[("house results<br/>measured / question")]
    house --> qty[("house quantities<br/>with sources")] --> draft["4 draft"]
    house -. "a node not in the list" .-> cl[("change log")]
```

## Inputs and outputs

| Reads from the key set | Writes (its own files; never the key set) |
|---|---|
| every listed entry (not `other`), type `confirmed` or `to_confirm`; schedule rows and plan tags | a result per listed entry, `measured` or `question`; house quantities per entry (building, storey, room, layer) at the node's `measured_at`, each with sources; counts of plan tags with no schedule row; anything outside the list to the change log |

Counts: a house count that differs from the schedule is a **question**, not a fail (changed 12 Dec after the deep
dive, M3; was open question 5). Plan-tag counts come from the image, not the transcript (transcripts miss tags), and
tags match rows within their storey ([2-schedules.md](2-schedules.md), N8).

An entry with type `to_confirm` is measured like any other, from the drawing, with sources; only its type stays a
question (N1, AGENTS rule 4).

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | measure only the key set's listed entries, `to_confirm` ones included | `check_house`: a quantity on no entry fails; a listed entry with type `to_confirm` and no result fails | to build |
| Never | measure a node the key set does not hold, or an `other` entry | same check | to build |
| Must | give every quantity its sources (page, how measured) | `check_house`: a quantity with no sources fails | to build |
| Must | measure each node at its `measured_at` (room, storey, building or job), with building, storey, room and layer where they apply | `check_house`: a quantity at another level, or a key level not from the enums, fails (`keys.problems` for enums) | enums exist (`extract/keys.py`); levels to build |
| Never | store a storey total apart from its rooms, for a node measured at room | `check_house`: a storey quantity on a room-level entry fails (the total is computed) | to build (outline elements: open question 1) |
| Must | count plan tags with no schedule row | `check_house`: a tag listed in the key set with no count and no question fails | to build |
| Must | a count different from the schedule becomes a question | `check_house`: a measured count not equal to `expect_count` with no question fails | to build |
| Must | give every listed entry a result, `measured` or `question` | `check_house`: a listed entry with no result fails | to build |
| Never | write into the frozen key set, or add a node itself | `freeze` refuses the write; `check_house` fails a quantity off the list | to build |
| Must | send a thing found outside the list to the change log | `check_change_log`: each row has stage, page, what, proposed node | to build |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every listed entry has a result: `measured` (every quantity with sources) or `question` ([life.md](../life.md)).
- [Open question 1](../open-questions.md) (outline elements) is answered before this stage is built.

# Stage 3: house

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [levels.md](../levels.md), [life.md](../life.md), [freeze.md](../freeze.md),
[2-keyset.md](2-keyset.md). Next: [4-draft.md](4-draft.md).

```mermaid
flowchart LR
    frz[("keyset.json<br/>FROZEN")] --> house["3 house<br/>measures ONLY the key set's entries<br/>with sources"] --> draft["4 draft"]
    house -. "a node not in the list" .-> cl[("change log")]
```

## Inputs and outputs

| Reads from the key set | Writes |
|---|---|
| every entry | one or more house quantities per entry (building, storey, room, layer), each with sources; an entry it cannot measure becomes a question; a thing it finds that no entry holds goes to the change log |

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | measure only the key set's entries | `check_house`: a quantity whose node and type are on no entry fails | to build |
| Never | measure a node the key set does not hold | same check | to build |
| Must | give every quantity its sources (page, how measured) | `check_house`: a quantity with no sources fails | to build |
| Must | split by building, storey, room, and layer where the node has one | `check_house`: a key level missing or not from the enums fails (`keys.problems` for enums) | enums exist (`extract/keys.py`); levels to build |
| Never | store a storey total apart from its rooms | `check_house`: a storey quantity on an entry that has rooms fails (the total is computed, never stored) | to build (see open question 1) |
| Must | end every entry `measured` or `question` | `check_house`: an entry still `candidate` fails | to build |
| Never | add a node itself | `freeze` refuses the changed key set; `check_house` fails a quantity off the list | to build |
| Must | send a thing found outside the list to the change log | `check_change_log`: each row has stage, page, what, proposed node | to build |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- No entry is left `candidate`: each is `measured` (every quantity with sources) or `question` ([life.md](../life.md)).
- Open questions 1, 2 and 5 ([open-questions.md](../open-questions.md)) are answered before this stage is built.

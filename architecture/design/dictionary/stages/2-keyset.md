# Stage 2: job key set

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [levels.md](../levels.md), [life.md](../life.md), [freeze.md](../freeze.md),
[1-scan.md](1-scan.md). Next: [3-house.md](3-house.md) (after the short circuit in [6-score.md](6-score.md), evals only).

```mermaid
flowchart TD
    st[("transcripts/&lt;ref&gt;.md")] --> ks["2 job key set<br/>Claude reads the scan texts ONLY<br/>lists WHAT the job has, node by node<br/>types from schedules and codes"]
    dic[("dictionary.v2.json")] --> ks
    ks --> kc{"code checks<br/>every entry is a node<br/>every schedule row used<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- unknown --> q[("questions")]
    kc -- pass --> frz[("keyset.json<br/>FROZEN")]
    cl[("change log")] -. "rebuild key set, logged" .-> ks
```

## Inputs and outputs

| Reads from the key set | Writes |
|---|---|
| the dictionary; the scan texts | `keyset.json`: entries (node, type code, buildings, storeys, rooms, expected count), schedule rows, questions; then frozen |

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | read the scan texts only | `keyset_inputs()` records its input files; `test_keyset_reads_only_scan_texts` fails on any other input | to build |
| Never | read the firm's take-off, past jobs or the house | same check: any input outside `transcripts/` fails | to build |
| Must | list every thing the job has as a dictionary node | `check_keyset`: an entry whose node is not in the dictionary fails | to build (today's `nodes.check_keyset` checks enums and outcomes only) |
| Never | invent a node or a type | `check_keyset`: node not in the dictionary, or type not in the element's type list, fails | to build |
| Must | take types from schedules and codes, citing page and row | `check_keyset`: an entry with a type and no `type_source`, or a `type_code` not found in the cited page text, fails | to build |
| Never | take a type from free words | same check | to build |
| Must | use every schedule row once | `check_keyset`: a schedule row with no `used_by` fails | to build |
| Never | use a schedule row twice | `check_keyset`: a schedule row used by two entries fails | to build |
| Must | match counts to the schedule (nr) | `check_keyset`: `expect_count` not equal to the sum of its schedule rows' counts fails | to build |
| Never | change a schedule count | same check | to build |
| Must | write an unknown thing as a question | `check_keyset`: an entry with outcome `question` has a question record | to build |
| Never | force an unknown thing onto a near node | none in code (Claude's judgement); seen by the short circuit and the review | to build: review rubric line |
| Must | freeze after the checks pass | `freeze` writes `keyset.json` only when `check_keyset` is empty | to build (today's `nodes.freeze` writes without the check) |
| Never | change the key set after freeze | `freeze` refuses a second write with other scan or dictionary hashes | exists for house and dictionary hashes (`nodes.freeze`, `test_freeze_writes_once_and_refuses_another_house`); to build for the scan hash |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every entry is `question` or `not_on_job` (with a reason) or still `candidate` for the house ([life.md](../life.md)).
- `keyset.json` is frozen with the scan and dictionary hashes.

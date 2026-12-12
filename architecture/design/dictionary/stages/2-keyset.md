# Stage 2: job key set

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [levels.md](../levels.md) (type-source ladder), [life.md](../life.md),
[freeze.md](../freeze.md), [build.md](../build.md) (usual lists), [1-scan.md](1-scan.md).
Next: [3-house.md](3-house.md) (after the short circuit in [6-score.md](6-score.md), evals only).

```mermaid
flowchart TD
    st[("transcripts/ + specs.json")] --> ks["2 job key set<br/>Claude reads the scan outputs ONLY<br/>lists WHAT the job has, node by node<br/>types by the ladder"]
    dic[("dictionary.v2.json<br/>+ usual lists")] --> ks
    cl[("change log<br/>(rebuild only, once)")] -.-> ks
    ks --> kc{"code checks<br/>node, ladder label on page<br/>take-off schedule rows used<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- unknown --> q[("questions")]
    kc -- pass --> frz[("keyset.json, FROZEN<br/>listed / question / not_on_job")]
```

## Inputs and outputs

| Reads | Writes |
|---|---|
| the dictionary; `transcripts/` and `specs.json`; on a rebuild only, the change log | `keyset.json` (version, hashes, buildings with aliases, entries, schedule rows, questions); then frozen |

## Schedules (changed 12 Dec after the deep dive, M3)

- Each schedule gets a **kind** (enum in [levels.md](../levels.md)). Only take-off kinds (door, window, finish,
  build-up, sanitary) must be used row by row; a `not_takeoff` schedule (trees, pipe tables, revision tables) needs
  a reason; an `me_legend` (symbols, no count column) gives types, not counts.
- Two schedules of one thing: the **later revision wins**; two of the same revision that disagree are a question.
- **Tags are normalised** before any check (spaces and hyphens dropped: `D 01`, `D-01`, `D01` are one tag).
- Tags drawn on plans with no schedule row are listed and **counted by the house**, not by the schedule.

## Usual entries (C3)

From the dictionary's usual list for the job's building use, the key set may add nodes the documents do not show,
only as `question` with type source `usual for <use>`, **never with a quantity**.

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | read `transcripts/` and `specs.json` only (and the change log on a rebuild) | `keyset_inputs()` records its input files; `test_keyset_reads_only_scan_outputs` fails on any other input | to build |
| Never | read the firm's take-off, past jobs or the house | same check | to build |
| Must | list every thing the job has as a dictionary node or a `<group>.other` entry | `check_keyset`: an entry whose node is not in the dictionary fails | to build (today's `nodes.check_keyset` checks enums and outcomes only) |
| Never | invent a node or a type | `check_keyset`: node not in the dictionary, or type not in the element's type list, fails | to build |
| Must | type by the ladder, citing page and exact label | `check_keyset`: a type with no `type_source`, or a label not found in the cited page text, fails | to build |
| Never | take a type from words in general notes | same check (general notes are no rung) | to build |
| Must | use every take-off schedule row once; a `not_takeoff` row has a reason | `check_keyset`: a take-off row with no `used_by`, or a `not_takeoff` row with no reason, fails | to build |
| Never | use a schedule row twice | `check_keyset`: a row used by two entries fails | to build |
| Must | match counts to the schedule (nr), after tag normalising and the revision rule | `check_keyset`: `expect_count` not equal to the sum of its rows' counts fails | to build |
| Never | change a schedule count | same check | to build |
| Must | write an unknown thing, and a usual item, as a question | `check_keyset`: a `question` entry has a question record; a `usual` entry with a quantity fails | to build |
| Never | force an unknown thing onto a near node | none in code (Claude's judgement); seen by the short circuit and the review | to build: review rubric line |
| Must | put groups 0, 8, 9 and over on building `site`; every building alias resolves to one building | `check_keyset`: an unknown building name, or such a group on another building, fails | to build |
| Must | freeze after the checks pass | `freeze` writes `keyset.json` only when `check_keyset` is empty | to build (today's `nodes.freeze` writes without the check) |
| Never | change the key set after freeze, except one rebuild (version + 1, change-log hash, reason) | `freeze` refuses any other write | exists for house and dictionary hashes (`nodes.freeze`, `test_freeze_writes_once_and_refuses_another_house`); to build for scan, change log, version |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every entry is `listed`, `question` or `not_on_job` (with a reason) ([life.md](../life.md)).
- `keyset.json` is frozen with its version and the scan, dictionary and change-log hashes. It is a firm file: never in git.

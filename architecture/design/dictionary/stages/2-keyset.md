# Stage 2: job key set

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [levels.md](../levels.md) (ladder, axes), [life.md](../life.md),
[freeze.md](../freeze.md), [build.md](../build.md) (usual lists), [1-scan.md](1-scan.md).
**Read with:** [2-keyset-schema.md](2-keyset-schema.md) (the exact file, call and rules) and
[2-schedules.md](2-schedules.md) (schedule rows and tags, by code).
Next: [3-house.md](3-house.md) (after the short circuit in [6-score.md](6-score.md), evals only).

```mermaid
flowchart TD
    st[("transcripts/ + specs.json")] --> rows["code: schedule rows<br/>(2-schedules.md)"]
    st --> ks["2 job key set (Claude)<br/>lists WHAT the job has, node by node<br/>types by the ladder, or to confirm<br/>assigns kind and used_by to rows"]
    rows --> ks
    dic[("dictionary.v2.json")] --> ks
    cl[("change log<br/>(rebuild only, once)")] -.-> ks
    ks --> kc{"code checks<br/>node, label on page,<br/>axes, rows assigned,<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- pass --> frz[("keyset.json, FROZEN<br/>listed / question / not_on_job")]
```

## Inputs and outputs

| Reads | Writes |
|---|---|
| the dictionary; `transcripts/`, `specs.json`, code's schedule rows; on a rebuild only, the change log | `keyset.json` as in [2-keyset-schema.md](2-keyset-schema.md); then frozen |

## Changed 12 Dec after deep dive 2

- **N1: an unclear type never blocks measuring.** A thing the documents show, with no rung for its type, is
  `listed` with type `to_confirm` and a type question. The house measures it with sources; only the type is asked.
  `question` as an outcome is kept for usual items with no evidence at all.
- **N2:** code builds the schedule rows; Claude sets only kinds and `used_by` ([2-schedules.md](2-schedules.md)).
- **N3:** a type is the combination of its element's axes (doors: location class x fire rating). Rows that differ
  on an axis never share an entry.
- **N4:** spec items and plan labels are rungs; every entry carries a `locator` (where it is drawn) or a question.
- **N6:** usual entries stay questions, reported apart, and count toward no bar ([build.md](../build.md)).

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | read `transcripts/`, `specs.json` and code's rows only (and the change log on a rebuild) | `keyset_inputs()`; `test_keyset_reads_only_scan_outputs` | to build |
| Never | read the firm's take-off, past jobs or the house | same check | to build |
| Must | list every thing the documents show as a node or a `<group>.other` entry | `check_keyset`: an entry whose node is not in the dictionary fails | to build (today's `nodes.check_keyset` checks enums and outcomes only) |
| Never | invent a node or a type | `check_keyset`: type not in the element's list, or axis values not the row's, fails | to build |
| Must | type by the ladder, citing page (or spec item) and exact label | `check_keyset`: a confirmed type whose label is not in the cited page text fails | to build |
| Never | take a type from `## Notes` only | `check_keyset`: a label found only under `## Notes` fails | to build |
| Must | give an unclear type `to_confirm` plus a type question, and keep the entry listed | `check_keyset`: a `to_confirm` entry with no type question, or a drawn thing made `question`, fails | to build |
| Must | give every entry a locator, or a locator question | `check_keyset`: neither fails | to build |
| Must | keep rows that differ on an axis on different entries | `check_axes`: rows with different axis values on one entry fail (also N10) | to build |
| Must | assign every take-off row once; a `not_takeoff` schedule has a reason | `check_keyset` (see [2-schedules.md](2-schedules.md)) | to build |
| Must | match counts to the schedule (nr) | `check_keyset`: `expect_count` not equal to the sum of its rows' counts fails | to build |
| Must | add usual items only as `question`, never with a quantity, never counted on a bar | `check_keyset`: a `usual` entry with another outcome or a quantity fails | to build |
| Never | force an unknown thing onto a near node | none in code (Claude's judgement); seen by the short circuit and the review | to build: review rubric line |
| Must | write `not_on_job` only for a thing the documents mark omitted or by others, with its page | `check_keyset`: `not_on_job` with no page fails | to build |
| Must | put groups 0, 8, 9 and over on building `site`; every alias resolves to one building; `uses[]` cited | `check_keyset`: an unknown building, such a group elsewhere, or a use with no page fails | to build |
| Must | freeze after the checks pass, with the output hash | `freeze` writes only when `check_keyset` is empty | to build (today's `nodes.freeze` writes without the check) |
| Never | write over a frozen key set, except one rebuild per run | `freeze` refuses ([freeze.md](../freeze.md)) | exists for house and dictionary hashes (`nodes.freeze`, `test_freeze_writes_once_and_refuses_another_house`); to build for the rest |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- On F-008 and F-012: every take-off schedule row assigned; every drawn thing listed (confirmed or to confirm).
- `keyset.json` frozen in its run folder with all hashes. It is a firm file: never in git.
- Needs dictionary v2 first ([build.md](../build.md)); see [open question 13](../open-questions.md).

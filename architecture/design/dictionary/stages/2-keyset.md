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
| Must | read `transcripts/`, `specs.json` and code's rows only (and the change log on a rebuild) | `extract/keyset.py` `keyset_inputs()`; `test_keyset_reads_only_scan_outputs` | exists |
| Never | read the firm's take-off, past jobs or the house | same check | exists |
| Must | list every thing the documents show as a node or a `<group>.other` entry | `keyset.check_keyset`: an entry whose node is not in the dictionary fails (`test_node_not_in_dictionary`) | exists |
| Never | invent a node or a type | `check_keyset`: type axes not the node's (`test_type_axes_must_be_the_nodes`); rows that differ on fire or material on one entry (`check_axes`) | exists |
| Must | type by the ladder, citing page (or spec item) and exact label | `check_keyset`: a confirmed type whose label is not in the cited page text fails (`test_label_not_on_page_fails`) | exists |
| Never | take a type from `## Notes` only | `check_keyset` (`test_label_only_in_notes_fails`) | exists |
| Must | give an unclear type `to_confirm` plus a type question, and keep the entry listed | `check_keyset` (`test_to_confirm_needs_a_type_question_and_stays_listed`, `test_usual_only_as_question`) | exists |
| Must | give every entry a locator, or a locator question | `check_keyset`: neither fails (`test_locator_or_locator_question`) | exists |
| Must | keep rows that differ on an axis on different entries | `check_axes`: rows with different fire or material on one entry fail (`test_rows_that_differ_on_fire_never_share_an_entry`); location is a class Claude gives, so its printed text may differ | exists |
| Must | assign every take-off row once; a `not_takeoff` schedule has a reason | `check_keyset` (`test_every_row_assigned_once_and_only_code_rows`, `test_schedule_kind_and_not_takeoff_reason`) | exists |
| Must | match counts to the schedule (nr) | code sets `expect_count` from the rows (`fill_counts`); `check_keyset` fails a mismatch (`test_expect_count_is_its_rows`) | exists |
| Must | add usual items only as `question`, never with a quantity, never counted on a bar | `check_keyset` (`test_usual_only_as_question`, `test_no_quantity_in_a_key_set`) | exists |
| Never | force an unknown thing onto a near node | none in code (Claude's judgement); seen by the short circuit and the review | to build: review rubric line |
| Must | write `not_on_job` only for a thing the documents mark omitted or by others, with its page | `check_keyset` (`test_not_on_job_needs_a_page`) | exists |
| Must | put groups 0, 8, 9 and over on building `site`; every alias resolves to one building; `uses[]` cited | `check_keyset` (`test_site_groups_and_buildings`); uses cited by label check | exists |
| Must | freeze after the checks pass, with the output hash | `keyset.freeze` writes only when `check_keyset` is empty, with the output hash (`test_freeze_writes_once_only_when_checks_pass`) | exists |
| Never | write over a frozen key set, except one rebuild per run | `keyset.freeze` refuses a second write except version 2 with a change-log hash; `keyset.verify` catches a hand edit | exists |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- On F-008 and F-012: every take-off schedule row assigned; every drawn thing listed (confirmed or to confirm).
- `keyset.json` frozen in its run folder with all hashes. It is a firm file: never in git.
- Needs dictionary v2 first ([build.md](../build.md)); see [open question 13](../open-questions.md).

## As built (12 Dec 2026, E44; `extract/keyset.py`, `extract/prompts/keyset.v1.md`, `tests/test_keyset.py`)

- `python -m extract.keyset OUT --job F-0xx` writes `OUT/keyset/keyset.v1-dictionary.v2/` (`keyset.json` frozen,
  `rows.json`, `calls.json`, `changelog.json`); a failing answer is sent back once with its problems, then written
  as `keyset.failed.json` and `problems.json`, never frozen.
- **Page text** for the label check: the transcript body without `## Notes` and without the json block, plus the
  json block's table cells, tags and rooms; for a spec item, its item, spec, applies-to and basis text. Labels match
  in lower case with spaces collapsed and markdown stars and quotes dropped.
- `to_confirm` entries may sit on any node of their element; their axes are not checked (the type is the question).
- An empty model answer (an API error, a usage limit) stops the run loudly: no code-only key set.
- Short circuit: `evals/short_circuit.py` reads the dictionary build's firm placements (one node per firm line) and
  reports three shares: all lines, counted (allowances, running items, groups 9 to 13, options and provisional sums
  apart, as the build's coverage) and lines with a document source. The document-source mark uses
  `sources_map.schedule_kinds` with the key set's schedule kinds (code rows of a take-off schedule); work sections
  and sheet kinds have no map yet, so that share covers schedule-typed elements only.

## As built: double counts (13 Dec 2026, E50)

Coordinator's order for Florin, after the rung-2 deep dive on F-008:

- `keyset.conflicts`: two listed area entries (m2) in different elements that name the same material at the same
  place (face where layers stack, building, storey) count it twice. The material comes from the node's type and
  id, never from its description, which names its neighbours ("wrap over sheathing").
- **Keeping one:** a whole build-up is kept over a part layer. Two whole build-ups conflict only when one is a
  composite that names all the other's materials and more (a rendered frame holds the frame); the composite is
  kept.
- `keyset.resolve_conflicts`, by code after the model: the other entry becomes outcome `question` with
  `counted_in: <kept id>` and an `other` question, "counted in X?". This extends the contract: outcome `question`
  was for usual items only. The check accepts `counted_in` only with a listed entry kept and its question asked.
- **Rebuilds:** each one is the next version, through the change log (`--general-rebuild`, `--conflict-rebuild`).
  `--conflicts` lists the double counts of a frozen key set.
- **First run, 6 work jobs:** F-008 has 3: the softwood frame inside the rendered frame wall, and the acoustic and
  plasterboard ceilings under the board ceiling on frame. F-008 is now version 3. F-011 has 2 (ceilings). F-012,
  F-007, F-002 and F-009 have none.

### Two layers, and the house check (13 Dec 2026, E52)

Rung-3 deep dive, F-008: the same 2,874 m2 of wall board sat under the partition board (2.7.1) and the wall finish
(3.1.1), from the same 69 house quantities.

```mermaid
flowchart LR
    ks[("key set")] --> c["conflicts: two layers,<br/>different elements,<br/>one names only the other's materials"]
    c --> r["keep the build-up's layer<br/>(lower NRM group);<br/>other: 'counted in X?'"]
    h[("house.json")] --> s["shared_quantities:<br/>same storey, room, value;<br/>different elements, same material"]
    s --> rep["report only (--conflicts --house)"]
```

- **Two layer entries** (neither a whole build-up) of different elements now conflict when one names only
  materials the other names. The build-up's layer is kept: the lower NRM group (a partition's board, 2.7, over a
  wall finish, 3.1), else the one naming more. Stairs (2.4) are left out: a stair soffit sits beside a room's
  ceiling, never on it.
- **House check**, `keyset.shared_quantities(house, dic)`: two entries of different elements, the same material
  family, whose m2 quantities are the same measurements (storey, room, value) for half or more of the smaller.
  Layers of one element (board, skim, paint) share areas by right and are never flagged. It reports; it changes
  nothing. `python -m extract.keyset OUT --job F-0xx --conflicts --house RUN/house.json`.
- **Run on 6 jobs:** F-008 e78 in e73 (now version 4). F-011 e277 in e270 and F-012 e108 and e201 in e99, plus
  F-012 roof insulation e58 in e44: listed, not re-frozen (see the log, E52). The house check on the 8 rung-2 and
  rung-3 runs finds only F-008 e73 and e78 (69 quantities, 2,753 and 2,874 m2).


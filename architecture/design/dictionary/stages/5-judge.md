# Stage 5: judge

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026. Built 13 Dec on dictionary v2.2 (`evals/judge_node.py`, prompt `node_place.v2.md`; E78).
Depends on: [model.md](../model.md), [4-draft.md](4-draft.md); ADR 0056 (the node judge). Next: [6-score.md](6-score.md).
**Read with:** [5-judge-compare.md](5-judge-compare.md) (tagging, provisional lines, votes on sets, compare rules, control and noise, exactly).

```mermaid
flowchart LR
    draft["4 draft"] --> judge["5 judge"] --> score[("6 score<br/>ledger")]
```

## Inputs and outputs

| Reads from the inventory | Writes |
|---|---|
| the job's entries, only to check where a placed firm line fell (on our list or not) | node placements of firm lines, once per job (laptop), groups, verdicts |

## Judge detail

```mermaid
flowchart TD
    firm["firm lines<br/>(ideal set, laptop)"] --> tag["tag (exists): nrm-tags.json,<br/>kinds.json, area-tags.json"]
    tag --> prov["provisional / prelim lines<br/>to 9.other"]
    tag --> place["model places each line, once per job<br/>on one or more nodes of its group, or other<br/>wrong group or no group: all nodes<br/>3 votes, node in 2 of 3, memo"]
    dic[("dictionary nodes")] --> place
    place --> onks{"code: placed node<br/>in our inventory?"}
    ks[("keyset.json")] --> onks
    onks --> sc["short circuit<br/>(6-score.md)"]
    ours["our lines<br/>(node column from the draft)"] --> grp
    place --> grp["code: groups of nodes<br/>(a joined line, ours or the firm's,<br/>joins its nodes)"]
    grp --> cmp["code compares node with node<br/>quantity right, money right,<br/>count once"]
    cmp --> out[("judge-flow.json<br/>judge_mode: node")]
    place --> log[("node-tags.json<br/>every placement, laptop")]
    ctl["wrong-job control<br/>(another job's draft)"] --> cmp
    noise["judge noise<br/>(same firm lines placed twice,<br/>no memo)"] --> place
```

- The model **only places** a line on a node or on `other`. It never pairs our lines with the firm's (ADR 0056).
- **Candidates are fixed** (changed 12 Dec after the deep dive, C4): every dictionary node of the line's group, never
  our inventory. Each firm line is placed **once per job**, so the memo stays stable across drafts and inventories.
  Code then checks whether the placed node is in our inventory; the short circuit uses the same placement.
- **A set of nodes** (M4): a firm line that spans types, layers or elements is placed on each node it covers; code
  joins them into one group, as for our joined lines (`node_groups`).
- **Provisional sums and prelims** (N9): placed only on `9.other` (or a `9.x.other`), never on a measured node.
- **Wrong group, no group** (N9): placed again against all dictionary nodes, so a set may cross groups.
- Code does every comparison: quantity right, money right, count once, with the judge v3 rules written out in
  [5-judge-compare.md](5-judge-compare.md).
- The wrong-job control and the judge-noise check run beside every scoring that is reported. A control above its
  bar (rules register, 10% to start) stops the result from counting.

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | the model places each firm line on a node or `other`, 3 votes, memo | `judge_node.vote` (tie is other), `test_vote_majority_tie_is_other`, `test_no_memo_asks_again_and_keeps_the_saved_answers` | exists |
| Must | candidates are all dictionary nodes of the line's group, never our inventory | `judge_node.candidates` (group nodes of dictionary v2); `test_candidates_ignore_the_key_set` | exists |
| Must | each firm line placed once per job; the memo key holds no inventory | `judge_node.firm_placements`; `test_one_placement_per_job_across_drafts` | exists |
| Must | a firm line may sit on a set of nodes (a node kept when in 2 of 3 votes); code joins them into one group | `judge_node.vote`, `node_groups`; `test_firm_line_on_two_nodes_joins_them`, `test_set_vote_two_of_three` | exists |
| Must | provisional and prelim firm lines go to `9.other` (or a `9.x.other`) only | `judge_node.provisional`; `test_provisional_never_on_a_work_node` | exists |
| Must | a wrong-group or no-group line is placed again against all nodes | `judge_node.place` (second round); `test_no_group_line_placed_against_all_nodes` | exists |
| Never | place a firm line by looking at our inventory | same as the candidates test | exists |
| Never | let the model pair lines or judge quantities | `judge_flow.load_flow(judge=)` refuses another judge; `test_readers_refuse_mixing_judges` | exists |
| Must | code compares node with node: quantity right, money right, count once | `test_joined_line_joins_its_nodes_into_one_group`, `test_made_up_job_end_to_end` | exists |
| Must | run the wrong-job control beside each reported score, with its bar | `test_wrong_job_control_scores_low` (made-up job); `evals/controls.json` pairs and bar, `judge_node.control_run`, `control_rises` (`test_control_run_copies_the_paired_draft`); `--control` on a scoring | exists; a gate that refuses a ledger row without a control is to build (parking lot) |
| Must | run the judge-noise check beside each reported score | `judge_node.noise` (`--place --no-memo`, then `--noise`); `test_noise_counts_lines_whose_set_changed` | exists; a ledger column for it is to build (parking lot) |
| Never | report a score without the control and noise check | none in code; the manager review checks it | to build (with the two rows above) |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every reported score has its wrong-job control and judge-noise run beside it.

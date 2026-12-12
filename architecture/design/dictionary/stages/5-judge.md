# Stage 5: judge

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md), [4-draft.md](4-draft.md); ADR 0056 (the node judge). Next: [6-score.md](6-score.md).

```mermaid
flowchart LR
    draft["4 draft"] --> judge["5 judge"] --> score[("6 score<br/>ledger")]
```

## Inputs and outputs

| Reads from the key set | Writes |
|---|---|
| the job's entries (the nodes the firm lines can fall on) | node placements of firm lines (laptop), groups, verdicts |

## Judge detail

```mermaid
flowchart TD
    firm["firm lines<br/>(ideal set, laptop)"] --> tag["tag by code: NRM group,<br/>storey, layer"]
    tag --> place["model places each line<br/>on a node of its group, or other<br/>3 votes, majority, memo"]
    dic[("dictionary nodes")] --> place
    ours["our lines<br/>(node column from the draft)"] --> grp
    place --> grp["code: groups of nodes<br/>(a joined line joins its nodes)"]
    grp --> cmp["code compares node with node<br/>quantity right, money right,<br/>count once"]
    cmp --> out[("judge-flow.json<br/>judge_mode: node")]
    place --> log[("node-tags.json<br/>every placement, laptop")]
    ctl["wrong-job control<br/>(another job's draft)"] --> cmp
    noise["judge noise<br/>(same draft judged twice,<br/>no memo)"] --> place
```

- The model **only places** a line on a node or on `other`. It never pairs our lines with the firm's (ADR 0056).
- Code does every comparison: quantity right, money right, count once, with the same rules as judge v3.
- The wrong-job control and the judge-noise check run beside every scoring that is reported. A control that rises
  stops the result from counting.

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | the model places each firm line on a node or `other`, 3 votes, memo | `judge_node.vote` (tie is other), `test_vote_majority_tie_is_other`, `test_no_memo_asks_again_and_keeps_the_saved_answers` | exists |
| Must | candidates are the job's key set entries in the line's group | `test_candidates_are_the_job_key_set` | to build (today: every node of the group) |
| Never | let the model pair lines or judge quantities | `judge_flow.load_flow(judge=)` refuses another judge; `test_readers_refuse_mixing_judges` | exists |
| Must | code compares node with node: quantity right, money right, count once | `test_joined_line_joins_its_nodes_into_one_group`, `test_made_up_job_end_to_end` | exists |
| Must | run the wrong-job control beside each reported score | `test_wrong_job_control_scores_low` (made-up job); the real control on each reported scoring | test exists; a gate that refuses a ledger row without a control is to build |
| Must | run the judge-noise check beside each reported score | none in code | to build: a ledger column for the noise run |
| Never | report a score without the control and noise check | none in code; the manager review checks it | to build (with the two rows above) |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every reported score has its wrong-job control and judge-noise run beside it.

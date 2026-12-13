# 0056. The node judge: the model places lines on nodes, code compares

Date: 2026-12-12. Status: **proposed; scored once (E42), on hold while the data dictionary is redesigned** (W1.34, Florin's decision 12 Dec,
through the coordinator). Builds on ADR 0052 (one key from draft to score), ADR 0053 (count mode recorded) and
ADR 0055 (data dictionary and job key set).

## Context

The pair judge (judge v3) asks the model to match each firm piece to one of our lines. Its groups then decide
quantity right. That makes the score depend on how the model pairs wordings. E40 and E41 showed the cost: 23 of
F-011's lost lines kept the same quantity but were grouped with other firm lines, and 6 were grouped elsewhere.
E38 showed that mending the judge's groups by key afterwards does not help. Draft v12 already puts each of our
lines on a node of the data dictionary.

## Decision

```mermaid
flowchart LR
    dic[("dictionary.v1.json<br/>nodes by NRM 1 group")] --> place
    firm["firm lines<br/>+ NRM 1 code, kind"] --> place["model: place each line<br/>on a node of its group, or other<br/>3 votes, memo"]
    ours["our lines"] -->|"draft v12: node column"| groups
    ours -->|"no node (older drafts)"| place
    place --> groups["code: groups of nodes<br/>(a joined line joins its nodes)"]
    groups --> score["code: quantity right, money right,<br/>count-once (same rules as judge v3)"]
    place --> log[("node-tags.json<br/>every firm placement, laptop")]
    score --> jf[("judge-flow.json<br/>judge_mode: node")]
```

1. **The model only places.** `python -m evals.judge_node` asks the model one question per line: which node of the
   line's NRM 1 group does it measure, or "other" (prompt `node_place.v1.md`). The answer is 3 votes and the
   majority wins. A tie, an answer outside the list, or no node in the group gives `<group>.other`. It never
   forces a line onto a node. Answers are remembered in `node-memo.json` beside the ideal set while the line's
   words, unit, candidates and prompt stay the same. Every firm placement, with its votes, is logged in
   `node-tags.json` beside the ideal set (laptop only).
2. **Our lines bring their own node.** Draft v12 writes a `node` column in `takeoff.csv` (`+` between the nodes of a
   joined line). Lines without one (older drafts, such as the sm runs) are placed by the same model step, so
   old and new drafts can be judged the same way.
3. **Code compares.** Nodes that one line sits on together form one group. Quantity right, money right and
   count-once use the same rules as judge v3 (`qty_right`, `count_once`, `money_right`), on these groups. The
   model never pairs our lines with the firm's.
4. **The mode is recorded, and readers refuse a mismatch.** `judge-flow.json` records `judge_mode`: `pair`, which
   is also assumed for every file before this ADR, or `node`. `load_flow(..., judge=)` refuses another judge.
   McNemar refuses a side that mixes judges, and two sides with different judges. Readers that need the pair
   judge's matches (`miss_buckets`, `drawn_check`) refuse a node file. Neither judge writes over the other's file:
   the node judge runs on a copy of the run. Rescore and money right rebuild node groups from the saved placements,
   in code. Ledger rows from the node judge carry count mode `node-<mode>`, so they never mix with pair rows.

## Consequences

- One fixed set of nodes on both sides: the score no longer depends on how the model pairs wordings.
- A node is coarser than a firm line (all facing types on one external-wall node). Quantity right is per node
  group: per-type splits inside a node do not count against us, and do not count for us either.
- The wrong-job control must stay low under this judge: a made-up control is in the tests. The real control
  (F-007's draft judged as F-011) runs with the first scoring.
- First scoring (E42, 12 Dec): v12 against the old route (sm), node judge, by line: lost 19, won 113,
  pooled p < 0.0001, no job worse; money lost 14, won 94. Wrong-job control (F-007 drafts as F-011): 14 and
  20 of 420 right (3%, 5%). Judge noise, one draft judged twice with no memo: 23 lost, 9 won by line
  (p 0.02, mostly F-011), about 5% of lines flip; the noise is in where firm lines are placed. Most firm lines
  land on "other" (F-011 208 of 553 placements on a node), so the dictionary is too thin for the firm's lines.
  Florin paused the work on 12 Dec to redesign the data dictionary first; this ADR waits for that.

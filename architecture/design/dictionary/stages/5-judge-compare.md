# Stage 5: how firm lines are tagged, placed and compared, exactly

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026. Built 13 Dec (`evals/judge_node.py`, E78).
Read with: [5-judge.md](5-judge.md), [model.md](../model.md). Written 12 Dec after deep dive 2 (N9 and the context
check, stage 5), so the worker guesses nothing. Laptop files sit beside the ideal set; none goes in git.

```mermaid
flowchart LR
    ideal[("ideal set<br/>takeoff.csv")] --> tag["1 tag (exists)<br/>nrm-tags.json: NRM code<br/>kinds.json: measured / package<br/>area-tags.json: faces, storey, layer"]
    tag --> prov{"2 provisional<br/>or prelim?"}
    prov -- yes --> bucket["9.other<br/>(provisional, prelims)"]
    prov -- no --> place["3 place (model)<br/>group nodes; wrong group<br/>or no group: all nodes"]
    place --> vote["4 votes on sets<br/>node in >= 2 of 3"]
    vote --> tags[("node-tags.json<br/>node-memo.json")]
    tags --> cmp["5 compare (code)<br/>groups, quantity right,<br/>money right, count once"]
    cmp --> jf[("judge-flow.json")]
```

## 1. Tag (exists, `evals/judge_nrm.py`, `evals/kinds.py`, `evals/count_once.py`)

- `nrm-tags.json`: each firm line's NRM 1 code, keyed like `judge_nrm._key` (section, description, unit).
- `kinds.json`: `measured` or `package` per line. `area-tags.json`: faces, storey and layer, used only by count once.

## 2. Provisional sums and prelims (N9)

Code flags a firm line provisional when its own section is A54, or its words start as a provisional or PC sum or an
allowance (`judge_flow.NAMED_ONLY`); prelims when its section is A10 to A53. A flagged line is placed on `9.other`
(provisional and prelims; NRM 1 puts prelims in group 9), **never on a work node**, whatever its NRM tag.

## 3. Place

- **Candidates**: every dictionary node of the line's NRM group, plus `other`. Never our inventory.
- The model may answer **"wrong group"**. That line, and a line with no group (tag `other`), is placed again against
  **all** dictionary nodes. So a set may cross groups (external and communal doors).
- **Our lines**: the draft's node column is used when every id in it is a node of the dictionary in use. A draft's
  `other`, or an id of another dictionary version (draft v12 wrote v1 ids), is placed by the model as a firm line is,
  so the judge never takes a draft's own "no node" as final.
- **Sections**: the firm's sections are its own headings, not NRM codes, on the work jobs today; so the A10 to A54
  rule rarely fires and the words rule does the work (E78).
- **Once per job** per dictionary version and prompt: the memo key is the line key + candidate ids + prompt hash
  (`judge_node.py`, as today). All drafts and the short circuit read the same placements.

## 4. Votes on sets

Each of 3 votes returns a set of nodes. A node is in the final set when **at least 2 of 3** votes include it. An
empty set is `<group>.other`. Every vote is kept in `node-tags.json`.

## 5. Compare (code; the judge v3 rules, `evals/judge_flow.py`, `evals/money_right.py`, `evals/count_once.py`)

1. **Groups**: nodes joined by any line, ours (`+`) or the firm's (a set), are one group (union-find, `node_groups`).
2. **Our side**: every line of ours on a node of the group, whatever its building, storey, room or layer, adds to
   the group (summed to the node first).
3. **Count once** (`once` on): keyed lines count each faces per storey once whatever their layers; un-keyed areas
   within 0.5% of one already counted are a layer of it; runs, counts, volumes and weights add; a wall counts once,
   not per leaf.
4. **Generic nodes** (E79): a group that holds an `other` or a node whose type is `unspecified` on every axis is
   never right: such a node cannot prove a match. Its lines stay in the base (they count as missed).
5. **Quantity right**: the base is the firm's `measured` lines with a quantity and a unit other than `item`. A line is
   right when its group's total of ours in that unit is within **25%** of the firm's total in that unit.
6. **Money right**: the same rule, each line weighted by the firm's own money for it (`mr-weights/<job>.json`,
   laptop); the share of counted money. Jobs with no prices: none.
7. `judge-flow.json` (`plain/`): `score` (with `judge_mode: node`), `nodes` (`firm`, `ours`), `qty_groups`.
8. **Code pull** (pair judge only, ADR 0081, proposed, replacing ADR 0076's sub-code rule; `--pull`, count mode
   `+pull`; `judge_flow.code_pull`), after the match and the storey join:
   - **Family pull**: a line of ours the judge left in no group joins the one group that holds a line of ours of its
     item family (`judge_flow.family`: the node stem, or the alias table, e.g. towel warmer ~ towel rail, level
     shower ~ shower tray) in the same NRM 1 element (`x.y`), and a firm line in its unit. Never a different item
     that only shares the sub-code (radiators beside a towel rail: F-007, within 10% 20 -> 19 of 46 under ADR 0076).
     A line with no node, or on an `other` or `general` node, is never pulled.
   - **One candidate**: a firm group with no line of ours takes the one line of ours still in no group of its
     sub-code and unit (and room, when both name one). Two candidates: nothing moves.
   Two groups qualify: the line stays out. A grouped line never moves; firm lines never move; count once still
   applies. Logged in `judge-flow.json` `code_pulls` (`pulled`, `paired`, `left_out`). Off in the headline until the
   wrong-job control, run with `--pull`, stays under its bar (T-L1-09 rises: one family split; T-L1-10 stays at 0%).

## Control and noise

- **Wrong-job control**: the job's firm lines judged against a fixed other work job's draft (F-011 against F-007's,
  as in E42; the others in `evals/controls.json`, to build). It "rises" when its quantity-right share passes the
  bar in the [rules register](../../rules-register.md) (start 10%, a guess; E42 gave 3% and 5%).
- **Judge noise**: the **same firm lines placed twice with no memo**; report the share of lines whose node set
  changes (E42: about 5%).

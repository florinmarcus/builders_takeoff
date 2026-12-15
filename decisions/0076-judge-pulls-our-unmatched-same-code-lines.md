# 0076. Judge pulls our unmatched lines of the group's NRM 1 sub-code and unit

Superseded in its rule by [ADR 0081](0081-code-pull-by-item-family.md) (pull by item family; F-007: this rule made
within 10% 20 -> 19 of 46). Its flag, log and gates stay.

Date: 2026-12-15. Status: **proposed** (manager's brief, Florin approved the item W1.54 on 15 Dec; Florin accepts or
changes the rule). Builds on ADR 0053 (count mode recorded), ADR 0059 (storey join, the same kind of mend),
ADR 0066 (tech golden case), ADR 0074 and 0075 (bands, target 85% within 10%).

## Context

- The pair judge matches each firm line to some of our lines; code joins them into item groups (`match_groups`).
- Deep dive of F-007 (key set v3, 15 Dec; numbers only): firm group NRM 5.8.2 in nr (R49 10 nr; R52 + R53 6 nr).
  Our sockets sit on 3 dictionary nodes, and one line of ours of the same sub-code and unit (6 nr) was in no group.
  The groups compare 6 vs 2 and 10 vs 1 (both over 50%). With that line in the group, R52 / R53 is within 10%.
- A line the judge left in no group never counts anywhere, so the item is compared on a part of our count.

## Decision

```mermaid
flowchart LR
    m["judge's groups<br/>(after storey join)"] --> u{"our line in<br/>no group?"}
    u -- yes --> c{"groups with a firm line<br/>of its sub-code x.y.z and unit,<br/>and a line of ours"}
    c -- "exactly 1" --> p["pulled in<br/>(logged: ref, group, why)"]
    c -- "2 or more" --> l["left out<br/>(logged)"]
    c -- "0" --> s["stays out"]
    p --> q["qty_right, count once"]
```

1. After the match (and after `storey_join`), plain code (`judge_flow.code_pull`) pulls a line of ours into a group
   when all hold: the judge put it in no group; it has a quantity, a unit and a code of three levels or more; the
   group holds a firm line of the same sub-code (`x.y.z`) and unit; the group already holds a line of ours (a group
   the judge found nothing for stays not found).
2. Exactly one group must qualify. If two or more do, the line stays out and is logged. A line in a group never
   moves; firm lines never move. Count once still applies to the group.
3. Every pull and every left-out line is written to `judge-flow.json` (`code_pulls`: `pulled` and `left_out`, each
   with ref, group and why); the score holds the count (`code_pulls`).
4. Behind a flag, `--pull` (`qty_compare rescore`, `money_right`, `ledger add-qty`, `scorecard`), on saved matches,
   no model call, so old runs can be rescored. Count mode gets `+pull` (`once+pull`, `once+join+pull`), so a pulled
   score and an unpulled one never mix in a compare (ADR 0053).
5. The pair judge's groups only: a node-judge file is refused (`ModeError`).
6. Off in the headline until a rung shows it: the wrong-job control (`scorecard --wrong ... --pull`,
   `judge_node.control_rises`, bar 10%) run with `--pull` on both sides must stay under its bar, and McNemar on
   within 10% must say better on the work jobs. Then Florin turns it on.

## Consequences

- The rule **can** lift a wrong-job control: a smaller house's unmatched socket line can make up the firm's count
  (tech golden T-L1-09 control: 0% to 50%, the check flags it). The guards (the judge's own group must hold a line of
  ours; one group only) narrow it but do not rule it out, so the control is a gate on turning it on.
- A pull can push a group over the firm's total (our line was a different thing filed under the same sub-code).
  The bands show it; the log names the line for the deep dive.
- Rule in the [rules register](../architecture/design/rules-register.md); case T-L1-09 in the
  [golden bug register](../architecture/design/tech-golden.md).

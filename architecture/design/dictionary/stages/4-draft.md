# Stage 4: draft

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md) (`other` entries), [levels.md](../levels.md) (`line_at`), [life.md](../life.md), [freeze.md](../freeze.md),
[3-house.md](3-house.md). Next: [5-judge.md](5-judge.md).

```mermaid
flowchart LR
    house["3 house"] --> draft["4 draft<br/>code: one line per entry at line_at<br/>other entries: item lines<br/>Claude: words and questions only"] --> judge["5 judge"]
    draft -. "a node not in the list" .-> cl[("change log")]
```

## Inputs and outputs

| Reads from the key set | Writes |
|---|---|
| every entry, its house result and quantities | one code line per measured entry, split at the node's `line_at` (room, storey, building or job: never per room unless the node says so, changed 12 Dec after the deep dive, m5); one item line per `other` entry (unit `item`, or `week` for prelims given in weeks, our words, flags `option` / `provisional` shown, M7); Claude adds words and questions only |

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | code writes one line per measured entry and split, with its full key | `check_ks`: a measured instance no line holds fails | exists (`keyed.check_ks`, `test_code_writes_one_line_per_instance_and_the_checks_pass`); key levels type, building, room to build |
| Never | let Claude write a number | `keyed.house_line` (called by `merge_ks`): a writer `qty` with a number, `*` or `/` gets no quantity, and why | exists (draft v11, v12) |
| Must | the line quantity is the sum of its house quantities | `check_draft`: line quantity not equal to the sum of its cells fails | to build (today `keyed.ks_lines` sets it; no separate check) |
| Must | Claude writes words, joins of one element and unit, and questions only | `join_lines`: a join across elements or units is refused | exists (`keyed.join_lines`) |
| Never | put a line off a node | `check_ks`: a line not on a node or `<group>.other` fails | exists (`keyed.check_ks`, `test_merge_joins_words_others_and_fails_a_line_off_node`) |
| Must | every measured quantity in exactly one line (an entry split at `line_at` makes several lines) | `check_ks`: unused instance fails | exists (`keyed.check_ks`) |
| Never | use an entry twice | `check_ks`: an instance in two lines fails | exists (`keyed.check_ks`) |
| Must | split each line at its node's `line_at` | `check_draft`: a line at another level fails | to build |
| Must | write every `other` entry as one item line, with its flags | `check_draft`: an `other` entry with no item line, or an item line with a quantity from the house, fails | to build |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every measured quantity is in exactly one code line at its entry's `line_at`; every `other` entry is one item line; every line
  is on a node or `<group>.other`.

# Stage 4: draft

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Depends on: [model.md](../model.md) (`other` entries), [levels.md](../levels.md) (`line_at`), [life.md](../life.md), [freeze.md](../freeze.md),
[3-house.md](3-house.md). Next: [5-judge.md](5-judge.md).

```mermaid
flowchart LR
    house["3 house"] --> draft["4 draft<br/>code: one line per entry at line_at<br/>other entries: item lines<br/>Claude: words and questions only"] --> judge["5 judge"]
    draft -. "a node not in the list" .-> cl[("change log")]
```

## Inputs and outputs

| Reads from the inventory | Writes |
|---|---|
| every entry, its house result and quantities | one code line per measured entry, split at the node's `line_at` (room, storey, building or job: never per room unless the node says so, changed 12 Dec after the deep dive, m5); one item line per `other` entry (unit `item`, or `week` for prelims given in weeks, our words, flags `option` / `provisional` shown, M7); Claude adds words and questions only |

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | code writes one line per measured entry and split, with its full key | `check_v13`: a measured house quantity no line holds fails (`unused`) | exists (draft v13: `keyed.v13_lines`, `keyed.check_v13`, `test_code_lines_split_at_line_at_with_a_total_row_and_item_lines`); key levels entry, building, storey, room, layer, type status in `takeoff.csv` |
| Never | let Claude write a number | `keyed.house_line` (called by `merge_ks`): a writer `qty` with a number, `*` or `/` gets no quantity, and why | exists (draft v11, v12) |
| Must | the line quantity is the sum of its house quantities | `check_v13` (`sum_wrong`), and per node the draft total equals `query`'s house total (`query_disagrees`) | exists (draft v13, `test_checks_fail_on_a_lost_quantity_a_wrong_sum_a_wrong_level_and_an_item_with_a_quantity`) |
| Must | Claude writes words, joins of one element and unit, and questions only | `join_lines`: a join across elements or units is refused | exists (`keyed.join_lines`) |
| Never | put a line off a node | `check_ks`: a line not on a node or `<group>.other` fails | exists (`keyed.check_ks`, `test_merge_joins_words_others_and_fails_a_line_off_node`) |
| Must | every measured quantity in exactly one line (an entry split at `line_at` makes several lines) | `check_ks`: unused instance fails | exists (`keyed.check_ks`) |
| Never | use an entry twice | `check_ks`: an instance in two lines fails | exists (`keyed.check_ks`) |
| Must | keep wet rooms apart on an unnamed finish (W1.64, ADR 0082): an entry on `wall_finish`, `floor_finish` or `ceiling.unspecified_finish`, no mark, whose house quantities name wet and dry rooms is two lines (`.../wet`, `.../dry`, key `rooms`) and a total row | `check_v13` as for any split (`unused`, `twice`, `wrong_level`) | exists (`keyed.room_kinds`, `tests/test_tech_golden_w164.py`) |
| Must | split each line at its node's `line_at` | `check_v13` (`wrong_level`): a line, or a part of a joined line, at another level fails; `v13_join` refuses two parts of one entry | exists (draft v13) |
| Must | write every `other` entry as one item line, with its flags | `check_v13` (`item_entries_wrong`): an `other`, provisional or option entry with no item line, two, or one with a quantity, fails | exists (draft v13) |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every measured quantity is in exactly one code line at its entry's `line_at`; every `other` entry is one item line; every line
  is on a node or `<group>.other`.

## Built: draft v13 (W1.34, 13 Dec)

`python -m extract.draft OUT --run RUN --job F-0xx --prompt extract/prompts/draft.v13.md --keyset KEYSET --house
HOUSE [--dictionary DICT]` writes `OUT/draft13/draft.json` and `RUN/F-0xx/plain/` (`takeoff.csv`, `keyset.json`,
`house.json`, `questions.json`). Code lines: `keyed.v13_lines` (house quantities grouped at `line_at`, total row
`t:<entry>` on top where an entry splits; an entry the house did not measure is a line with no quantity and its
question; usual questions and `not_on_job` make no line). The writer (draft.v13.md) gives words, joins
(`keyed.v13_join`) and questions only; code adds place words, "Provisional sum:" / "OPTION:" and the type question
(`keyed.v13_words`). No review pass. `takeoff.csv` keeps the v12 columns and adds entry, building, storey, room,
type status, flags; `measures` holds the house quantity ids (`h:<id>=value`).


Rule 4 and lost groups (after the v13 deep dive; the lost group moved to the house, ADR 0068 step 1, W1.36):

```mermaid
flowchart LR
    v{"house: validate_house<br/>(lost group: 3+ measured<br/>entries, no quantity,<br/>no question)"} -- "fails" --> refuse[("house.failed.json,<br/>no house.json, exit 2")]
    v -- "passes" --> house[("house.json")] --> lines["code lines"] --> ass["refs cite an assumption<br/>(direct or via frame),<br/>or basis says assumed"]
    ass --> flag["flag assumed, status assumed,<br/>'[assumed: what = value]'"] --> check["key check: assumed_unflagged,<br/>groups_asked (the house's record)"]
```

- `measurement.house_assumed` (`extract/measurement/assumptions.py`, a house fact the draft reads): a house quantity rests on an assumption when, anywhere in its chain (the quantity and the
  frame figures it cites, any depth), a ref cites an `assumptions` id, the text carries an assumption marker cited
  or not (`(a1)`, `a1 / tan 39`, `env_a8`; one naming no listed assumption still counts), or the text says
  assumed, typical or taken as. Its line gets the flag `assumed`, the assumptions in `assumptions`, and words
  `[assumed: what = value]`. Type status `confirmed` becomes `assumed`; `to_confirm` stays. A joined line takes
  every part's flags. The key check fails on `assumed_unflagged`.
- Lost group: the house's rule now (`extract/measurement/groups.py` `lost_groups`, run by `validate_house`). An NRM
  group listing `LOST_GROUP_MIN` (3) or more measured entries with no house answer, neither a quantity nor a
  question, refuses the house (14 Dec: a group answered all with questions is not lost; rung 6 refused 4 of 8 houses
  so, F-007 d1 2.7, F-007 d2 8.7, F-012 d1 and d2 8.2, "not dimensioned"). The draft does not judge the house: it
  trusts `house.json`. `HouseIncomplete`, exit 3 and `--allow-lost` are gone; `key_check.groups_missing` and
  `lost_groups_allowed` stay in draft.json, always empty, so its fields do not change (P165).
  `measurement.groups_asked` names the groups with no quantity, only questions, in `key_check.groups_asked`: no
  refusal, a pointer for the deep dive. Thresholds: rules register, "Draft v13 checks".
- The prompt does not change: code writes these words, not the writer.

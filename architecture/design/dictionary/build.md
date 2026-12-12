# How the dictionary is built, bottom-up

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md), [levels.md](levels.md).

```mermaid
flowchart LR
    w8[("8 work jobs<br/>firm take-offs + ours<br/>every line")] --> u["union of lines<br/>(laptop)"]
    b4[("second firm<br/>4 jobs")] --> u2["second pass"]
    u --> p["Claude proposes merges<br/>by meaning: NRM code ><br/>element > type > layer"]
    p --> c{"code checks each merge<br/>same NRM element and unit<br/>no firm word in 'what'"}
    c --> d[("dictionary.v2.json<br/>our own words<br/>NRM section numbers only<br/>+ usual lists per use")]
    d --> u2 --> p
    d --> h{"holdout coverage<br/>once, bar set before,<br/>no tuning"}
    d --> k["first key sets: rows that<br/>differ on an axis never<br/>share an entry"]
```

1. Take the union of every line of the 8 work jobs (F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013): the
   firm's take-offs and ours. Then the second firm's 4 jobs (B-001 to B-004, ADR 0051).
2. Dedupe by meaning into nodes, in this order: NRM code > element > type > layer. Claude proposes merges; code
   checks them: same element and unit. Each element's type list names its **axes** (doors: location class x fire
   rating). The union has no schedules, so the axis check runs later, on the first key sets: rows that differ on an
   axis and sit on one entry fail (`check_axes`, [stages/2-keyset.md](stages/2-keyset.md); N10). Several codes of
   one type on one entry are fine (`type.codes`).
3. Write each node in our own words with NRM section numbers only. No firm text and no firm names in git
   (AGENTS rule 1, ADR 0034, ADR 0051). NRM is copyright, so section numbers only (rule 2). The union, the
   proposals and the merge log stay on the laptop.
4. **Text-leak check** (code): no word of a node's `what` may appear in the firm lines unless it is on a
   common-word list (building words such as wall, door, floor). A product or firm word fails the build.
5. **Usual lists** (C3; still a proposal after deep dive 2, N6): per building use (dwelling, flats, commercial), a
   list of nodes such a job always has. How a list is drawn is [open question 12](open-questions.md); until a list
   is built from more than the work set, **no usual list counts toward any bar**. The key set adds a usual node only
   as a `question` with type source `usual`, never with a quantity, reported apart.
6. **Source map** (`sources_map`, N5): work section to element, schedule kind to element, sheet kind to element,
   for the document-source mark ([stages/6-score.md](stages/6-score.md)).

## Checks

| | Rule | Check | State |
|---|---|---|---|
| Must | every merge keeps one element and one unit | `check_merges` | to build |
| Never | a firm or product word in a node's `what` | `check_text_leak`: a word in the firm lines and not on the common-word list fails; `test_text_leak_blocks_a_product_word` | to build |
| Must | rows that differ on an axis never share an entry (first key sets) | `check_axes` | to build |

## Overfit guards

- Check dictionary coverage **once** on the holdout (F-003, F-006, F-010): coverage only (share of firm lines on a
  node), no tuning on it, no change made because of it. The bar is written in the
  [rules register](../rules-register.md) **before** the check runs; the result goes to Florin, with no change.
- The second firm is the second check.

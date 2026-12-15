# How the dictionary is built, bottom-up

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026.

Status: **v2 built from the 8 work jobs, 12-13 Dec 2026 (E44)**: `dictionary.v2.json`, 1,079 nodes in 80 elements, 39 groups with nodes (prelims, overheads, risks: `other` only); schema, merge and text-leak checks pass; firm lines on a node 95.5% to 100% per job (prelims, provisional sums and options left out). Code: `extract/dictbuild.py` (Claude proposes nodes and places lines, prompt `extract/prompts/dict_build.v1.md`), `extract/dictionary.py` (checks), common words `method/common-words.v1.json`. `extract/keys.py` reads its enums from v2; `extract/nodes.py` (v12 route) keeps v1 for its house `source` patterns until stage 2. Holdout coverage (E45, run once, `extract/dictcover.py`): 62% pooled against the 85% bar (F-003 75.5%, F-006 98.2%, F-010 44.8%): **not met**; v2 left unchanged, result to Florin. **v2.1 (E46)**: every NRM 1 element of the rule cards and the map has a general node (type `unspecified`, the card's unit, and `item`), added by code from the cards (`extract/dictgeneral.py`): 1,215 nodes; work-set coverage did not drop. **v2.2 (E47)**: second pass on the second firm's 4 jobs (`--base`): before, on frozen v2.1, 75.4% of their counted lines on a node; after, 95.2%; 1,275 nodes, no earlier node changed. **v2.3 (E53)**: two FD20 door nodes (`int_door.room_fd20`, `int_door.cupboard_or_store_fd20`), fire rating `fd20`, and groups 5.11, 9.1 and 9.2 back (v2.2 dropped them as empty; F-011 and F-012 inventories hold entries on their `other`).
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
    d --> k["first inventories: rows that<br/>differ on an axis never<br/>share an entry"]
```

1. Take the union of every line of the 8 work jobs (F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013): the
   firm's take-offs and ours. Then the second firm's 4 jobs (B-001 to B-004, ADR 0051).
2. Dedupe by meaning into nodes, in this order: NRM code > element > type > layer. Claude proposes merges; code
   checks them: same element and unit. Each element's type list names its **axes** (doors: location class x fire
   rating). The union has no schedules, so the axis check runs later, on the first inventories: rows that differ on an
   axis and sit on one entry fail (`check_axes`, [stages/2-keyset.md](stages/2-keyset.md); N10). Several codes of
   one type on one entry are fine (`type.codes`).
3. Write each node in our own words with NRM section numbers only. No firm text and no firm names in git
   (AGENTS rule 1, ADR 0034, ADR 0051). NRM is copyright, so section numbers only (rule 2). The union, the
   proposals and the merge log stay on the laptop.
4. **Text-leak check** (code): no word of a node's `what` may appear in the firm lines unless it is on a
   common-word list (building words such as wall, door, floor). A product or firm word fails the build.
5. **Usual lists** (C3; still a proposal after deep dive 2, N6): per building use (dwelling, flats, commercial), a
   list of nodes such a job always has. How a list is drawn is [open question 12](open-questions.md); until a list
   is built from more than the work set, **no usual list counts toward any bar**. The inventory adds a usual node only
   as a `question` with type source `usual`, never with a quantity, reported apart.
6. **Source map** (`sources_map`, N5): work section to element, schedule kind to element, sheet kind to element,
   for the document-source mark ([stages/6-score.md](stages/6-score.md)).

## How v2 was built (`extract/dictbuild.py`)

```mermaid
flowchart TB
    u[("union.json, laptop<br/>7,733 lines, 7,542 distinct")] --> b["code: bucket by NRM 1 element<br/>(group only, no code: own passes)"]
    b --> e["Claude, per element, 150 lines a batch:<br/>nodes + a node for every line<br/>(dict_build.v1.md)"]
    e --> c{"code: node in the line's element,<br/>same unit; else sent once more,<br/>then other"}
    c --> g["group pass, then no-code pass"]
    g --> r["rescue: counted firm lines left on other,<br/>once (dict_rescue.v1.md)"]
    r --> k{"check_schema, check_merges,<br/>check_text_leak; empty nodes dropped"}
    k --> d[("dictionary.v2.json")]
    k --> l[("laptop: placements, merge log,<br/>coverage, calls memo")]
```

- Groups 9, 10, 11, 12, 13 have no nodes: their lines sit on `<group>.other` (prelims are group 9, NRM 1).
- The 95% share counts firm lines that are not prelims, overheads or risks, not kind `allowance` or `running`
  (`kind-tags.json`), and not worded as an option, provisional or prime cost sum, contingency or allowance.
- **Second pass** (`--base DICT`): the build starts from a dictionary's nodes, which stay as they are; new lines may add nodes; general nodes are added for any new element; the leak check reads every firm's lines (`--leak-union`).
- Calls are remembered by prompt hash and run in a fixed order: a rerun from the memo writes the same file.
- **General nodes (v2.1)**: after the build, code gives each NRM 1 element of the rule cards and the map a node of type `unspecified` in the card's unit and in `item`, so a line of a known element never needs `other`.
- Axis value `any` (the same part whatever the type) and `unspecified` (a firm line that names no type) are allowed.

## Checks

| | Rule | Check | State |
|---|---|---|---|
| Must | every merge keeps one element and one unit | `check_merges`; `test_merge_keeps_one_element_and_one_unit` | built |
| Never | a firm or product word in a node's `what` | `check_text_leak`: a word in the firm lines and not on the common-word list fails; `test_text_leak_blocks_a_product_word` | built (ids, type values, `what`, element names) |
| Must | rows that differ on an axis never share an entry (first inventories) | `check_axes` | to build |
| Must | the file's enums, axes, node fields; one `<group>.other` per group | `check_schema`; `test_real_dictionary_v2_passes_and_keys_reads_it` | built |
| Must | v2.6 marks (W1.99, ADR 0088): a twin's `twin_of` names a kept node (not a twin); a point node's `split_kinds` are nodes of its element and unit, none a twin or a point node | `check_marks` (in `check_schema`); `tests/test_tech_golden_w199.py` | built |
| Must | v2.7 (W1.108): `roof_struct.fascia_soffit_m` is a twin of `roof_cover.fascia_soffit_m` (one fascia, NRM 1 2.3.2); the inventory's conflicts rule reads every `twin_of` pair (`keyset.twin_pairs`, W1.105): both listed in one building, the twin becomes a question 'counted in' | `keyset.twins`; `tests/test_tech_golden_w1108.py` | built |

## Overfit guards

- Check dictionary coverage **once** on the holdout (F-003, F-006, F-010): coverage only (share of firm lines on a
  node), no tuning on it, no change made because of it. The bar is written in the
  [rules register](../rules-register.md) **before** the check runs; the result goes to Florin, with no change.
- The second firm is the second check.

v2.4 (E61, `extract/dictmerge.py`): one item, one node. 272 unit twins (same element, type, layer and id stem, in
another unit) merged into the node in NRM 1's unit: the element's rule card unit when a twin has it, else length for
a linear part and count for a discrete part, else the twin that is not a lump sum. General nodes stay one per unit
and item (v2.1). `merged` maps each old id to the kept one; inventories move by rebuild rule `merge`, placements by
lookup. Rolled back in E62: the same-unit gate failed on F-011; dictionary 2.3 is live. Re-applied in E65, after the openings rule: the gate passed; 2.4 is live, with `also_units` on kept nodes.

v2.5 (E66, `extract/dictmerge.py` to_25): nodes for a manual fire alarm call point (5.12.1) and a wireless control
gateway (5.12.3); `aka` on six nodes: other words drawings use for the same item (telecom outlet, recessed
downlight, bayonet pendant, microswitch, air conditioning unit, underfloor heating). Our own words.

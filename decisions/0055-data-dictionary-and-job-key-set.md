# 0055. One data dictionary, and a job key set every stage reads

Date: 2026-12-12. Status: **proposed; opt-in (draft.v12.md) until its ladder rung passes** (W1.34, Florin's go
12 Dec, through the coordinator). Builds on ADR 0052 (one key from draft to score) and ADR 0054 (measured lines
written by code).

## Context

Draft v11 (ADR 0054, E40) wrote every map measure as a code line, but lost F-011 badly. The diagnosis (E41,
plain code) of the 107 firm lines right in the same-house v9 drafts and not in v11: 47 had no quantity (29 internal
doors, 7 external doors: the writer could not write a count), 27 a different split (one code line per measure for
the whole building against per-room or per-finish lines), 23 the same quantity grouped by the judge with other
lines, 6 grouped elsewhere, 3 a different unit. Against the old route (sm runs) 173 lines: the same causes, plus
roof lines whose amount changed. Roofs, foundations, windows and doors had no node in the map at all: the writer
picked house ids freely, or none.

## Decision

```mermaid
flowchart LR
    dic[("dictionary.v1.json<br/>NRM group > element ><br/>node > storey > layer<br/>fixed enums")] --> scan
    house[("house.json")] --> scan["scan (extract/nodes.py)"]
    scan --> ks[("keyset.json, frozen<br/>every node: measured /<br/>question / not on job + why")]
    ks --> code["code lines<br/>one per measured instance"]
    code --> writer["writer v12<br/>words, joins, extra,<br/>other work, questions"]
    writer --> chk["check_ks<br/>node with no outcome: fail<br/>line not on a node: fail<br/>unknown enum: fail<br/>instance unused or twice: fail"]
    ks --> q["query(rows, node)<br/>quantity + sources at any stage"]
    firm["firm lines"] --> tag["tag_firm: same nodes,<br/>or '&lt;group&gt;.other'"]
```

1. **One dictionary.** `plugin/skills/draft-takeoff/method/dictionary.v1.json`: NRM 1 group > element > node, each
   node with unit, faces, layer and its source in the house: a map measure (qty-map v5, unchanged), house quantity
   ids by a fixed pattern, or house elements by kind. Our own words, NRM 1 by section number only. First groups:
   1.1, 2.3, 2.5, 2.6, 2.7, 2.8, 3.1, 3.2, 3.3, and sloped ceilings (3.3.1, layer extra_over: a part of the ceiling
   area, not added to it). The fixed values (kinds, faces, storeys, layers, units, outcomes) live in it once;
   `extract/keys.py` reads them from it, so there is no second source.
2. **Job key set, built once, frozen.** Right after the house, `nodes.keyset(house)` gives every dictionary node an
   outcome: `measured` (its instances: keys, values, sources), `question` (the house has the thing, no number), or
   `not_on_job` with a reason. A house id or element goes to one node only; a total is dropped when its parts are
   there. `keyset.json` sits in the house folder and is copied to the run; a different house or dictionary is
   refused until it is removed.
3. **Code writes one line per measured instance.** Measures as in v11; house ids as house cells; doors, windows and
   rooflights as element counts (`e:<id>`, unit nr, each element's count added by code). The writer gives words,
   may join code lines of one element and unit that are priced as one (code adds them), adds extra items, writes
   other work (no number; house ids or element counts no code line holds), and questions per node.
4. **Every line on a node.** Code lines carry their node; other work carries `<NRM group>.other`. `check_ks` fails
   a line off a node, a node with no outcome, an unknown enum, and a measured instance no line holds or two lines
   hold. The draft reports the share of nodes with an outcome and of lines on a node.
5. **Firm lines on the same nodes.** `nodes.tag_firm(line)`: among the nodes of the firm line's NRM element and unit,
   the one whose words it shares most; never forced: a tie or no fit is `<group>.other`. Used for diagnosis in
   our own scripts; the scorers in `evals/` are not changed (ADR 0052 rule 3 still reads element and house cells as
   lines without a map key).

## Consequences

- Door and window counts no longer depend on the writer: they come from the house elements.
- New money groups are a dictionary change (a node and its source pattern) with a test, not a prompt change.
- House ids are free names per job; the patterns will miss some. A missed id is visible: the node is `not_on_job`
  with its reason, and the house quantity is in no instance.
- Keeps v11 and v5 as they are; v12 is chosen with `--prompt draft.v12.md` and kept only if its rung passes.

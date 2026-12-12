# 0052. One key from draft to score: layers counted once, a query by key

Date: 2026-12-12. Status: **proposed** (W1.34, worker brief "measure key"; Florin agreed the direction on 12 Dec:
one key from draft to scorer, one count-once rule, a deterministic query by key; no database, no domain-model
layer). Builds on ADR 0030 (NRM 1 is the procedure), ADR 0050 (walls net or gross) and the measures design.

## Context

The draft knows what each finishes line measures: a measure key and a storey (`ceiling_dry.ff`). `takeoff.csv`
dropped it (4 columns), so the scorer guessed "the same area" three ways in three files (`judge_flow.side_total`,
`compare.group_closeness`, `totals.size`), each by equal numbers. The firm writes one area once per layer (board,
skim, paint) and splits it by storey and room; we write one line. A group sum then reads 0.25 to 0.5 where the house
is near 1.0 (house-accuracy review, 12 Dec). A sloped attic ceiling was also counted twice in one draft (its own
house id, and again inside `ceiling_dry_sf`), and the used-twice check missed it.

## Decision

```mermaid
flowchart LR
    map[("qty-map v5<br/>faces, split, layer<br/>per measure")] --> draft["draft (code)<br/>line: cells, layer, line_id"]
    draft --> csv[("takeoff.csv<br/>4 old columns +<br/>line_id, measures, layer")]
    tags[("area-tags.json<br/>firm line: faces,<br/>storey, layer (laptop)")] --> once
    csv --> query["query(rows, job, faces,<br/>storey, layer)<br/>storeys first, total on top"]
    query --> once["count_once<br/>one rule, both sides"]
    once --> score["qty_right (once),<br/>compare, totals size"]
```

1. **One key.** Each measure in qty-map v5 names its `faces` (ceiling, wall_lining, wall_trim, floor, skirting,
   ceiling_trim, int_wall, ext_wall), its `split` (use, or finish_code: two ways to cut the same faces into parts)
   and its `layer`, a word from a fixed list (board, skim, plaster, paint, tile, screed, insulation, finish, whole,
   extra_over). A draft line carries `cells` (measure.storey with values), `layer` and `line_id`; `takeoff.csv`
   writes `line_id`, `measures`, `layer` after the 4 old columns. Words for people stay in the description.
2. **A query by key** (`evals/count_once.py query`): fixed keys only (job, faces, storey, layer, unit), no query
   language, deterministic. It gives each storey (and each room where every line names one) and then the total,
   and every line and cell the number came from.
3. **One counting rule** (`count_once`), used by all three scorers: per faces and storey, per coat, the distinct
   sources add; the storey is the largest coat. A coat on our side is the map's split; on the firm's side each
   covering layer, with paint, tile and finish as one coat (the firm splits those by room). A line with no key keeps
   the E25 rule: areas within 0.5% once, a wall once not per leaf. Runs and counts are never merged without a key.
4. **The firm's lines get the key in plain code** (`evals/area_tags.py`), on the laptop, beside the ideal set, from
   the cached NRM 1 code, the unit and fixed word rules. Never on the holdout; never firm text in git.
5. **A line inside a measure is not added again.** A priced line (`q:`) whose house expression is already a term
   inside a cited measure, in the same NRM 1 group, loses its quantity. An extra-over line (E.O.) keeps it, as a part
   of the cell (layer extra_over): the firm writes extra-over lines and they price only the extra.

**Behind one flag, off by default.** No existing score changes until the wrong-job tests settle the rule. Every
new scorer behaviour sits behind the same `once` flag (`--once` on `evals.qty_compare`, `evals.compare` and
`evals.totals`):

| Scorer | Old behaviour (default) | New behaviour (`once`) | Evidence |
|---|---|---|---|
| `judge_flow.qty_right` (`side_total`) | plain sums per unit | `count_once` both sides | E33, E34 |
| `compare.group_closeness` | firm lines of equal quantity (to 0.01) count once; ours added | `count_once` both sides | E33 |
| `totals` size level | equal quantities within 0.5% count once | `count_once` (keyed lines by faces and storey) | E33 |
| firm lines (`compare.side`, `qty_groups.job_lines`, `totals.coded`) | no area tags | `tag_firm`: faces, storey, layer from `area-tags.json` | E33, E34 |

Scoring by key replaces nothing until a test says so.

## What we found (E33)

On the saved judge matches (no model), the count-once rule with firm tags lifts right drafts on F-011 ceilings
(4 / 0 / 0 / 2 to 14 / 6 / 6 / 15 lines) but also lifts the wrong-job control (F-011 55 to 91 lines), through big
judge groups that pool a whole storey's walls against one line. Compared by key, faces by storey with `query`
(no judge groups), the right house is within 25% on 8 of 27 cells and the wrong house (F-007 drafts) on 2 to 3.
So the key and the query are kept; counting once inside judge groups is not made the default.

## What we found (E34)

The wrong-job gain came from one rule, not from the key: a firm line with no storey was read as a line for the whole
building, so the storey total was the largest of those lines, not their sum. In F-011's pooled wall groups (8 and
20 firm lines) that cut the firm side about in half and one wrong-house line landed within 25%. Tested alone on
the saved matches: firm tags with storey-known lines only, or with an unknown storey as a part, give the same
result (wrong F-011 63, right 140 / 168 / 139 / 153); a 10% tolerance on pooled groups loses right lines
(22 won, 90 lost); plain sums on pooled groups lose the ceiling gains; comparing by key totals lifts the wrong job
more (F-011 145). So a firm line of unknown storey is now a part that adds (`count_once.UNKNOWN`). Our own storey
"all" line still stands for the storeys.

## Consequences

- The scorer can now count layers once and say where every number came from; the drafter and scorer share a key.
- Old 4-column take-offs still read; their lines have no key and keep the E25 rule.
- Area tags are rules over the firm's words: they miss lines (F-011: 49 of 202 untagged, storey unknown on 13) and
  can tag a storey wrong where the heading path names two. Shown to Florin before they count.
- Next: score by key (faces x storey) beside the judge groups, with a keyed wrong-job control; draft v10 writes one
  line per storey (and room) so the judge pairs like with like.

NRM 1 sections: 2.5, 2.7, 3.1, 3.2, 3.3 (cited by number only).

# 0088. The expected set v3: a line priced per point is split into the kinds the drawings show; one node per item

Date: 2026-12-15. Status: **proposed** (the manager's brief W1.99, from Florin's decision of 15 Dec; Florin to accept).
Item W1.99. Design: [evals: the expected set](../architecture/design/evals.md#the-expected-set-w186-adr-0085).
Amends ADR 0086 (proposed) and ADR 0085 (accepted, not rewritten): the rules below are added; the rest stands.

## Context

The F-012 inventory deep dive (W1.96, causes B and D) found 6 firm lines the expected set put on nodes our inventory
never uses:

| Cause | Shape | Effect |
|---|---|---|
| B. Priced per point | the firm prices a family one rate per point ("lighting points", "power points"); our dictionary counts it per kind (pendant, downlight; twin, USB socket) | the expected line sits on the point node; our kinds are never joined to it: not found |
| D. Dictionary twins | one item on two nodes: a consumer unit and a distribution board; a lift as one sum and a lift counted | the rewriter picks one twin, our inventory the other: not found |

Florin decided (15 Dec): the answer sheet is in OUR terms. Where the firm counts per point and we count per kind,
the kinds go on the answer sheet. Never a bridge rule in the judge.

## Decision

```mermaid
flowchart LR
    rw["rewrite v3 (2 runs)<br/>point line: on the point node<br/>twin node: refused"] --> d["diff, verify v3, measure"]
    d --> c["count (model, twice)<br/>expected_count.v1: each kind<br/>on the cited and symbol pages,<br/>page + count"]
    c --> k{"code: each kind's two counts<br/>within 5%?"}
    k -- no --> cd["count_differs<br/>not scored, for Florin"]
    k -- yes --> s{"kinds' sum within 10%<br/>of the firm total?"}
    s -- yes --> sp["one expected line per kind<br/>split_from the firm line,<br/>scored per kind"]
    s -- no --> sd["split_differs<br/>firm total not scored, for Florin"]
    k -- "no kind on any page" --> keep["the line stays on its point node"]
```

1. **The dictionary marks** (v2.6): a point node lists its kinds (`split_kinds`: the nodes of its element and unit);
   a twin names the one node kept for the item (`twin_of`). The kept node is NRM 1's: the lift counted (nr), the
   consumer unit on the distribution element (5.8.1). `extract/dictionary.py` checks both marks.
2. **One node per item.** A placement on a twin is an error the rewriter (`expected_rewrite.v3`) and the verifier
   (`expected_verify.v3`) must fix: they see the mark and the kept node. The sum refuses a job with any line on a
   twin. A firm line whose unit then differs from the kept node's is `unit_differs`, as any other.
3. **A line priced per point stays on its point node in the rewrite**, as the firm counts it (a line that names one
   kind goes on that kind). Code then sends each such line (point node, firm unit = node unit) to the counter.
4. **Counted twice, independently** (`expected_count.v1`): the pages the line check cited, then the pages the scan
   counted symbols on (their legend and counts appended), at most 6. Per kind the drawings show: a whole `count`
   with `pages` (page + count, adding up) and `saw`. A kind not drawn is left out, never a usual count, never worked
   back from the firm's total. Code checks the pages were given and the counts add up.
5. **Code decides** (`counted`): each kind's two counts within 5% (the measuring rule), else `count_differs`; a kind
   one run saw and the other did not also differs. The kinds' sum (each the mean of its two counts) within 10% of
   the firm's total: one expected line per kind, its quantity the count, `split_from` the firm line, `from`
   `ref:kind`, so each kind is scored as its own line. Further apart: `split_differs`, the firm total kept unscored,
   flagged for Florin. No kind on any page: the line stays on its point node.
6. **Never counted twice.** A split is skipped (the line kept on its point node, flagged) when another firm line of
   the job already sits on one of its kinds in the same building, or when the line has parts (`part_of`).
7. Schema `expected.v3`. A set built before is built again before it is approved; the changed lines go to Florin.

## Consequences

- No judge rule: the judge still joins on node + building + storey. A split line is scored per kind.
- Two more model calls per job (the counting runs), only when a line is priced per point.
- A family priced per point in another unit (heating controls as one item) is not split: the counts cannot be
  compared with an item.
- `extract/keyset.py` keeps its own `TWIN_NODES` (consumer unit pair) for the inventory's de-duplication; reading
  the dictionary's marks there is parking lot work.
- NRM: 5.8.1 (distribution), 5.8.2 (power), 5.8.3 (lighting) units and levels follow the dictionary (section
  numbers only); 5.10.1 lifts counted per lift.

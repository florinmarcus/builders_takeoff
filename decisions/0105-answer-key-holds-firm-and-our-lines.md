# 0105. The answer key holds the firm's lines and our measured lines, each marked by source

Date: 2026-12-21. Status: **proposed** (Florin accepts). Briefs W1.195, W1.199. Design: [evals](../architecture/design/evals.md).
Builds on ADR 0073 (drawings-only set), 0079 (classes), 0085 to 0088 (the expected set).

```mermaid
flowchart LR
    v3[("expected set v3<br/>the firm's lines in our terms")] --> build["evals.answer_key build"]
    edits[("edits.json, beside the key<br/>removed / ours / gaps")] --> build
    build --> v4[("answer key v4<br/>source: firm | ours<br/>confidence, evidence")]
```

## Context

The expected set holds only the firm's lines. On F-009, 21 of 75 firm lines were weak: priced as one lump sum, in a
unit our item list does not have, or on an item that does not name the material. Florin (21 Dec): "get some numbers
in, based on drawings". Two independent estimator runs per group, blind to the firm's quantities, measured them from
the drawings: 19 of 21 agreed within 5%. Six lines were not drawn at all.

## Decision

1. A key line carries `source`: `firm` (from the firm's take-off, through the expected-set flow) or `ours` (measured
   by us from the drawings). Every line has a `confidence` (high, medium, low) and `evidence`: the firm refs for a
   firm line; pages and how it was measured for our line. Our line names the firm refs it `replaces`; a firm line is
   replaced whole or not at all.
2. **A line not on the drawings comes out, even if the firm priced it** (Florin, 21 Dec): it came from another
   document we cannot see; this is a tool that estimates from drawings. Each removal keeps its ref, why and evidence.
   Removals are recorded in the key (ref, why, evidence); the approved drawings-only set stays as it is.
3. The key is built by plain code from the v3 expected set and an `edits.json` kept beside it outside git; the
   firm's text never enters either git or the edits' notes to the manager. A key with any problem is refused, never
   repaired. Florin approves it as before (`expected_set approve`); `expected_set.require` re-checks a v4 key.
4. **Our line is scored by the plain judge only when 2 or more independent methods agree within 5%**, and never
   in unit `item` (manager review, 21 Dec: "1 item" by two methods is no measurement; kept, unscored, no gap) (Florin, 21 Dec;
   no person checks our lines, and we accept that risk). Independent means a different way of measuring (scaled
   off the plan against summed from printed dimensions, or a different view or page), not two runs of one method.
   Each method is recorded with its quantity and evidence. Methods that disagree make a gap, not a number: the
   line stays in the key, out of the score (`headline: false`), and a gap names it. Our lines and removals apply
   only to the plain judge (`evals.expected_judge`) on a v4 key; the pair judge headline (`evals.judge_flow`) is
   unchanged. Moving the headline to the answer key is later work (P238).
5. **Ours against the firm's figure:** where they differ by more than 10%, ours stands only under rule 4 and when an
   independent geometry figure (perimeter x height less openings for walls; the storeys' floor areas for floors and
   ceilings; the roof plan footprint, x the slope factor for a pitched roof, for roofs; the dwelling count)
   supports it within 10% and is nearer to ours than to the firm's (manager rule, 21 Dec, after F-008's outside
   walls); otherwise the firm's figure is
   kept. Where ours stands, the
   firm's figure stays beside it in the key (`firm_quantity`) and the difference is a gap for the estimator. Our
   lines that split one firm line (by storey or block) are compared once, on their sum.
   No outside surveyor.
6. **We measure to a published standard, not to a firm's habits.** No per-firm measuring record. Which NRM
   applies to trade take-offs was open; ADR 0107 settles it (NRM 2 for trade packages).
7. A new key goes to a new folder (`expected-v5/`); an approved key is never edited.

## Consequences

- The key measures what an estimator would take off the drawings, not only what the firm wrote.
- Our measured lines carry our errors, and no person checks them line by line: hence two independent methods and
  the evidence; a line the methods do not settle is a question, never a quantity. Florin's approval of a key
  (`expected_set approve`) is of the key as a whole, not a check of each our line.
- Names: the key's schema is `expected.v4`; its folder is `expected-v5/`, because `expected-v4/` already holds
  v3 keys (W1.195).

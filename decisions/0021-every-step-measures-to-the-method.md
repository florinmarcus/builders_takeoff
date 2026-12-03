# 0021. Every step measures to the method (NRM 1 extraction)

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "This is a big gap ... The process should be clear that
everyone should have this. We need to change the process." and "We need to have an extraction of NRM1 ... we
shouldn't extract it every single time, and it has to be in a way that is classified." Builds on ADR 0018 (the loop).

## Context

NRM 1 (RICS) is our measurement basis (`context/README.md`). A checked extraction already sits on the laptop,
outside git: `resources/nrm/nrm1-v2.md` (the text, page markers) and `nrm1-v2-index.tsv` (a section index: start
line, end line, page, level, heading; L5 rows are element codes). No step used it. The drafter skill only said "do
not copy it". The loop's reviewer rubric v1 even said "do not report NRM codes". Nothing in a brief or the
definition of done asked "which rules does this follow?", so each new step repeated the gap.

## Decision

```mermaid
flowchart LR
    nrm[("resources/nrm<br/>nrm1-v2.md + index<br/>laptop only, RICS copyright")] -->|"copied to method/"| d["drafter<br/>reads the element's<br/>line range, cites section"]
    nrm -->|"copied to method/"| r["reviewer rubric v2<br/>check 8: measured<br/>to the method"]
    pdf[("drawing PDFs")] --> d & r
    x["no extraction"] -->|"loop refuses to start"| stop["LoopError"]
```

1. **The method is an input to every step.** The loop finds the extraction (`--nrm`, else `BT_NRM_DIR`, else
   `resources/nrm` in a parent folder) and copies the two files into `method/` in the drafter's folder and the
   reviewer's temp folder. No extraction, no run.
2. **Use the extraction, never the PDF.** Drafter and reviewer look up the element in the index and read only that
   line range. Nobody extracts the PDF again.
3. **Drafter:** measures each section to its element's rules (unit, inclusions, deductions), gives `nrm1_code`,
   and states the rule in "how measured" in our own words with the section number.
4. **Reviewer rubric v2:** sees only the drawings, the draft and the method. New check 8 (kind `method`): unit,
   extent, inclusions or deductions that break the rule, or a wrong `nrm1_code`.
5. **Copyright:** the extraction never goes into git, a report or a customer's hands. We cite section numbers and
   say rules in our own words.
6. **Process:** every new brief says which method rules the step applies; the loop log records the method used.

## Consequences

- Drafts get slower and dearer (reading rule ranges). Measured on the first runs.
- NRM 1 is for elemental cost plans. The firm's take-offs look like NRM 2 (detailed measurement for bills of
  quantities). Guess, to check with the estimator; if so, NRM 2 needs the same extraction (parking lot).
- The scorer does not yet score method compliance; the reviewer's `method` findings are counted in the loop log.

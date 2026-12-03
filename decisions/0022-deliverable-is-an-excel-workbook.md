# 0022. The deliverable is an Excel workbook with tabs

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "final document should be an excel document with
tabs". Builds on ADR 0004 (review file and its views). Changes one point of ADR 0004: the estimator's workbook shows
the NRM 1 code (review.md and review.csv still hide it).

## Context

Step 1 and step 2 save `review.vN.json` and two views: `review.md` (for reading) and `review.csv` (one flat list).
Builders and estimators price from Excel, with one tab per trade. A CSV has no tabs, no bold header and opens with
quantities as text in some set-ups. The laptop runs Python 3.8 with no extra packages (ADR 0006).

## Decision

```mermaid
flowchart LR
    j[("review.vN.json<br/>source of truth")] --> x["review.xlsx<br/>the file for the estimator"]
    j --> md["review.md<br/>reading"]
    j --> csv["review.csv<br/>flat list"]
    x --> tabs["Summary | one tab per section that applies | Questions | Not applicable"]
```

1. **`review.xlsx` is the main deliverable.** `run_check.py --views` and step 2's `save_answers.py` write it next
   to review.md and review.csv, from the latest version.
2. **Tabs:** Summary (job, drawings with scale check, lines and open questions per section, made by, version); one
   tab per section that applies, in our fixed order; Questions (open ones); Not applicable (with reason).
3. **Section columns:** Ref, Description, Quantity, Unit, Basis, Drawing, Page, How measured, NRM 1 code, Question.
   Quantities are numbers.
4. **Standard library only:** `takeoff/views.py` `to_xlsx` writes SpreadsheetML with `zipfile`. No openpyxl.
5. **Never a price** (AGENTS.md rule 3): no rate or price column, no formulas.

## Consequences

- The JSON stays the source of truth; the workbook is made again for each version. Edits in Excel are not read back.
- Our layout, not the firm's template (parking lot P89). The loop does not write it yet (P91).
- review.csv stays for tools that want one flat list.

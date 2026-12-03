# 0029. PyMuPDF for the page pipeline

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "Dont mind the licence. Choose the best library".
Changes point 8 of ADR 0028 (which chose pypdfium2 and pdfplumber and ruled out PyMuPDF for its AGPL licence).

## Context

The text layer of a drawing is the answer key for reading recall (ADR 0028, step 4). On three F-012 A1 sheets:

```mermaid
flowchart LR
  A[pdfplumber words] -->|rotated text| B[letters reversed or one per word]
  A -->|some figures| C[split: 6848 read as 848]
  D[PyMuPDF words] -->|each line read along its own direction| E[whole words, either rotation]
```

| Same three sheets | pdfplumber + pypdfium2 | PyMuPDF |
|---|---|---|
| Single-letter words (plan / section) | 210 / 377 | 56 / 101 |
| Transcript figures not in the key (misreads?) | 12 | 6 |
| Figure recall, all three sheets | 87% | 90% |
| Text layer of one A1 sheet | 2.4 to 6.4 s | 0.1 s |
| Whole job, 352 pages, list and render 18 sheets | minutes | 31 s |

The "misreads" that went away were real figures the old key had split.

## Decision

`extract/` uses PyMuPDF (`pymupdf`) for the page list, the text layer, vector line counts and rendering. pypdfium2 and
pdfplumber are dropped. The take-off core (`takeoff/`) stays standard library only.

## Consequences

- PyMuPDF is AGPL 3.0 (or a paid licence from Artifex). Fine while `extract/` runs only on our own machines. If it
  ever ships to firms (in the plugin) or serves other people over a network, AGPL duties apply or we buy a licence.
  Decide then, in a new ADR.
- PyMuPDF also gives vector paths (`get_drawings`), which the house checks may use later (line lengths against scale).

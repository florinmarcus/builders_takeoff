# Context

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this page**.

```mermaid
flowchart LR
    inp[("planning drawings,<br/>the firm's drawings")] --> est["estimator or owner<br/>measures, prices"]
    nrm["NRM 1 rules<br/>(our words, by section)"] --> est
    est --> tk["draft take-off"] --> q["quote to the client<br/>(written by the firm)"]
```

Why this exists, who uses it, and what a draft take-off is. Sources are marked; guesses are marked as guesses.

## The problem

Small UK building firms price jobs from drawings. Someone measures quantities by hand or with on-screen software:
lengths, areas, volumes, counts. It takes hours for each tender, and most tenders are lost, so most of that time is
unpaid (guess, from talks with pilot firms; to be measured).

## Users

```mermaid
flowchart LR
    est["Estimator or owner<br/>measures, prices"] --> tk["Draft take-off"]
    sd["Sales director<br/>finds jobs"] -.->|"jobs from council<br/>planning connector"| est
    tk --> q["Quote to the client<br/>(written by the firm)"]
```

- First users: small Romanian-run firms in and around London, 5-30 people. They work on laptops, keep files in a
  cloud folder, and use the Claude app.
- They already price in their own spreadsheet layout. The draft must be easy to copy into it.

## What a draft take-off is

A list of measured quantities, grouped by building element, each with:

| Column | Example |
|---|---|
| Element | External walls |
| Item | Cavity wall, brick outer leaf, block inner leaf |
| Quantity, unit | 42.6 m2 |
| How measured | Length 14.2 m x height 3.0 m, less openings |
| Source | Drawing 102 rev B, page 3, scale 1:50 |
| Confidence | Measured / Scaled from drawing / Question |

The layout: [ADR 0004](../decisions/0004-review-file-and-two-steps.md) (proposed, for estimator review), built as the [review file](../architecture/design/review-file.md).

## NRM: the measurement rules

- RICS NRM 1 (cost estimating and cost planning, by element) is the basis for whole-building take-offs. A
  trade-package take-off (a dry-lining package and the like) measures to NRM 2 work sections (detailed measurement),
  from the job card's scope ([ADR 0107](../decisions/0107-nrm-1-for-whole-buildings-nrm-2-for-trade-packages.md),
  proposed; map: `method/nrm2-map.v1.json`).
- NRM is RICS copyright. A word-for-word, checked copy (PDF, Markdown, section index) is kept in our private store,
  outside git: `resources/nrm/` next to this repo (`nrm1-v2.md`, `nrm1-v2-index.tsv`), or the folder in `BT_NRM_DIR`.
  Our rules cite NRM section numbers and say things in our own words. Never extract the PDF again.
- Our rule cards, one per NRM 1 code, in our own words: `method/nrm1-rules.v1.json`. The BIM route's quantity rules
  cite these section numbers. Every brief and commit says which NRM sections the step applies.
- A pilot firm's own past take-offs are a guide to layout and level of detail, not the rule.

## Inputs

| Input | Where from | Note |
|---|---|---|
| Planning drawings | Council planning portals, through the planning connector | Public. Often scaled (1:50, 1:100), and some say "do not scale": [we measure them all the same](../architecture/design/measuring.md#do-not-scale). |
| The firm's drawings | The firm's cloud folder, through its own connector | Never copied into our repo. |
| Specifications | Same | Often missing at planning stage: becomes questions. |

## Related projects

- **planning-harvest**: finds council planning applications and stores their documents. Our first test inputs come
  from there.
- **builders_lab**: the firm assistant and regulations library.

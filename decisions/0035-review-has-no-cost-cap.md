# 0035. The review has no cost cap and keeps no cost

Date: 2026-12-06. Status: accepted (Florin, 6 Dec 2026: "remove the cost gates"). Replaces the cost caps in ADR 0005
(0.50 USD a call, 1.00 USD a push) and ADR 0010 (5.00 USD a CI run). Those ADRs stay as written.

## Context

`tools/review.py` passed `--max-budget-usd 0.50` to every `claude -p` call and stopped a push's review at 1.00 USD.
A review of `tools/gates.py` costs 0.60 to 0.85 USD a call, so the call stopped part way and returned no verdict.
Every push of gate code (claude/gates-p117, three pushes on 2026-12-06) came out "unreviewed": the push passed
with no review at all. The cap saved cents and cost the review.

## Decision

```mermaid
flowchart LR
    d["diff"] --> c["claude -p per part<br/>no --max-budget-usd"] --> v{"verdict"}
    c --> r["record: verdict, findings, tokens; no cost"]
```

- No cost cap per call, per push or per CI run. `--max-budget-usd` is not passed.
- No cost in the record, the CI summary or the log (Florin, 6 Dec 2026: no need to record it).
- Unchanged: the time limit (240 s a push, 1200 s in CI), the diff size limit (400 KB, 1.5 MB in CI), the turn
  limit (6), the tools (Read, Grep, Glob).

## Consequences

- Gate code gets a real verdict instead of "unreviewed".
- A big change costs what it costs; the time and size limits still bound it.
- Other budgets (the take-off loop, the evals runner) are not review gates and are unchanged.

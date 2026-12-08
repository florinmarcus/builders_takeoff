# 0040. Only Florin ends a night run; the manager keeps briefing work

Date: 2026-12-08. Status: **accepted** 2026-12-08 by Florin ("I don't want the manager to have tools to stop
something"; "I want both": no fixed end time, and the manager picks the next work). Changes ADR 0039 point 4 only
(the `DONE` file and the morning stop). The rest of ADR 0039 holds; point 6 still holds, but Florin's review
comes whenever he stops the run.

## Decision

```mermaid
flowchart LR
    q{"queue empty?"} -->|yes| p["manager briefs the next task<br/>inside its goal or from the parking lot"]
    q -->|no| n["next task"]
    s(["Florin's STOP file<br/>or --until HH:MM if he gives one"]) --> e["run ends"]
```

1. The manager cannot end a night run. The loop has no `DONE` stop. When the queue is empty, the manager briefs the
   next task inside its goal: a W1.33 or W1.34 step, a repeat to firm up a noisy result, or a parking-lot row in
   evals or extract that moves the totals.
2. The run ends only on Florin's `STOP` file, or at `--until HH:MM` when he gives one. There is no default end time.
3. The manager keeps the morning report and `decisions.md` current and pushed after every turn, since Florin may stop
   the run at any moment.

## Consequences

- A run can go on for days; each extra task still follows ADR 0033 and 0036 (keep only what beats noise).
- `tools/night/manager.v2.md` replaces v1 for new runs; v1 stays as written.

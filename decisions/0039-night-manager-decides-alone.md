# 0039. On a night run, a manager session decides alone; Florin reviews in the morning

Date: 2026-12-08. Status: **accepted** 2026-12-08 by Florin ("the manager becomes the ultimate authority ... the
human reviews in the morning"). Changes AGENTS.md rule 9 for night runs only. Builds on ADR 0005 (team and review
loop), ADR 0033 and ADR 0036 (keep a change only when it beats noise).

## Context

Work on the evals and the house route stalls when a session waits for Florin's answer. Florin is often away from
the laptop, and the golden set lives only there (rule 1, rule 10). He wants the laptop to work through the night
without waiting for anyone, and to see every decision in the morning.

## Decision

```mermaid
flowchart LR
    loop["tools/night.py<br/>plain code, no model"] -->|"starts, restarts,<br/>every 10 min"| mgr["manager session<br/>decides, never asks"]
    mgr -->|"brief"| wk["worker session<br/>one task"]
    wk -->|"question file,<br/>goes on with a default"| mgr
    wk -->|"result"| mgr
    mgr --> log[("decisions.md<br/>morning report")]
    log --> f(["Florin, morning"])
```

1. **A night run** is started by Florin with `python tools/night.py`. Nothing else starts one.
2. **The manager decides alone** on that run: scope inside its goal, which task next, keep or drop a change, and
   every question a worker raises. It never asks Florin and never waits. Each decision goes in `decisions.md`
   with the reason, and in the morning report.
3. **The worker never waits either.** A question goes in a file; the worker takes the safest default, says which,
   and goes on. The manager confirms or overrules it in the next brief.
4. **The loop is plain code.** It starts the manager, starts each worker the manager briefs, restarts a session that
   dies, answers pending questions by waking the manager every 10 minutes, waits out a usage limit, and stops on a
   `STOP` file, a `DONE` file or the morning time.
5. **Limits the manager cannot change:** AGENTS.md rules 1 to 7 (no firm files or text in git, no NRM text, drafts
   only, never invent a quantity, no model on a server, no personal data, no secrets printed); never tune on the
   holdout; no merge to `main`; no edits to gate files or accepted ADRs; the push gate and its review still run.
   No money cap: the laptop runs on Florin's subscription, not paid API calls.
6. **Florin reviews in the morning** and may reverse any decision. A reversed decision is logged, not rewritten.

## Consequences

- Nights produce work instead of a waiting prompt; the price is decisions Florin may undo.
- The manager's goal and limits live in `tools/night/manager.v1.md`; changing them is a new version file.
- Sessions run without permission prompts on the laptop (`--permission-mode` set by `tools/night.py`); the hooks
  (gates) stay on, so rules 1, 4 and 5 are still enforced by code.

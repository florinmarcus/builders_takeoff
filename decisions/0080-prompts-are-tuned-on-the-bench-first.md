# 0080. Prompts are tuned on the prompt bench first, then on the real jobs

Date: 2026-12-15. Status: **accepted** (Florin, 15 Dec: "prompts are tuned on the bench first"). Item W1.58.
Builds on ADR 0036 (two drafts a side, noise), ADR 0064 (a model call is a typed task), ADR 0066 (tech golden),
ADR 0074 (bands by number only), ADR 0075 (target 85% within 10%). NRM 1 sections the bench houses exercise: 1.1,
2.2, 2.3, 2.5 (frame figures).

## Context

- We tune prompts on whole real jobs: 7 house calls a job, then the draft and the judge. When a line moves we
  cannot say which call moved it.
- The house calls are typed tasks (ADR 0064): each can run alone on given inputs.
- The tech golden set (ADR 0066) shows synthetic houses with known answers find bugs cheaply.

## Decision

```mermaid
flowchart LR
    p["new prompt file vN+1"] --> b["prompt bench:<br/>each call it changes,<br/>synthetic houses, perfect inputs,<br/>live x2"]
    b -- "better by band,<br/>no house worse beyond noise" --> r["rung on the real jobs"]
    b -- "else" --> n["not yet better"]
```

1. **The unit is one call type with one prompt version** (`frame-plan`, `frame-faces`, `frame-roof`; later `sub`,
   `env`, `int`, `svc`), on synthetic houses drawn by code (`evals/bench_houses.py`) with perfect scan text and a
   perfect inventory, so the call's own error is measured alone. Design: `architecture/design/prompt-bench.md`.
2. **Score**: each known figure's band (within 10 / 25 / 50%, over 50%, unit mismatch, not found), plus invented
   figures, asks (a figure the drawings cannot give must be a question or a flagged guess, never a bare number)
   and flags. Numbers only.
3. **Record and replay**: live runs are recorded by the prompt's sha256 in `tests/fixtures/prompt-bench/`; pytest
   replays them offline through today's checks and scorer against a stored baseline.
4. **A prompt change is accepted** on the bench first (more figures within 10%, no house worse beyond its two-run
   noise, no new invented figure), then on the real jobs (a rung, unchanged). The bench never replaces the rung.
5. Known answers are never edited to make a prompt pass.

## Consequences

- A prompt change that loses accuracy on one call is seen in minutes, for cents, before a rung.
- The bench is only as good as its houses: real drawings hold more than 8 synthetic houses. The rung stays.
- The entry calls (sub, env, int, svc) need their own cases: parking lot P185 (next).

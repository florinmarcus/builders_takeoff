# Take-off loop: drafter, checks, reviewer, up to 3 rounds

W2.7, [ADR 0018](../../decisions/0018-drafter-reviewer-loop.md). Code: [tools/takeoff_loop.py](../../tools/takeoff_loop.py).
Prompts: [reviewer.v1.md](../../tools/prompts/reviewer.v1.md), [drafter-fix.v1.md](../../tools/prompts/drafter-fix.v1.md).

```mermaid
flowchart TB
    start(["JOB_FOLDER with drawings"]) --> d["Drafter: claude -p<br/>draft-takeoff skill<br/>(round 2+: fix from findings)"]
    d --> c{"Plain code<br/>review check + no unsourced change<br/>+ source check"}
    c -- problems --> f{"round < 3?"}
    c -- ok --> r{"Reviewer: fresh claude -p<br/>reviewer.v1.md, read-only<br/>drawings + draft only"}
    r -- "ship" --> done(["review.v1.json + loop.log.json"])
    r -- "fix_first (or bad JSON)" --> f
    f -- yes --> d
    f -- "no: round 3" --> q["last draft that passed the checks<br/>+ every unresolved finding as an open question"] --> done
```

## Each round

| Step | What | Fails closed |
|---|---|---|
| Drafter | `claude -p` with the plugin's draft-takeoff skill; writes `review.v1.json`, and in fix rounds `loop.fixes.json` (finding, ref, fixed / asked / disagreed, why) | no file or bad JSON is a check problem |
| Review check | `takeoff.review.validate` | problems go back to the drafter, no reviewer that round |
| No unsourced change | against the last draft that passed the checks: a new or changed quantity cites a drawing, page and how measured, or is a guess with a question; a finding is never a source | as above |
| Source check | W1.16's `evals.source_check.check_review` (main drawing and `also` sources, figures and quoted labels); until it is merged, a stub of the same shape that never says found | a line \"not found\" on its cited pages is a finding |
| Reviewer | fresh `claude -p`, tools Read, Glob, Grep only; returns `{"verdict", "findings": [{"ref", "section", "problem", "evidence": {"drawing", "page"}}]}` | not JSON, an unknown verdict, or ship with any findings (even blank ones): fix_first with a note; a fix_first with no named problem gets a placeholder finding, so it ends as a question |

- **After round 3:** the draft is the last one that passed the checks (a broken last fix is rolled back). Each
  unresolved finding becomes an open question on its line (or its section), saying it came from the reviewer and
  where the evidence is. It never ships quietly and never loops forever.
- **`--single-pass`:** one drafter run and the checks, no reviewer, so the evals can compare one pass with the loop.
- **`loop.log.json`** beside v1: per round the drafter's and reviewer's time, model and exit code, the check problems,
  the source-check counts, the reviewer's verdict and findings, the line changes (was, now), the drafter's fixes,
  and the outcome. Each passing round's draft is kept as `loop.roundN.json`.

## Source check interface (W1.16, `evals/source_check.py`)

```
check_review(review: dict, folder) -> {"lines": [{"ref", "status", "figures", "labels", "found_items", "why"?}],
                                       "counts": {status: int}, "n": int, "share_found": float | None}
status: "found" | "not found" | "no text" | "no figure";  n = found + not found;  share_found = found / n
```

The loop logs `counts`, `n` and `share_found` each round; a line "not found" is a finding. Until W1.16 is merged the
loop uses a stub of the same shape, with status "unchecked" and `share_found` None.

## Where it runs

On a laptop with Claude Code (`claude` on the path), on the firm's or Florin's plan. Plain code orchestrates; no
model on any server. In `tools/`, not `takeoff/`: it starts processes, and the takeoff core stays a host-free library
(ADR 0013). Later it is packaged into the plugin (reviewer agent plus a Stop hook). Test drawings stay outside git.

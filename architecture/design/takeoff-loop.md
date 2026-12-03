# Take-off loop: drafter, checks, reviewer, up to 3 rounds

W2.7, [ADR 0018](../../decisions/0018-drafter-reviewer-loop.md). Code: [takeoff/loop.py](../../takeoff/loop.py), run as `python -m takeoff.loop JOB_DIR`.
Prompts: [reviewer.v1.md](../../takeoff/prompts/reviewer.v1.md), [drafter-fix.v1.md](../../takeoff/prompts/drafter-fix.v1.md).

```mermaid
flowchart TB
    start(["JOB_DIR with drawings"]) --> d["Drafter: claude -p<br/>draft-takeoff skill<br/>(round 2+: fix from findings)"]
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
- **No connectors, no web:** both `claude -p` calls run with `--strict-mcp-config` (no MCP servers, so a laptop's
  Gmail or Drive connectors are not loaded) and `WebFetch,WebSearch` disallowed. The job folder holds firm drawings.
- **`--single-pass`:** one drafter run and the checks, no reviewer, so the evals can compare one pass with the loop.
- **`loop.log.json`** beside v1: per round the drafter's and reviewer's time, model and exit code, the check problems,
  the source-check counts, the reviewer's verdict and findings, the line changes (was, now), the drafter's fixes,
  and the outcome. Each passing round's draft is kept as `loop.roundN.json`.

## Source check interface (W1.16, `evals/source_check.py`, agreed with the tester)

```
check_review(review: dict, job_dir) -> {"lines": [{"ref", "drawing", "page", "also",
                                                   "items": [{"item", "kind": "figure" | "label", "found"}],
                                                   "status", "why"}],
                                        "cited", "found", "not_found", "no_text", "no_figure", "not_cited", "share"}
status: found | not_found | no_text | no_figure | not_cited;   share = found / (found + not_found), or None
```

A line `not_found` becomes a finding that names the items with `found: false` and the pages, so the drafter knows
which figure to fix. The loop logs the counts and `share` each round. Until W1.16 is merged the loop uses a stub of
the same shape: status "unchecked", `share` None.

## Contract with the evals runner (W1.16)

```
python -m takeoff.loop JOB_DIR [--single-pass] [--max-budget-usd N]
  writes JOB_DIR/review.v1.json and JOB_DIR/loop.log.json
  loop.log.json top level: "rounds" (int), "verdict" ("ship" | "fix_first"), "cost_usd" (float), "seconds" (float)
  exit 0 when finished (ship, or the last round with questions); non-zero on failure
```

- `cost_usd` adds up each `claude -p` call's `total_cost_usd`. With `--max-budget-usd`, each call gets what is left,
  and no new call starts once it is spent: the last good draft then gets its findings as questions ("budget").
- In single pass, `verdict` is `ship` when the draft passes the plain-code checks and the source check (no reviewer).
- The per-round detail is in `round_log`.

## Where it runs

On a laptop with Claude Code (`claude` on the path), from a checkout of this repo (it loads the skill from
`plugin/`), on the firm's or Florin's plan. Plain code orchestrates; no model on any server. It is in the `takeoff`
package so the runner can call `python -m takeoff.loop`, but it is not public API: ADR 0013's rule (no files, no
processes) is for `takeoff.api`, and the plugin's copies of the core leave it out. Later it is packaged into the
plugin (reviewer agent plus a Stop hook). Test drawings stay outside git.

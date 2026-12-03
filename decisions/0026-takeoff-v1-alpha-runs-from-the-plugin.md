# 0026. Takeoff v1 alpha runs from the plugin; the reviewer is a plugin subagent

Date: 2026-12-03. Status: **accepted** 2026-12-03 by Florin: "Don't call it demo, just take up version 1 alpha." (P100). Builds on ADR 0018 (drafter, reviewer, up to 3 rounds)
and ADR 0025 (the method ships in the plugin).

## Context

Version 1 alpha should run the way a firm will use it: the plugin installed in the Claude app, a job folder open,
"start the takeoff from the drawings". The plugin's skill already drafts, checks and writes `review.xlsx`. But the
independent reviewer and the up-to-3-rounds loop lived only in Python (`takeoff/loop.py`), which calls the
`claude` command line. So a firm with only the plugin never got an independent check. The skill also assumed the
drawings were in the current folder.

## Decision

```mermaid
flowchart LR
    u["builder: start the takeoff<br/>from the drawings"] --> s["draft-takeoff skill"]
    s --> f["find-documents.md<br/>sort, list, wait for yes"]
    f --> m["measure to NRM 1<br/>run the check"]
    m --> r["takeoff-reviewer agent<br/>(plugin subagent, read only,<br/>file paths only)"]
    r -- "fix_first, round 1 or 2" --> m
    r -- "ship, or round 3" --> x[("review.xlsx<br/>loop.log.json")]
    loop["takeoff/loop.py<br/>(headless, evals)"] -. "same rubric v3" .- r
```

1. **The plugin is the product: version 1 alpha (1.0.0-alpha.1).** There is no separate demo build. Installed from a marketplace at the repo root
   (`.claude-plugin/marketplace.json`, source `./plugin`). It needs nothing outside its own folder at run time.
2. **The reviewer is a plugin subagent**, `plugin/agents/takeoff-reviewer.md`: rubric v3, tools read only (Read,
   Glob, Grep, and Bash for `python` and `pdftotext`), no write, no web. It gets file paths only, never the
   drafter's reasoning. A new agent each round.
3. **The loop runs in the skill** (`review-loop.md`): after the check passes, review; on `fix_first`, fix from the
   drawings by the fixer v3 rules; up to 3 rounds; open findings become questions; rounds go to `loop.log.json`
   (log schema v1, `"route": "plugin"`) and to the live page.
4. **Find the documents first** (`find-documents.md`): look in the opened folder, sort by title block and content,
   flag old revisions and duplicates, ask where they are if unclear, never search the whole disk, wait for the
   builder's yes. Outputs go in the folder Claude was opened in.
5. **`takeoff/loop.py` stays** as the headless route for evals and batch runs. Both routes use rubric v3; a change
   to one is made to the other in the same commit.

## Consequences

- The firm gets an independent check with the plugin alone, on its own plan.
- The plugin route has no cost or time cap and no plain-code source or sums checks between rounds (the headless
  route has them). Parking lot P101.
- The subagent's read-only limit relies on the app honouring the agent's `tools` list; Bash `python` could still
  write a file if the agent ignored its rubric. P102.
- Two copies of the rubric (prompt file and agent body). P103.

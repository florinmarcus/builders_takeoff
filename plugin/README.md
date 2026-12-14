# builders-takeoff plugin

The gateway on the firm's laptop. The Claude app loads it; it brings the skills and rules. Connectors to the
firm's files are added by the firm in the Claude app (parking lot P3).

```mermaid
flowchart LR
    app["Claude app<br/>(firm's laptop)"] --> pl["plugin"]
    pl --> sk["skills/draft-takeoff<br/>finds the documents, measures,<br/>writes the draft, runs the review loop"]
    sk -- "file paths only,<br/>up to 3 rounds" --> ag["agents/takeoff-reviewer<br/>independent reviewer<br/>read only (ADR 0026)"]
    sk --> f[("firm's cloud folder<br/>(firm's connector)")]
    sk --> pc[("planning connector")]
    pl --> rc["skills/review-check<br/>runs the review check<br/>and makes the views<br/>(standard library only)"]
    pl --> rt["skills/review-takeoff<br/>step 2 with the builder,<br/>saves the next version"]
    pl --> pt["skills/planning-takeoff<br/>Start take-off from a planning job,<br/>saves to Google Drive"]
    pt --> pc
    pt --> gd[("builder's Google Drive<br/>Take-offs/")]
    core["takeoff/ core<br/>(our repo)"] -. "a copy in each skill<br/>run_check.py --sync" .-> sk & rc & rt & pt
```

| Part | State |
|---|---|
| `skills/draft-takeoff/SKILL.md` | v0 (W1.5): step 1. Finds and sorts the documents and waits for the builder's yes (`find-documents.md`, P100), measures to NRM 1, writes `review.v1.json`, checks it, runs the independent review loop (`review-loop.md`, ADR 0026) and makes the views with its own copy of the check |
| `skills/review-takeoff/` | v0 (W1.14): step 2, goes through the draft with the builder, `save_answers.py` saves `review.vN+1.json` and the views |
| `skills/planning-takeoff/` | v0 (W1.27): "Start a draft take-off for <council> <reference>" from the jobs card; planning connector in, Google Drive out; rough costs on request (design: `architecture/design/planning-takeoff.md` in the repo) |
| `skills/review-check/` | runtime kit (W1.5a): runs the review check (`--views` writes `review.xlsx`, `review.md` and `review.csv`); steps in `TRY-IT.md` |
| `live-view/index.html` | the live page (ADR 0071): the firm's Claude publishes it once (`skills/draft-takeoff/live-page.md`); installed as an app it reads `~/Take-offs/` and saves answers there. Not in the zip route yet (zips hold one skill folder) |
| `agents/takeoff-reviewer.md` | the independent reviewer (rubric v3, ADR 0018), a subagent: tools Read, Glob, Grep, Bash for `python`/`pdftotext`; no write, no web. Called by the draft-takeoff skill with file paths only (ADR 0026) |
| Connectors | none bundled yet (P3) |

Version 1.0.0-alpha.3 (version 1 alpha). The plugin needs nothing outside this folder at run time (a test checks for laptop paths).

## Install

The repo root holds a marketplace, `.claude-plugin/marketplace.json` (name `takeoff`), listing this folder.

```
/plugin marketplace add <path to the builders-takeoff repo folder>
/plugin install builders-takeoff@takeoff
```

After a change: `/plugin marketplace update takeoff`, then `/plugin update builders-takeoff@takeoff` (or uninstall
and install), then start a new session. How to run: `docs/run-from-plugin.md` in the repo.

Check: `claude plugin validate ./plugin` and `claude plugin validate .` (the marketplace).

## Start take-off from the jobs card (W1.27, demo)

In Claude Code, the install above brings the `planning-takeoff` skill. In the Claude app (no plugin install):
zip `plugin/skills/planning-takeoff` and `plugin/skills/draft-takeoff`, keeping each folder in its zip; Settings,
Capabilities: code execution on, upload each zip under Skills and switch it on (to update: remove, upload the new
zip). Connectors: the planning connector and Google Drive on. Then: `Start a draft take-off for <council> <reference>`.

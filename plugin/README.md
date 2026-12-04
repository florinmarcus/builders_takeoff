# builders-takeoff plugin

The gateway on the firm's laptop. The Claude app loads it; it brings the skills and rules. Connectors to the
firm's files are added by the firm in the Claude app (parking lot P3).

```mermaid
flowchart LR
    app["Claude app<br/>(firm's laptop)"] --> pl["plugin"]
    pl --> sk["skills/draft-takeoff<br/>reads drawings, measures, writes the draft"]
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
| `skills/draft-takeoff/SKILL.md` | v0 (W1.5): step 1, reads drawings, writes `review.v1.json`, checks it and makes the views with its own copy of the check |
| `skills/review-takeoff/` | v0 (W1.14): step 2, goes through the draft with the builder, `save_answers.py` saves `review.vN+1.json` and the views |
| `skills/planning-takeoff/` | v0 (W1.27): "Start a draft take-off for <council> <reference>" from the jobs card; planning connector in, Google Drive out; rough costs on request ([design](../architecture/design/planning-takeoff.md)) |
| `skills/review-check/` | runtime kit (W1.5a): runs the review check (`--views` writes `review.md` and `review.csv`); steps in `TRY-IT.md` |
| Agents | none yet |
| Connectors | none bundled yet (P3) |

Check: `claude plugin validate ./plugin`.

## Install or update in the Claude app (demo, W1.27)

Each skill folder carries everything it needs, so it can be uploaded alone.

1. Zip `plugin/skills/planning-takeoff` and `plugin/skills/draft-takeoff` (and `review-takeoff` to go through a
   draft). Keep the folder itself in each zip.
2. Claude app: Settings, Capabilities: code execution on. Under Skills, upload each zip and switch it on. To
   update, remove the old one and upload the new zip.
3. Settings, Connectors: the planning connector and Google Drive both on.
4. New chat: `Start a draft take-off for <council> <reference>`.

Claude Code instead: the repo root has `.claude-plugin/marketplace.json`. Once this is on `main`:
`/plugin marketplace add florinmarcus/builders-takeoff`, then
`/plugin install builders-takeoff --marketplace florinmarcus/builders-takeoff` (private repo: GitHub access
needed). From a checkout of any branch: `claude --plugin-dir ./plugin`.

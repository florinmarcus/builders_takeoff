# 0071. The live page reads the job folder itself; the firm's Claude publishes its own copy

Date: 2026-12-14. Status: **accepted** 2026-12-14 by Florin (option A), relayed by the manager (W1.41). Builds on ADR 0045, 0046, 0047.
Production blocker 2.

## Context: the hand steps today

```mermaid
flowchart LR
    run["run on the PC<br/>evals/live.py, grill human"] -- "writes" --> tf[("job folder<br/>trace.jsonl, qN.png")]
    tf -. "HAND A: Claude reads it,<br/>ArtifactData set jobs/ID,<br/>uploads qN.png as an asset" .-> db[("page's db<br/>jobs/, answers/")]
    db --> page["live page<br/>plugin/live-view"]
    page -- "Yes / text / voice:<br/>answers/ID-qN + a comment" --> db
    db -. "HAND B: Claude reads the answer,<br/>appends a line to answers.jsonl" .-> af[("job folder<br/>answers.jsonl")]
    af -- "wait_answer polls" --> run
```

Checked in code: the run reads and writes only files in the job folder (`extract/trace.py`, `evals/grill.py`
`human`); the page reads and writes only its artifact database (`plugin/live-view/index.html`: `jobs`, `answers`).
No code joins the two. A and B were done by Claude on request, every event and every answer.

Platform fact (artifact runtime contract 0.2.110, `desktop` capability): an artifact installed as a desktop app can
read and write files on the PC (`desktop.fs`), but only with "full-access", and full-access is **refused** unless the
artifact belongs to the viewer's own organization (or an owner Anthropic approved). So ADR 0046's "we publish it
once; each customer installs it" cannot give the page the job folder.

## Options

| | A. The page reads the job folder (recommended) | B. Claude in the chat ferries |
|---|---|---|
| How | Page installed as a desktop app with full-access: reads `~/Take-offs/*/trace.jsonl` and `qN.png` every 2 s, appends the answer to `answers.jsonl` | The skill keeps Claude in a loop: a kit script turns the trace into a db document, Claude writes it with ArtifactData and polls `answers`, a kit script appends each answer |
| Who publishes the page | The firm's own Claude, on the first job: the plugin carries the page HTML and the skill publishes it in the firm's account | Us, once; or the firm |
| Hand steps | none; no model between page and run | none by a person, but every event and answer is a model turn |
| Where it works | Claude desktop app, installed app only (Windows, Mac) | anywhere the page opens: browser, phone |
| Cost, risk | none per question | tokens per poll; the chat turn must stay open for the whole run (an hour on a big job); stops if the chat idles |
| Firm data | stays on the PC (ADR 0046 point 4) | trace text and drawing pieces go into the artifact db in the firm's claude.ai account |

## Decision

**Option A.**

1. The page (`plugin/live-view/index.html`, shipped in the plugin) is installed as a desktop app with full-access.
   It reads `~/Take-offs/*/trace.jsonl`, `job.json`, `qN.png` and the final `takeoff.csv` every 2 seconds, and appends
   each answer to `~/Take-offs/<job>/answers.jsonl`. It has no database and no comments: no model between page and run.
2. The firm's own Claude publishes the page once, on the first job, and keeps its url in `~/Take-offs/live-page.json`
   (`plugin/skills/draft-takeoff/live-page.md`). Changes ADR 0046 point 1: not one copy published by us.
3. One answer line is `{"t": time, "q": whole number from 1, "text": not empty}`. Its reader,
   `extract.trace.wait_answer`, fails closed: a finished line that breaks the rule stops the run with its line number.
4. Phone answers are not in scope (option B, later if asked).

## Consequences

- ADR 0046 point 1 changes (the firm publishes its own copy). Phone answers would need B.
- Either way, a person must try it once in Claude Desktop (P100): install, allow, answer one question.

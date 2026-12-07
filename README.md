# Builders take-off

**Draft quantity take-offs from building drawings, for small UK building firms, made by Claude and checked by the
estimator.**

Before a builder can price a job, someone measures the drawings: walls in m², concrete in m³, doors counted. That
is the take-off. It takes hours for every tender, and most tenders are lost, so most of that time is wasted.

This plugin gives the estimator a **draft** to start from. Every line is measured, sourced to its drawing and page, and
shows its working. Anything it cannot measure becomes a question, never a guess dressed as a fact. The estimator
checks it, corrects it and prices it. We never send a price to anyone.

```mermaid
flowchart LR
    e(["Estimator<br/>Claude app"]) --> p["Take-off plugin<br/>skills, rules, checks"]
    d[("Drawings<br/>firm's folder or<br/>council planning documents")] --> p
    p --> r["Reviewer agent<br/>checks the draft,<br/>up to 3 rounds"]
    r --> x(["Excel take-off<br/>quantities, sources, workings,<br/>open questions"])
    x --> e
```

## What it does

- **Measures to the method UK estimators use** (RICS NRM 1), element by element, from the drawings and the
  specification.
- **Shows where every number came from:** drawing, page and how it was measured, with sums that are checked.
- **Asks instead of guessing:** missing dimensions and unclear notes become a list of questions for the estimator.
- **Starts from a planning job:** "Start take-off" on a planning application reads the council's drawings and saves
  the draft to the builder's Google Drive.
- **Runs on the firm's own Claude plan.** Drawings stay in the firm's own storage.

## How good is it

Measured against one firm's real, priced take-offs (16 past jobs; 8 used for tuning, 3 kept back and never tuned
on), scored line by line by a blind judge:

- **Coverage:** the draft covers **85%** of the lines the firm's estimator priced (up from 80% in the last round).
- **Quantities** within tolerance are the current work: that is where a draft most needs the estimator.

A change is kept only when it beats run-to-run noise. Method: [eval design](architecture/design/evals.md).

## What it does not do

- **No prices or quotes.** It drafts quantities; pricing stays with the builder.
- **No sign-off.** A draft for an estimator to check, not a finished bill of quantities.
- **NRM is RICS copyright.** The rules here are in our own words and cite section numbers only.

## Status

Alpha, running from the plugin in the Claude app. Next: quantity accuracy, then a pilot with an estimator.
[Work plan](requirements/workplan.md).

## For engineers

| To... | Read |
|---|---|
| See how it works: plugin, agents, review loop, evals | [architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md) |
| How the AI team builds it: manager, workers, hooks, gates | [loop engineering](architecture/design/loop.md) |
| Work on it, with or without an AI agent | [AGENTS.md](AGENTS.md) |
| See why it was built this way | [decisions/](decisions/) |

```
uv sync && uv run pytest -q
```

## Licence

[MIT](LICENSE) ([ADR 0037](decisions/0037-open-source-under-mit.md)). NRM is RICS copyright and is not in this
repository. Drawings and take-offs that firms share stay theirs and are never stored here.

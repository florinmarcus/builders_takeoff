# Builders take-off

**Draft quantity take-offs from building drawings, for small UK building firms, made by Claude and checked by the
estimator.**

Before a builder can price a job, someone measures the drawings: walls in m², concrete in m³, doors counted. That
is the take-off. It takes hours for every tender, and most tenders are lost, so most of that time is wasted.

The product will give the estimator a **draft** to start from. Every line is measured by code, sourced to its
drawing and page, and shows its working. Anything it cannot measure becomes a question, never a guess dressed as a
fact. The estimator checks it, corrects it and prices it. We never send a price to anyone.

```mermaid
flowchart LR
    d[("PDF drawings")] --> r["reader<br/>code first: walls,<br/>rooms, doors, windows"] --> b[("BIM model<br/>checks every element")]
    b -.-> q["quantities<br/>code; built in part"] --> t(["draft take-off<br/>sources, workings,<br/>open questions; for what<br/>the quantities hold"])
    classDef todo stroke-dasharray: 5 5
    class q todo
```

Solid: built. Dashed: not built yet.

## How it works

The route builds a BIM model of the building from the drawings ([ADR 0094](decisions/0094-route-builds-a-bim-model.md)).
The BIM model checks every element added to it and refuses a bad one with a reason. Code then measures the BIM model
under our rules, written in our own words and citing RICS NRM by section number. The draft is grouped by NRM 2 work section ([how](architecture/design/draft.md)); it holds no price, and has run on houses drawn by code, and once on six real ones (before W1.334; not yet again).

## How good is it

Not measured yet for this route. Every draft will be scored line by line against one firm's real take-offs (16 past
jobs: 8 for tuning, 3 kept back and never tuned on), on the lines the drawings show, in bands by number: within 10%,
25%, 50%. Target: every line within 10%. Method: [evals](architecture/design/evals.md).

## What it does not do

- **No prices or quotes.** It drafts quantities; pricing stays with the builder.
- **No sign-off.** A draft for an estimator to check, not a finished bill of quantities.
- **NRM is RICS copyright.** The rules here are in our own words and cite section numbers only.

## Status

The BIM reader is being built; nothing ships to a firm yet ([ADR 0095](decisions/0095-clean-slate-for-the-bim-model-route.md)).
[Work plan](requirements/workplan.md).

## For engineers

| To... | Read |
|---|---|
| Work on it, with or without an AI agent | [AGENTS.md](AGENTS.md) |
| See how it works | [architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md) |
| How the AI team builds it: manager, developers, hooks, gates | [loop engineering](architecture/design/loop.md) |
| See why it was built this way | [decisions/](decisions/) |

```
uv sync && uv run pytest -q
```

## Licence

[MIT](LICENSE) ([ADR 0037](decisions/0037-open-source-under-mit.md)). NRM is RICS copyright and is not in this
repository. Drawings and take-offs that firms share stay theirs and are never stored here.

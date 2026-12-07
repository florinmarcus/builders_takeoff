# builders-takeoff

Draft quantity take-offs for small UK building firms, made from drawings by Claude on the firm's own Claude plan.

A take-off is the list of quantities an estimator measures from drawings: walls in m2, foundations in m3, doors as a
number. It is the first step of a price. This project gives the estimator a **draft**: measured, sourced to the
drawing and page, in a fixed layout. The estimator checks it, corrects it and prices it. We never send a price
to anyone.

Status: **early.** The review file (schema, checks, views) is built; no working take-off skill yet. What is next: [work plan](requirements/workplan.md).

```mermaid
flowchart LR
    e["Estimator<br/>(laptop, Claude app)"] --> p["builders-takeoff plugin<br/>skills + rules"]
    p --> d[("Firm's drawings<br/>own cloud storage")]
    p --> c[("Council planning documents<br/>planning connector")]
    p --> o["Draft take-off<br/>(spreadsheet, for the estimator to check)"]
```

## How it works (planned)

1. The estimator opens the Claude app and asks: "Draft a take-off for this job."
2. The plugin's skill reads the drawings: from the firm's own files, or from council planning documents.
3. It finds the scale, measures by element, and writes each quantity with its source (drawing, page, how measured).
4. Anything it cannot measure goes into a list of questions, never a guess shown as a fact.

Measurement follows RICS NRM (New Rules of Measurement). NRM is RICS copyright: it is not in this repository and is
never quoted at length to users. See [context](context/README.md).

## Where to read

| To... | Read |
|---|---|
| Understand the problem and the users | [context](context/README.md) |
| Understand the parts | [architecture](architecture/ARCHITECTURE.md) |
| See how we work: manager, workers, hooks | [loop engineering](architecture/design/loop.md) |
| Rules for people and agents | [AGENTS.md](AGENTS.md) |
| Decisions | [decisions/](decisions/) |
| What is next, and the shortcuts | [work plan](requirements/workplan.md), [parking lot](requirements/parking-lot.md) |
| The plugin | [plugin/README.md](plugin/README.md) |

## Set-up for developers

```
uv sync                                # dev tools from uv.lock (ADR 0014; uv pinned in pyproject.toml)
uv run pytest -q
python tools/gates.py install     # the same commit checks as a git hook, for clones outside Claude Code
```

## Licence

[MIT](LICENSE). NRM is RICS copyright and is not in this repository. Drawings and take-offs that firms share stay
theirs and are never stored here.

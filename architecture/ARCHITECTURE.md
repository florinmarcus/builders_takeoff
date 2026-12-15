# Architecture

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → [map](README.md) → **this page**.

Two environments. Ours builds and tests the product. The firm's uses it. They share only the plugin and,
later, a connector.

```mermaid
flowchart TB
    subgraph ours["Our environment (build)"]
        repo[("builders-takeoff repo<br/>skills, rules, tests")]
        mgr["Manager session"] --> w["Worker sessions<br/>and forks"]
        w --> repo
        hooks["Hooks and CI<br/>(gates.py)"] --> repo
        nrm[("Private store<br/>NRM copy, not in git")]
        tests[("Test inputs: public<br/>council planning documents")]
        w -.-> nrm
        w -.-> tests
    end
    subgraph firm["Firm's environment (use)"]
        lap["Estimator's laptop<br/>Claude app"] --> plug["builders-takeoff plugin"]
        plug --> rvw["takeoff-reviewer<br/>subagent"]
        plug --> store[("Firm's cloud folder<br/>drawings, past take-offs")]
        plug --> pc["Planning connector<br/>(planning-harvest)"]
        plug --> out["Draft take-off<br/>spreadsheet"]
        pc -->|"Start take-off<br/>(jobs card)"| plug
        plug --> gd[("Builder's Google Drive<br/>Take-offs/")]
    end
    repo -->|"release: plugin version"| plug
```

## Parts

| Part | Where | What it does |
|---|---|---|
| Plugin | `plugin/` | Skills and rules the Claude app loads on the firm's laptop. The gateway. |
| Plugin install | `.claude-plugin/marketplace.json` | Marketplace `takeoff` at the repo root, listing `./plugin`; takeoff v1 alpha (1.0.0-alpha.3) runs from the installed plugin (ADR 0026, [how to run](../docs/run-from-plugin.md)). |
| Draft take-off skill | `plugin/skills/draft-takeoff/` | Finds and sorts the documents (builder says yes), finds the scale, measures, writes the draft, runs the review loop. |
| Take-off from a planning job | `plugin/skills/planning-takeoff/`, [design](design/planning-takeoff.md) | From the jobs card's "Start take-off": reads the job's drawings through the planning connector, measures by the draft-takeoff steps, saves to the builder's Google Drive. Rough costs only on request (ADR 0031). |
| Reviewer agent | `plugin/agents/takeoff-reviewer.md` | The independent reviewer (rubric v3) as a plugin subagent: read only, file paths only, up to 3 rounds from the skill (ADR 0026). |
| Rules | `plugin/skills/draft-takeoff/method/nrm1-map.v1.json` | Our 15 sections to NRM 1 codes, line ranges in the private extraction, unit and a rule in our own words (ADR 0021). |
| Rules | `plugin/skills/draft-takeoff/method/nrm1-rules.v1.json` | Rule cards: one per NRM 1 code, how to measure it in our own words; the primary method source, shipped in the plugin (ADR 0025). |
| Review file | `takeoff/`, [design](design/review-file.md) | Schema, checks, version check, Markdown and spreadsheet views. Plain code. |
| Take-off loop | `takeoff/loop.py`, [design](design/takeoff-loop.md) | Drafter, plain-code checks and an independent reviewer, up to 3 rounds, on the laptop (ADR 0018). The headless route, for evals; the plugin runs the same loop in the app (ADR 0026). |
| Demo pack | `tools/demo_pack.py`, [design](design/demo-pack.md) | One HTML page for a customer demo: plain prompt against our take-off, reviewer catches, scores, cost. |
| Gates | `tools/gates.py`, `.claude/settings.json` | Commit and push checks. See [loop engineering](design/loop.md). |
| Specs | `architecture/workspace.dsl`, [flow map](flows.md) | C4 context and containers; each code path's flow doc, kept in step by the sync gate. `python tools/where.py <topic>`. |
| Method | [method](design/method.md) | **Start here for the route and the scores.** Dictionary v2, job inventory, house, draft, judge; the cheap tests before full runs; rungs; drawings-only headline; deep dive by stage. |
| House route | `extract/`, [design](design/extract.md), [method](design/method.md) | Inventory first (`extract/keyset.py`, ADR 0057), then the house measures only the listed entries, then draft v13 writes one line per entry in code (ADR 0028, ADR 0030, ADR 0054, ADR 0058). |
| Evals | `evals/`, [design](design/evals.md) | Golden set on the laptop (8 work, 3 holdout, 5 left out), ideal sets, short circuit, pair judge (headline, drawings only) and node judge (view), score ledger `evals/scores.csv`, private scores page. |
| Data dictionary | `method/dictionary.v*.json`, `extract/nodes.py`, [contract](design/dictionary/README.md) | What a take-off measures, as nodes; the job inventory every stage reads, frozen before the house (ADR 0055, ADR 0057). |
| Tests | `tests/` | Plain-code tests. Quality is measured by the evals, not the tests. |

## How a take-off is made and measured (the method)

```mermaid
flowchart LR
    dict[("dictionary v2")] --> ks["job inventory<br/>WHAT the job has"] --> house["house<br/>HOW MUCH"] --> draft["draft<br/>one line per entry"]
    draft --> judge["judge (evals only)"] --> ledger[("scores.csv")]
```

Detail, cheap tests and rungs: [the method](design/method.md).

## Data flow for one take-off (planned)

```mermaid
sequenceDiagram
    actor E as Estimator
    participant C as Claude app + plugin
    participant S as Firm's folder or planning connector
    E->>C: "Start the takeoff from the drawings"
    C->>S: find, sort and read the documents
    S-->>C: PDF pages (text and images)
    C-->>E: the document list
    E->>C: yes (or corrections)
    C->>C: find scale, measure by section, check
    C->>C: reviewer subagent, up to 3 rounds
    C->>S: save review.v1.json and review.xlsx (step 1)
    C-->>E: draft take-off + questions
    E->>C: step 2: answers and corrections
    C->>S: save review.v2.json, view, spreadsheet
    E->>E: check, price
```

No server of ours sees the firm's drawings in this design. If that changes, it needs an ADR and the firm's consent.

Decisions: [decisions/](../decisions/).

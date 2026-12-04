# Architecture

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
| Draft take-off skill | `plugin/skills/draft-takeoff/` | Reads drawings, finds the scale, measures, writes the draft. |
| Take-off from a planning job | `plugin/skills/planning-takeoff/`, [design](design/planning-takeoff.md) | From the jobs card's "Start take-off": reads the job's drawings through the planning connector, measures by the draft-takeoff steps, saves to the builder's Google Drive. Rough costs only on request (ADR 0019). |
| Rules | `plugin/skills/draft-takeoff/` (to come) | Our own words for how each element is measured, citing NRM sections. |
| Review file | `takeoff/`, [design](design/review-file.md) | Schema, checks, version check, Markdown and spreadsheet views. Plain code. |
| Gates | `tools/gates.py`, `.claude/settings.json` | Commit and push checks. See [loop engineering](design/loop.md). |
| Specs | `architecture/workspace.dsl`, [flow map](flows.md) | C4 context and containers; each code path's flow doc, kept in step by the sync gate. `python tools/where.py <topic>`. |
| Tests | `tests/` | Plain-code tests. Take-off quality evals come later (parking lot). |

## Data flow for one take-off (planned)

```mermaid
sequenceDiagram
    actor E as Estimator
    participant C as Claude app + plugin
    participant S as Firm's folder or planning connector
    E->>C: "Draft a take-off for this job"
    C->>S: list and read drawings
    S-->>C: PDF pages (text and images)
    C->>C: find scale, measure by section
    C->>S: save review.v1.json (step 1)
    C-->>E: draft take-off + questions
    E->>C: step 2: answers and corrections
    C->>S: save review.v2.json, view, spreadsheet
    E->>E: check, price
```

No server of ours sees the firm's drawings in this design. If that changes, it needs an ADR and the firm's consent.

Decisions: [decisions/](../decisions/).

# Architecture map

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this map**.

Every design doc is on this tree. Before you read code, run `python tools/where.py <topic>`: it jumps to the leaf.

```mermaid
flowchart TD
    agents["AGENTS.md<br/>route, rules, scoring"] --> map["this map"]
    map --> reader["design/bim-reader.md<br/>drawings in, BIM model out"]
    map --> bim["design/bim.md<br/>plans drawn from a BIM model"]
    bim --> survey["design/drawing-survey.md<br/>what real jobs' drawings hold"]
    map --> bm["design/bim-model.md<br/>the add contract, checks"]
    map --> calls["design/model-calls.md<br/>the AI: typed, stateless calls"]
    map --> rf["design/review-file.md<br/>the take-off line format"]
    map --> evals["design/evals.md<br/>scorer, expected set, golden set"]
    evals --> tg["design/tech-golden.md<br/>invented cases, known answers"]
    map --> loop["design/loop.md<br/>gates, hooks, push review"]
    map --> cg["design/code-guidelines.md<br/>layers, names, one job, early checks"]
    cg --> ddd["design/domain-model.md<br/>contexts, glossary"]
    map --> rr["design/rules-register.md<br/>every threshold, its evidence"]
    map --> flows["flows.md<br/>code path to flow doc (gate)"]
    map --> adr[("decisions/<br/>ADRs")]
    agents --> ctx["../context/README.md<br/>why, users, NRM"]
    agents --> prod["../production/README.md<br/>what ships (nothing yet)"]
```

| Doc or folder | What | Link |
|---|---|---|
| `bim/reader/` | the reader: plan sheet PDF to walls, written as an IFC file | [design/bim-reader.md](design/bim-reader.md) |
| `bim/bimmodel/` | the BIM model: one add API, every add checked, refused with a reason | [design/bim-model.md](design/bim-model.md) |
| `bim/` | plans and sheets drawn from a BIM model; the comparer | [design/bim.md](design/bim.md) |
| survey | the drawings of the 8 work-set jobs: kinds, scales, style; what the generated set should copy | [design/drawing-survey.md](design/drawing-survey.md) |
| `ai/` | the AI calls: one typed task per call, checked by code | [design/model-calls.md](design/model-calls.md) |
| `takeoff/` | the review file: the take-off line format and its checks | [design/review-file.md](design/review-file.md) |
| `evals/`, `method/` | the scorer, the expected set, the line check; NRM rule cards and node names | [design/evals.md](design/evals.md) |
| `tests/tech_golden/` | invented cases with known answers | [design/tech-golden.md](design/tech-golden.md) |
| `tools/`, `.claude/`, `.github/` | gates, hooks, where, push review, parking lot | [design/loop.md](design/loop.md) |
| all code | layers, names, one job, early checks; contexts and words | [design/code-guidelines.md](design/code-guidelines.md), [design/domain-model.md](design/domain-model.md) |
| every rule | each threshold and its evidence | [design/rules-register.md](design/rules-register.md) |
| code path to flow doc | the table the sync gate reads | [flows.md](flows.md) |
| why, users, NRM | the problem and the people | [../context/README.md](../context/README.md) |
| shipping | what reaches a firm (nothing yet) | [../production/README.md](../production/README.md) |
| decisions | every ADR, numbered | [../decisions/](../decisions/) |

**Two environments** ([ADR 0001](../decisions/0001-scope-and-two-environments.md)). Ours (this repo, cloud sessions,
Florin's laptop) builds and tests. The firm's (their laptops, the Claude app, their storage) will use the product.
Nothing ships to a firm today: the BIM route's draft is not built yet
([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md)).

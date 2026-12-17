# Architecture map

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this map**.

Every design doc is on this tree. Before you read code, run `python tools/where.py <topic>`: it jumps to the leaf.

**The BIM-model route: start at [design/bim.md](design/bim.md).** It shows the full circle, the life cycle every
element follows, and a worked example, then links down to the reader, the gate and the survey.

This diagram shows every design doc as a tree: the route's entry page first, its detail pages under it, then the
docs for the AI calls, the take-off format, scoring, the loop, the code rules and the decisions.

```mermaid
flowchart TD
    agents["AGENTS.md<br/>route, rules, scoring"] --> map["this map"]
    map --> bim["design/bim.md: START HERE<br/>the route: full circle,<br/>life cycle of one element"]
    bim --> reader["design/bim-reader.md<br/>stages 1-3: find, label, measure"]
    bim --> bm["design/bim-model.md<br/>stages 4-6: the gate,<br/>add contract, checks"]
    bim --> survey["design/drawing-survey.md<br/>what real jobs' drawings hold"]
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
| `bim/` (start here) | the route's entry page: full circle, life cycle of one element, worked example; plans and sheets drawn from a BIM model; the comparer | [design/bim.md](design/bim.md) |
| `bim/reader/` | the reader, life-cycle stages 1 to 3: plan sheet PDF to walls, written as an IFC file | [design/bim-reader.md](design/bim-reader.md) |
| `bim/bimmodel/` | the gate, life-cycle stages 4 to 6: one add API, every add checked, refused with a reason | [design/bim-model.md](design/bim-model.md) |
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

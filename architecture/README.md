# Architecture map

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this map**.

Every design doc is on this tree. Before you read code, run `python tools/where.py <topic>`: it jumps to the leaf.

```mermaid
flowchart TD
    agents["AGENTS.md<br/>route, rules, scoring"] --> map["this map"]
    map --> reader["design/bim-reader.md<br/>drawings in, BIM model out"]
    map --> bim["design/bim.md<br/>plans drawn from a BIM model"]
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
```

| Folder | What | Flow doc |
|---|---|---|
| `bim/` | the route: the reader (PDF to BIM model), the BIM model, IFC file, plans | bim-reader.md, bim.md |
| `ai/` | the AI calls: one typed task per call, checked by code | model-calls.md |
| `takeoff/` | the review file: the take-off line format and its checks | review-file.md |
| `evals/`, `method/` | the scorer, the expected set, the line check; NRM rule cards and node names | evals.md |
| `tools/` | gates, hooks, where, review, parking lot | loop.md |

**Two environments** ([ADR 0001](../decisions/0001-scope-and-two-environments.md)). Ours (this repo, cloud sessions,
Florin's laptop) builds and tests. The firm's (their laptops, the Claude app, their storage) will use the product.
Nothing ships to a firm today: the BIM route's draft is not built yet
([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md)).

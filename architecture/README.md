# Architecture map: what to read, and when

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → **this map**.

Every design doc is on this tree. Start at the top and go down only as far as your task needs. Before you read
code, run `python tools/where.py <topic>` (see AGENTS.md, "where.py: run it first"): it jumps straight to the leaf.

```mermaid
flowchart TD
    claude["CLAUDE.md<br/>points to AGENTS.md"] --> agents["AGENTS.md<br/>rules, read first, scoring"]
    agents --> map["architecture/README.md<br/>this map"]
    map --> arch["ARCHITECTURE.md<br/>two environments, parts"]
    map --> method["design/method.md<br/>route, cheap tests, rungs, scores"]
    map --> loop["design/loop.md<br/>gates, where first, night run"]
    map --> cg["design/code-guidelines.md<br/>layers, names, one job, early checks"]
    cg --> ddd["design/domain-model.md<br/>contexts, glossary, aggregates"]
    map --> plug["plugin side"]
    map --> flows["flows.md<br/>code path to flow doc"]
    map --> adr[("decisions/<br/>ADRs")]
    map --> api["public APIs (review-file.md)<br/>takeoff.api, takeoff.quantities"]
    api -.-> rf

    method --> dict["design/dictionary/README.md<br/>dictionary and inventory contract"]
    method --> evals["design/evals.md<br/>runner, judge, ledger"]
    method --> tg["design/tech-golden.md<br/>synthetic jobs, known answers"]
    tg --> pb["design/prompt-bench.md<br/>one call, one prompt, known answers"]
    method --> rr["design/rules-register.md<br/>every threshold, its evidence"]
    method --> il["design/improvement-loop.md<br/>findings register, stage score, fixes"]
    method --> extract["design/extract.md<br/>house route, pages to house"]
    extract --> calls["extract.md: running model calls<br/>rung runner, call limit, answer cache"]
    evals --> votes["evals.md: judge votes side by side"]
    method --> measures["design/measures.md<br/>same house in, same quantities out"]
    method --> mc["design/model-calls.md<br/>small, stateless, parallel calls"]
    method --> parts["design/parts.md<br/>parts stage, SQLite (accepted, not built)"]
    method --> pieces["design/pieces.md<br/>scan builds pieces (proposed)"]
    pieces --> ifct["decisions/0094<br/>route builds a BIM model (proposed)"]
    dict --> stages["dictionary/stages/README.md<br/>stage flow"]
    stages --> s1["1-scan"] & s2["2-keyset, 2-keyset-schema,<br/>2-schedules"] & s3["3-house"] & s4["4-draft"] & s5["5-judge, 5-judge-compare"] & s6["6-score"]
    dict --> dsub["build, model, levels, freeze,<br/>life, query, migration,<br/>open-questions, reviews"]

    loop --> discovery["design/discovery.md<br/>Dropbox map"]
    plug --> dt["design/draft-takeoff.md"] & rt["design/review-takeoff.md"] & pt["design/planning-takeoff.md"]
    plug --> rf["design/review-file.md"] & tl["design/takeoff-loop.md"] & lv["design/live-view.md"] & dp["design/demo-pack.md"]

    flows -.-> code[("code: extract/, evals/,<br/>takeoff/, tools/, plugin/")]
    s2 -.-> code
    evals -.-> code
```

| Node | Read it when |
|---|---|
| [AGENTS.md](../AGENTS.md) | always, first: rules, how to do a work item, scoring, commands |
| [ARCHITECTURE.md](ARCHITECTURE.md) | you need the big picture: our environment vs the firm's, the parts table |
| [method](design/method.md) | any work on the route (dictionary, inventory, house, draft, judge) or on scores |
| [dictionary contract](design/dictionary/README.md) | you change what a take-off measures (nodes) or the inventory |
| [stage flow](design/dictionary/stages/README.md) | you work on one stage; then read only that stage's file |
| [1-scan](design/dictionary/stages/1-scan.md) | transcripts and the spec digest |
| [2-keyset](design/dictionary/stages/2-keyset.md), [schema](design/dictionary/stages/2-keyset-schema.md), [schedules](design/dictionary/stages/2-schedules.md) | the inventory, its file, schedule rows; test 1 |
| [3-house](design/dictionary/stages/3-house.md) | the house measures the listed entries |
| [pieces](design/pieces.md) | the scan builds pieces of the building (spaces, elements) with facts per page (ADR 0091, proposed) |
| [BIM model (ADR 0094)](../decisions/0094-route-builds-a-bim-model.md) | the route builds a BIM model, saved as an IFC file, and code measures it; the full-circle test, the fail-early rule, what stays on top (proposed) |
| [bim reader](design/bim-reader.md) | the new reader: plan sheets in, a BIM model out (walls first); increments and pass marks |
| [bim](design/bim.md) | floor plans drawn from a BIM model; the full-circle test, stage 1 (ADR 0094) |
| [parts](design/parts.md) | the parts stage between inventory and house: one row per part, state in SQLite (ADR 0090, accepted, not built); its proof test |
| [model calls](design/model-calls.md) | you change how a stage calls the model (split, limit, cache; ADR 0063; typed task functions and fixes: ADR 0064) |
| [4-draft](design/dictionary/stages/4-draft.md) | draft lines from the house; rule 4 |
| [5-judge](design/dictionary/stages/5-judge.md), [compare](design/dictionary/stages/5-judge-compare.md) | firm lines placed and compared |
| [6-score](design/dictionary/stages/6-score.md) | the short circuit (test 2) and ledger rows |
| [build](design/dictionary/build.md), [model](design/dictionary/model.md), [levels](design/dictionary/levels.md), [freeze](design/dictionary/freeze.md), [life](design/dictionary/life.md), [query](design/dictionary/query.md), [migration](design/dictionary/migration.md), [open questions](design/dictionary/open-questions.md), [reviews](design/dictionary/reviews.md) | the dictionary's own detail: how it is built, its data model, key levels, freezing, an entry's life, queries, what moved, what is undecided, deep dive findings |
| [evals](design/evals.md) | you run or change the scorer, judge, ledger or compare |
| [code guidelines](design/code-guidelines.md) | before you design or write code: layers, domain names, one job each, one validator per state, early (ADR 0067) |
| [domain model](design/domain-model.md) | before you name a thing or place a rule: the contexts, the glossary (one name per term), each aggregate's rules, the migration order (ADR 0068, accepted) |
| [tech golden set](design/tech-golden.md) | you change scoring or route logic: synthetic jobs with known answers gate it first |
| [prompt bench](design/prompt-bench.md) | you change a house prompt: each call alone on synthetic houses, by band, before a rung (ADR 0080) |
| [rules register](design/rules-register.md) | before you change, loosen or judge any threshold |
| [improvement loop](design/improvement-loop.md) | before any fix for a lost firm line: the findings register, the stage score, the frozen ruler, the weekly rung (ADR 0084) |
| [extract](design/extract.md) | pages, transcripts, the older house route |
| [measures](design/measures.md) | one key from house to draft to score |
| [loop](design/loop.md) | gates, hooks, where first, push, review, night run |
| [discovery](design/discovery.md) | reading a firm's Dropbox |
| [draft-takeoff](design/draft-takeoff.md), [review-takeoff](design/review-takeoff.md), [planning-takeoff](design/planning-takeoff.md) | the plugin's skills on the firm's laptop |
| [review-file](design/review-file.md), [takeoff-loop](design/takeoff-loop.md) | the review file and the drafter-reviewer loop |
| [public APIs](design/review-file.md#the-public-api-w124-adr-0013), [house API](design/review-file.md#the-house-quantities-api-w134-adr-0062) | other repos read us: `takeoff.api` (review file, ADR 0013) and `takeoff.quantities` (house quantities, tags `takeoff-house-api-vX.Y.Z`, ADR 0062) |
| [running model calls](design/extract.md#running-model-calls-w134), [judge votes](design/evals.md) | run a rung (`extract.rung`), the call limit and rate-limit waits (`extract.slots`), the answer cache; numbers in E83 |
| [live-view](design/live-view.md), [demo-pack](design/demo-pack.md) | the live page; the customer demo |
| [flows](flows.md) | which doc you must update with a code change (the sync gate) |
| [decisions/](../decisions/) | why something is so; add an ADR for a new decision |

Every design doc starts with a "Where am I" line that links back up this tree.

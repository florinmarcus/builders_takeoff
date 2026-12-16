# Flow map: code path to flow doc

> Where am I: [CLAUDE.md](../CLAUDE.md) → [AGENTS.md](../AGENTS.md) → [map](README.md) → **this page**.

Each code path has the flow doc that describes it (ADR 0005 s4). The push gate and CI read this table: a code path
changed with its flow doc unchanged blocks the push, unless a commit that changes the path says
`Docs: no change, because <reason>`. Code: `tools/gates.py` (`sync_problems`). Lookup: `python tools/where.py <topic>`.

```mermaid
flowchart LR
    code["code path changed<br/>(base..HEAD)"] --> map["this table:<br/>a file row beats a folder row"]
    map --> doc{"its flow doc<br/>changed too?"}
    doc -- yes --> ok["passes"]
    doc -- no --> w{"a commit touching it says<br/>Docs: no change, because ..."}
    w -- yes --> log["passes, logged"]
    w -- no --> x["blocked"]
```

- A row ending in `/` is a folder: every file under it. `*` matches any characters. A file row beats a folder row.
  If several rows of the same kind match, changing any one of their docs is enough.
- Paths not in the table are not checked. A new part gets a flow doc and a row here.
- The method hub, [method.md](design/method.md), is not a flow doc: it maps the route (dictionary, inventory,
  house, draft, judge) to the stage contracts under `architecture/design/dictionary/stages/`. `extract/` and
  `evals/` code is covered by the rows below; the stage contracts get their own rows when their branches merge.
- Running model calls (rung runner, call limit, answer cache): [extract.md](design/extract.md#running-model-calls-w134);
  the house API: [review-file.md](design/review-file.md#the-house-quantities-api-w134-adr-0062).
- Before editing any path here, run `python tools/where.py <topic>`: the edit hook blocks until you have (W1.34).

| Code path | Flow doc |
|---|---|
| `evals/prompt_bench.py` | `architecture/design/prompt-bench.md` |
| `evals/bench_houses.py` | `architecture/design/prompt-bench.md` |
| `evals/bench_symbols.py` | `architecture/design/prompt-bench.md` |
| `evals/bench_keyset_fix.py` | `architecture/design/prompt-bench.md` |
| `evals/bench_expected.py` | `architecture/design/prompt-bench.md` |
| `bim/reader/` | `architecture/design/bim-reader.md` |
| `bim/` | `architecture/design/bim.md` |
| `extract/llm.py` | `architecture/design/model-calls.md` |
| `extract/tasks.py` | `architecture/design/model-calls.md` |
| `extract/keyset_calls.py` | `architecture/design/model-calls.md` |
| `extract/keyset_fix.py` | `architecture/design/model-calls.md` |
| `extract/house_calls.py` | `architecture/design/model-calls.md` |
| `tools/gates.py` | `architecture/design/loop.md` |
| `tools/gates_boot.py` | `architecture/design/loop.md` |
| `tools/review.py` | `architecture/design/loop.md` |
| `tools/review/` | `architecture/design/loop.md` |
| `tools/index.py` | `architecture/design/loop.md` |
| `tools/where.py` | `architecture/design/loop.md` |
| `tools/release.py` | `architecture/design/loop.md` |
| `tools/parking.py` | `architecture/design/loop.md` |
| `.claude/settings.json` | `architecture/design/loop.md` |
| `.github/workflows/` | `architecture/design/loop.md` |
| `tools/dropbox_map.py` | `architecture/design/discovery.md` |
| `tools/mock_dropbox.py` | `architecture/design/discovery.md` |
| `tools/dropbox_score.py` | `architecture/design/discovery.md` |
| `tools/dropbox_read.py` | `architecture/design/discovery.md` |
| `tools/golden_build.py` | `architecture/design/discovery.md` |
| `tools/demo_pack.py` | `architecture/design/demo-pack.md` |
| `takeoff/` | `architecture/design/review-file.md` |
| `takeoff/quantities.py` | `architecture/design/review-file.md` |
| `plugin/skills/*/takeoff/` | `architecture/design/review-file.md` |
| `plugin/skills/review-check/` | `architecture/design/review-file.md` |
| `takeoff/loop.py` | `architecture/design/takeoff-loop.md` |
| `takeoff/prompts/` | `architecture/design/takeoff-loop.md` |
| `takeoff/step2.py` | `architecture/design/review-takeoff.md` |
| `takeoff/loop.py` | `architecture/design/takeoff-loop.md` |
| `takeoff/prompts/` | `architecture/design/takeoff-loop.md` |
| `plugin/skills/*/takeoff/step2.py` | `architecture/design/review-takeoff.md` |
| `plugin/skills/review-takeoff/` | `architecture/design/review-takeoff.md` |
| `plugin/skills/draft-takeoff/` | `architecture/design/draft-takeoff.md` |
| `plugin/skills/planning-takeoff/` | `architecture/design/planning-takeoff.md` |
| `extract/` | `architecture/design/extract.md` |
| `extract/rung.py` | `architecture/design/extract.md` |
| `extract/trace.py` | `architecture/design/live-view.md` |
| `plugin/live-view/` | `architecture/design/live-view.md` |
| `extract/slots.py` | `architecture/design/extract.md` |
| `extract/llm.py` | `architecture/design/extract.md` |
| `extract/nodes.py` | `architecture/design/dictionary/stages/2-keyset.md` |
| `extract/keys.py` | `architecture/design/dictionary/levels.md` |
| `plugin/skills/draft-takeoff/method/dictionary*.json` | `architecture/design/dictionary/build.md` |
| `extract/dictbuild.py` | `architecture/design/dictionary/build.md` |
| `extract/dictionary.py` | `architecture/design/dictionary/build.md` |
| `extract/dictcover.py` | `architecture/design/dictionary/build.md` |
| `extract/dictgeneral.py` | `architecture/design/dictionary/build.md` |
| `evals/` | `architecture/design/evals.md` |
| `evals/judge_node.py` | `architecture/design/dictionary/stages/5-judge.md` |
| `evals/findings/` | `architecture/design/improvement-loop.md` |
| `evals/stage_score.py` | `architecture/design/evals.md` |

# Model calls: small, stateless, parallel

> Where am I: [map](../README.md) → [method](method.md) → **this page**. Decision: [ADR 0063](../../decisions/0063-model-calls-small-stateless-parallel.md). Next (proposed):
> [ADR 0064](../../decisions/0064-model-calls-are-typed-functions.md), each call a typed function that fixes its own answer in its session.

## One call (`extract/llm.py`)

```mermaid
flowchart LR
    p["prompt"] --> c{"--cache DIR given<br/>and hit? sha256(model, prompt)"}
    c -- yes --> a["answer"]
    c -- "no flag / miss" --> l["slot: BT_CALL_SLOTS<br/>shared by every process (slots.py)"] --> run["claude -p<br/>--no-session-persistence"]
    run -- "429 / 529 / overloaded" --> w["wait 30, 60, 120, 240 s"] --> l
    run -- "timeout, bad JSON" --> e["empty: stage retries or fails"]
    run -- ok --> a
```

Cache: opt-in flag only, never between a rung's two drafts (ADR 0036).

## Key set (`extract/keyset.py`, `keyset.v2.md`)

```mermaid
flowchart LR
    inp["scan: pages, rows, specs"] --> b["buildings call"]
    inp --> s["sheets x 4 by NRM group<br/>0-1 | 2.1-2.6 | 2.7-4 | rest"]
    inp --> r["rows calls | specs calls"]
    b -- "one building: B1 guess stands<br/>more: calls again, told them" --> m["merge_split"]
    s --> m
    r --> m
    m --> sp["seen_pages"] --> ty["typewords"] --> tw["drop_general_twins"] --> ck["check, patch call, freeze"]
```

All calls start together. Pages over 250,000 characters go in shares, 4 calls a share.

## House (`extract/house8.py`, `house.v15.md`)

```mermaid
flowchart LR
    ks[("keyset.json")] --> p["frame: plan"] & f["frame: faces"] & r["frame: roof"]
    p & f & r --> j["join_frames<br/>FR ids, assumptions, refs"]
    j --> sub["sub 0-1"] & env["env 2.1-2.6"] & int["int 2.7-4"] & svc["svc 5-8"]
    sub & env & int & svc --> st["whole_storey, check, settle"] --> h[("house.json")]
```

Three frame calls together, then four entry calls together.

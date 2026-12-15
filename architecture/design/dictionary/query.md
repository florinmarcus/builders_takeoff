# Query path

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026.
Code: `takeoff.quantities.query` (public, ADR 0062), also named `extract.query.query`.
Read with: [model.md](model.md), [levels.md](levels.md) (rooms add up to the storey), [life.md](life.md) (two outcomes).

```mermaid
sequenceDiagram
    participant W as any stage or scorer
    participant Q as query(job, node)
    participant K as keyset.json (frozen)
    participant R as house results
    participant H as house quantities
    participant D as draft lines
    W->>Q: query(job, node, [building, storey, room, layer])
    Q->>K: the entry for node
    K-->>Q: listed / question / not_on_job, type codes, rooms
    alt listed
        Q->>R: the house result of that entry
        R-->>Q: measured or question
        opt measured
            Q->>H: quantities of that entry
            H-->>Q: values + sources (page, how measured)
            Q-->>W: total at measured_at, summed up (rooms to storey, storeys to building), sources
        end
    else question or not_on_job
        Q-->>W: no quantity, the question or the reason
    end
    opt after the draft
        Q->>D: lines on node
        D-->>Q: line ids, quantities
        Q-->>W: same total, line ids (must equal the house total)
    end
```

`query` is plain code, no model. It **joins** the frozen inventory with the house's own results (changed 12 Dec after
the deep dive, M1): the inventory never holds `measured`. It reads only finished files, so the same call gives the
same answer at every stage.

## Public: the house-quantities API (W1.34, ADR 0062)

`query` lives in `takeoff/quantities.py`; builders_estimate reads it through `load(keyset, house)`. Contract and
diagrams: [review-file.md](../review-file.md#the-house-quantities-api-w134-adr-0062).


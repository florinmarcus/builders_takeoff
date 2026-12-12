# Query path

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md), [levels.md](levels.md) (rooms add up to the storey).

```mermaid
sequenceDiagram
    participant W as any stage or scorer
    participant Q as query(job, node)
    participant K as keyset.json (frozen)
    participant H as house quantities
    participant D as draft lines
    W->>Q: query(job, node, [building, storey, room, layer])
    Q->>K: the entry for node
    K-->>Q: outcome, type code, rooms
    alt outcome measured
        Q->>H: quantities of that entry
        H-->>Q: values + sources (page, how measured)
        Q-->>W: total (sum of rooms per storey, storeys per building), sources
    else question or not_on_job
        Q-->>W: no quantity, the question or the reason
    end
    opt after the draft
        Q->>D: lines on node
        D-->>Q: line ids, quantities
        Q-->>W: same total, line ids (must equal the house total)
    end
```

`query` is plain code, no model. It reads only frozen files, so the same call gives the same answer at every stage.

# Freeze rule, change log, rebuild

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [stages/2-keyset.md](stages/2-keyset.md) (writes and freezes), [stages/3-house.md](stages/3-house.md) and
[stages/4-draft.md](stages/4-draft.md) (write the change log).

- The key set freezes after its checks pass and **before any measuring**.
- A later stage never adds a node. It writes the thing it found to the key set's change log (stage, page, what,
  which node it thinks). The key set is then rebuilt from the scan texts, checked, frozen again, and the rebuild is
  logged with the reason. Stages after it run again.
- `keyset.json` records the scan and dictionary hashes; a write with other hashes is refused.

```mermaid
flowchart LR
    ks["2 job key set"] --> frz[("keyset.json<br/>FROZEN")]
    frz --> house["3 house"] --> draft["4 draft"]
    house -. "a node not in the list" .-> cl[("change log")]
    draft -. "a node not in the list" .-> cl
    cl -. "rebuild key set, logged" .-> ks
```

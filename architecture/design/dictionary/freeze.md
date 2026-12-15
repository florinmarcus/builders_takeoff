# Freeze rule, change log, rebuild

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [stages/2-keyset.md](stages/2-keyset.md) (writes and freezes), [stages/3-house.md](stages/3-house.md) and
[stages/4-draft.md](stages/4-draft.md) (write the change log).

- The inventory freezes after its checks pass and **before any measuring**. It holds `listed`, `question` and
  `not_on_job` only; the house writes its results to its own file ([life.md](life.md)), never into the inventory.
- A later stage never adds a node. It writes the thing it found to the inventory's change log (stage, page, what,
  which node it thinks).
- **Versioned rebuild** (changed 12 Dec after the deep dive, M2): the change log is a **named input** of the rebuild,
  beside the scan texts (the inputs test allows it). The rebuilt inventory carries `version` + 1 and the change log's
  hash. `freeze` accepts only `version` + 1 with a logged reason. Stages after it run again.
- **One rebuild per run.** After it, anything new found is a question, not a rebuild.
- `keyset.json` records the scan, dictionary, change-log and **inventory prompt** hashes, the **model**, its version,
  and the hash of the **checked output** (changed 12 Dec after deep dive 2, N7). The house refuses an inventory whose
  output hash differs: a hand edit is caught.
- **A run = one run folder** (`OUT/keyset/<prompt version>-<dictionary version>/`). A new prompt or dictionary
  version writes a **new folder** with inventory v1, never over the old one. Within a folder, any write other than the
  one rebuild is refused.
- `keyset.json` and the change log copy schedule text (locations, notes): they are **firm files**, laptop or the
  firm's storage only, never in git.

```mermaid
flowchart LR
    ks["2 job inventory<br/>v1"] --> frz[("keyset.json<br/>FROZEN v1")]
    frz --> house["3 house"] --> draft["4 draft"]
    house -. "a node not in the list" .-> cl[("change log")]
    draft -. "a node not in the list" .-> cl
    cl -. "named input,<br/>once per run" .-> rb["rebuild<br/>v2 + change-log hash"]
    rb --> frz2[("keyset.json<br/>FROZEN v2")]
    frz2 -. "new item after v2" .-> q[("question")]
```

# The BIM model viewer's file: what the run writes, and what turns red (W1.570)

**Purpose:** one file from which the BIM model viewer draws the house as it was read, and a test that stops a change of the BIM model that the viewer does not know of.

> Where am I: [architecture](../ARCHITECTURE.md) → [the run](run.md) → [the draft](draft.md) → **this page**. Code: `bim/viewer/`. The contract, whole: [issue 549, first comment](https://github.com/florinmarcus/builders_takeoff/issues/549#issuecomment-8280349966).

```mermaid
flowchart LR
    m["BIM model,<br/>as held"] --> w["bim/viewer/scene.py"]
    d["the finished draft,<br/>after all answers"] --> w
    w --> f["the viewer's file"] --> v["the viewer: draws,<br/>works nothing out"]
    c["a developer changes<br/>the BIM model"] --> t{"is each field on the<br/>writer's list?"}
    t -- yes --> ok["green"]
    t -- no --> r["red: put it in the contract,<br/>or write why not, and<br/>tell the product owner"]
```

Principles 1, 2 and 4. Nothing in `bim/bimmodel/`, `bim/joblist/` or `bim/draft/` imports it.

## What turns red

| A change | Test |
|---|---|
| a field of a storey, room, wall, opening, lone door or hole comes or goes | `bim/viewer/fields.py` lists each: where it goes in the file, or "left out, because". One that is not listed is red, and the message says whom to tell |
| the BIM model takes a new kind of thing | red, with the same message |

**What no test sees:** a field that keeps its name and changes its meaning.

**Built so far:** the list of fields. The writer itself comes next.

**Code:** `bim/viewer/fields.py`. **Tests:** `tests/test_viewer_fields.py`.

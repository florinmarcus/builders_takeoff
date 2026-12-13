# 0063. Model calls are small, stateless and parallel

Date: 2026-12-13. Status: **proposed** (Florin, 13 Dec: software with a few narrow model layers, not an AI project).
Parking lot P144. Point 1 for retries and the patch call: replaced by
[ADR 0064](0064-model-calls-are-typed-functions.md) (a fix resumes the task's own session). Flow: [model calls](../architecture/design/model-calls.md).

## Context

The two slowest calls on tech golden L3 were one big answer each: key set 98 s (140,000 characters of prompt, every
entry in one answer), house frame 84 s (every outline, face and roof part in one answer). A call's time follows the
length of its answer.

## Decision

1. Every model call is a headless `claude -p` with `--no-session-persistence`: its own process, never a reused
   session.
2. No repetitive work inside one call. A call answers one narrow part; plain code repeats, joins, dedupes and checks.
3. Calls of one process start together (threads). The call limit is `extract/slots.py`: `BT_CALL_SLOTS` slots
   shared by every process of a run (an OS file lock), a wait of 30, 60, 120, 240 s on a rate limit or overload.
4. The answer cache is `extract.llm.cached`: opt-in by a `--cache DIR` flag, never an environment variable, and
   never between a rung's two drafts (ADR 0036: they measure the model's own noise). Prompts are built in a fixed
   order, so the same scan gives the same prompts (L3 record and replay).
5. A split is a new prompt version (`keyset.v2.md`, `house.v15.md`); the old versions stay.

**Key set**

```mermaid
flowchart LR
    subgraph before["before: keyset.v1"]
        b1["1 call: every page + whole dictionary<br/>140,000 chars, 98 s"] --> b2["code: check, freeze"]
    end
    subgraph after["after: keyset.v2"]
        a0["buildings call<br/>(at the same time)"] --> m
        a1["4 calls by NRM group<br/>0-1 | 2.1-2.6 | 2.7-4 | rest<br/>every page, its groups' dictionary"] --> m["code: merge_split,<br/>typewords, drop_general_twins,<br/>check, freeze"]
        a2["rows calls | specs calls"] --> m
    end
    before ~~~ after
```

**House frame**

```mermaid
flowchart LR
    subgraph before["before: house.v14"]
        f0["1 frame call<br/>outlines, girth, height,<br/>faces, roof parts: 84 s"] --> e0["3 entry calls"]
    end
    subgraph after["after: house.v15"]
        p["plan call<br/>outlines, girth, height"] --> j["code: join_frames<br/>FR and assumption ids<br/>numbered on, refs rewritten"]
        f["faces call"] --> j
        r["roof call"] --> j
        j --> e1["4 entry calls<br/>sub | env | int | svc"]
    end
    before ~~~ after
```

## Consequences

- Quality is tested before speed: L3 live twice, and test 1 and test 2 on the 6 work jobs, against the current key
  sets (experiment E90).
- One page per key set call was tried and dropped (E90): a page alone often lacks the type another page prints.
- More calls, more input tokens: cost is not a criterion (Florin).

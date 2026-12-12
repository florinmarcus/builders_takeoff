# How the dictionary is built, bottom-up

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Read with: [model.md](model.md), [levels.md](levels.md).

```mermaid
flowchart LR
    w8[("8 work jobs<br/>firm take-offs + ours<br/>every line")] --> u["union of lines<br/>(laptop)"]
    b4[("second firm<br/>4 jobs")] --> u2["second pass"]
    u --> p["Claude proposes merges<br/>by meaning: NRM code ><br/>element > type > layer"]
    p --> c{"code checks each merge<br/>same NRM element and unit<br/>no firm word in 'what'"}
    c --> d[("dictionary.v2.json<br/>our own words<br/>NRM section numbers only<br/>+ usual lists per use")]
    d --> u2 --> p
    d --> h{"holdout coverage<br/>once, bar set before,<br/>no tuning"}
    d --> k["first key sets:<br/>no two types of one<br/>schedule on one node"]
```

1. Take the union of every line of the 8 work jobs (F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013): the
   firm's take-offs and ours. Then the second firm's 4 jobs (B-001 to B-004, ADR 0051).
2. Dedupe by meaning into nodes, in this order: NRM code > element > type > layer. Claude proposes merges; code
   checks them: same element and unit. The union has no schedules, so "never two types that one schedule keeps
   apart" is checked later, against the first key sets (a schedule's types on one node fail), not at build time.
3. Write each node in our own words with NRM section numbers only. No firm text and no firm names in git
   (AGENTS rule 1, ADR 0034, ADR 0051). NRM is copyright, so section numbers only (rule 2). The union, the
   proposals and the merge log stay on the laptop.
4. **Text-leak check** (code): no word of a node's `what` may appear in the firm lines unless it is on a
   common-word list (building words such as wall, door, floor). A product or firm word fails the build.
5. **Usual lists** (changed 12 Dec after the deep dive, C3): per building use (dwelling, flats, commercial), a fixed
   list of nodes such a job always has (sockets, switches, WCs, floor finishes ...), taken from the union: a node
   the firm lines carry on every job of that use. The key set may add a usual node only as a `question` with type
   source `usual for <use>`, never with a quantity ([stages/2-keyset.md](stages/2-keyset.md)).

## Overfit guards

- Check dictionary coverage **once** on the holdout (F-003, F-006, F-010): coverage only (share of firm lines on a
  node), no tuning on it, no change made because of it. The bar is written in the
  [rules register](../rules-register.md) **before** the check runs; the result goes to Florin, with no change.
- The second firm is the second check.

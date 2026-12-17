# 0097. Every number has a basis; levels before areas; NRM is a mapping layer

Date: 2026-12-17. Status: **accepted** (Florin, 17 Dec 2026, to the manager: "I approve everything", after reading the
summary; brief W1.161 part B). Florin, 17 Dec: "yes, brief it into the design", relayed by the manager, W1.165. Design: [bim-model.md, part B additions](../architecture/design/bim-model.md#part-b-additions-designed-not-built),
[bim.md](../architecture/design/bim.md), [ARCHITECTURE.md](../architecture/ARCHITECTURE.md).

This shows the choice: the BIM model and its quantities know no standard; NRM is mapped on at the last step.

```mermaid
flowchart LR
    bim[("BIM model<br/>every number + basis")] --> qty["quantities<br/>no standard"] --> nrm["NRM mapping<br/>(NRM 2 later: a new map)"] --> draft["draft"]
```

## Context

An independent review of another take-off product's screens showed what an estimator needs to trust a number: how
it was found, and which numbers rest on guesses. Wall areas need heights; a default height would be an invented
quantity (AGENTS.md rule 4). A BIM model built around one measuring standard would need a rebuild for another.

## Decision

1. **Every number carries a basis**, per attribute, from a fixed list: dimensioned (printed), scaled, calculated,
   schedule, inferred, assumed, missing. An assumed or missing number is refused by the gate unless it carries a
   question id. Totals say how much rests on assumed numbers.
2. **Levels before areas.** Storey levels, eaves and ridge are elements, read by code from level marks, checked by
   the gate (they rise; the same level agrees across drawings). No height read: one question per storey, never a
   default; a wall quantity is a length until then.
3. **Grouped questions:** one per cause and storey, listing the element ids.
4. **NRM is a mapping layer** between quantities and the draft: one rule id per line, cited by section number. The
   BIM model and the quantity code stay free of any standard.

## Options and cost

| Option | Cost | Why not, or why |
|---|---|---|
| One basis per element | less data | an element mixes printed and scaled numbers; the estimator cannot tell which |
| Default storey height | none | an invented quantity (rule 4) |
| NRM rules inside the quantity code | none now | a second standard means a rebuild |
| **Chosen: basis per number, levels first, NRM mapping** | a `Value` type and a level reader in part B; a mapping table | every number traceable; NRM 2 is a new map, not a rebuild |

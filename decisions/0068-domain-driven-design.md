# 0068. Domain-driven design: contexts, one glossary, each rule with its aggregate

Date: 2026-12-14. Status: **proposed** (Florin accepts). Florin, 14 Dec: "I want a domain driven design", kept
small, not a cathedral; he reviews the page before any code moves. Page: [domain model](../architecture/design/domain-model.md).
Builds on [ADR 0067](0067-code-guidelines-and-early-validation.md) (layers, one validator per state) and
[ADR 0064](0064-model-calls-are-typed-functions.md) (typed model tasks).

## Context

The route has clear stages (dictionary, key set, house, draft, judge) and contracts per stage, but the code does not
follow them. Rules sit with the wrong owner: the lost-group rule judges the house from inside the draft
(`extract/keyed.py:groups_missing`); the key set reads houses (`keyset.conflicts`); hash functions and storey lists
are copied. Big modules span contexts (`house8.py`, `keyset.py`, `keyed.py`, `nodes.py`). Words carry two meanings:
"rung" is a type-source step and an experiment; "outcome", "key", "check", "group", "source", "draft" likewise.

## Decision

```mermaid
flowchart LR
    dr["Drawings"] --> ks["Job scope<br/>(key set)"] --> me["Measurement<br/>(house)"] --> to["Take-off<br/>(draft)"] --> ev["Evaluation"]
    dic[("NRM dictionary<br/>shared kernel")] -.-> ks & me & to & ev
    to -. "not built" .-> rf["Review file"]
    mt{{"Model tasks:<br/>anti-corruption layer"}} -.-> dr & ks & me & to & ev
```

1. **Seven contexts and one layer:** Drawings, NRM dictionary (shared kernel), Job scope (key set), Measurement
   (house), Take-off (draft), Review file, Evaluation; Model tasks is the anti-corruption layer between the model and
   them, not a context.
2. **One glossary.** New and changed code uses the glossary's one name per term; a word with two meanings gets two
   names (for example `type_source` and `rung`).
3. **One aggregate root per context, one validator,** a list of named rules (ADR 0067). A rule lives with the
   aggregate whose state it judges. Downstream trusts it or calls that validator.
4. **Migrate one context per step**, each step same output before and after (full suite, tech golden, byte-equal
   replay), no score change. First: the Measurement validator, with the lost-group rule moved into it. Then the
   draft trusts the house.
5. **No big bang.** Steps after 2 run only when that code is next changed. Stored file fields keep their names.

## Options considered

1. **Code guidelines only (ADR 0067), no contexts.** Rejected: it says who owns a state, but not where the borders
   are, so rules keep drifting across stages.
2. **Full rewrite into new packages now.** Rejected: weeks of churn, risk in every stage, no score gain.
3. **This decision:** a map, a glossary and an ordered migration, one context a step.

## Consequences

- Reviews can point at the page: a rule in the wrong context, or a name off the glossary, is "fix first" in new code.
- The lost-group rule and the assumption chain move to the house; the draft stops re-judging it.
- Two copies of hash and storey functions become one per owner; the public API (ADR 0062) output does not change.
- Open questions for Florin are on the page (draft to review file; house refusal; package names; older routes).

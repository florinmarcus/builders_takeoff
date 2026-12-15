# Deep dive 1: findings and where each was fixed

> Where am I: [map](../../README.md) → [method](../method.md) → [dictionary contract](README.md) → **this page**.

Part of the [data dictionary contract](README.md) (W1.34, ADR 0057). Deep dive 2's table is at the end of the README.

## Deep dive 1, 12 Dec 2026 (`~/bt-ideal/handover/deep-dive-design.md`, laptop): every finding, accepted by Florin

| Finding | What changed | File | Done |
|---|---|---|---|
| C1 inventory inputs | reads `transcripts/` + `specs.json` | [stages/1-scan.md](stages/1-scan.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| C2 type rule | type-source ladder, label checked on the page; decision 2 changed | [levels.md](levels.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| C3 90% bar | usual entries as questions; two shares; fix = one change on all 8 jobs; 90% a guess; decision 14 changed | [build.md](build.md), [stages/2-keyset.md](stages/2-keyset.md), [stages/6-score.md](stages/6-score.md), [rules register](../rules-register.md) | fixed |
| C4 judge candidates | all dictionary nodes of the group, once per job; code checks our inventory | [stages/5-judge.md](stages/5-judge.md), [stages/6-score.md](stages/6-score.md), [migration.md](migration.md) | fixed |
| M1 outcome in a frozen file | inventory: listed / question / not_on_job; house: measured / question; `query` joins | [life.md](life.md), [model.md](model.md), [query.md](query.md), [freeze.md](freeze.md) | fixed |
| M2 rebuild loop | change log a named input; version + 1 with its hash; one rebuild per run | [freeze.md](freeze.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| M3 schedules | kinds enum; later revision wins; tags normalised; plan tags counted by the house; house count off = question | [stages/2-keyset.md](stages/2-keyset.md), [stages/3-house.md](stages/3-house.md), [levels.md](levels.md) | fixed |
| M4 one node per firm line | a firm line may carry a set of nodes; code joins them | [model.md](model.md), [stages/5-judge.md](stages/5-judge.md) | fixed |
| M5 building and storey | building aliases; storey = plan sheet, level as a note; `site` building | [levels.md](levels.md), [model.md](model.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| M6 room level | `measured_at`, `line_at` per node; room id rule; storey `roof`; doors room optional | [levels.md](levels.md), [model.md](model.md), [stages/3-house.md](stages/3-house.md) | fixed (Q1 still open) |
| M7 `other` entries | allowed, `question` or listed `item`; flags option, provisional; item lines | [model.md](model.md), [stages/4-draft.md](stages/4-draft.md), [levels.md](levels.md) | fixed |
| m1 single type code | `type_codes[]`; `used_by` links rows | [model.md](model.md) | fixed |
| m2 merge check cannot run | moved to the first inventories | [build.md](build.md) | fixed |
| m3 holdout bar | written before the check; result to Florin, no change | [build.md](build.md), [open-questions.md](open-questions.md) (value: Q11) | fixed |
| m4 firm text | inventory and change log are firm files; text-leak check on `what` | [freeze.md](freeze.md), [build.md](build.md), [stages/2-keyset.md](stages/2-keyset.md) | fixed |
| m5 draft split owner | `line_at` | [stages/4-draft.md](stages/4-draft.md) | fixed |
| m6 flow map row | checked: a file row beats a folder row (`gates.docs_for`) | [migration.md](migration.md) | fixed (no change needed) |
| m7 no self-check | this table | README | fixed |

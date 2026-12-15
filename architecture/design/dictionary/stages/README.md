# Stage flow (all stages)

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → **stage flow**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026; no code yet.
Each stage has its own file here: [1-scan](1-scan.md), [2-keyset](2-keyset.md), [3-house](3-house.md),
[4-draft](4-draft.md), [5-judge](5-judge.md), [6-score](6-score.md).

```mermaid
flowchart TD
    pdf[("drawings, PDF")] --> scan["1 scan<br/>transcribe + spec digest<br/>(unchanged)"] --> st[("transcripts/ + specs.json")]
    st --> rows["code: schedule rows"] --> ks
    st --> ks["2 job inventory<br/>Claude reads the scan outputs ONLY<br/>lists WHAT the job has, node by node<br/>types by the ladder, or to confirm"]
    dic[("dictionary.v2.json")] --> ks
    ks --> kc{"code checks<br/>node, ladder label on page<br/>take-off schedule rows used<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- unknown --> q[("questions")]
    kc -- pass --> frz[("keyset.json, FROZEN<br/>listed / question / not_on_job")]
    firm[("firm lines, evals only")] --> pl["firm lines placed once per job<br/>(5-judge.md)"]
    frz --> sc{"short circuit (evals only)<br/>placed firm lines on listed entries<br/>at least 90%? usual apart"}
    pl --> sc
    sc -- no --> fix["stop: fix the list<br/>one change, all 8 jobs"]
    sc -- "yes, or no firm take-off" --> house
    frz --> house["3 house<br/>measures ONLY the listed entries<br/>own results: measured / question"]
    house --> draft["4 draft<br/>code: one line per entry at line_at<br/>Claude: words and questions only"]
    draft --> judge["5 judge"] --> score[("6 score<br/>ledger")]
    house -. "a node not in the list" .-> cl[("change log")]
    draft -. "a node not in the list" .-> cl
    cl -. "named input, one rebuild per run" .-> ks
```

What each stage reads and writes:

| Stage | Reads | Writes |
|---|---|---|
| 1 scan | the job's documents | one text per drawing page; `specs.json` |
| 2 job inventory | the dictionary; `transcripts/`, `specs.json`, code's schedule rows; the change log on a rebuild | `keyset.json`: version, hashes, buildings with aliases, entries (node, type codes, type source, buildings, storeys, rooms, expected count, outcome, flags), schedule rows, questions; then frozen |
| 3 house | every listed entry (type confirmed or to confirm) | its own results (`measured` or `question`) and quantities per entry at `measured_at`, each with sources; anything outside the list to the change log |
| 4 draft | every entry, its house result and quantities | one code line per measured entry at `line_at`; one item line per `other` entry; Claude adds words and questions only |
| 5 judge | firm lines and the dictionary (placement, once per job); the inventory only to check where a placed line fell | placements (laptop), groups, verdicts |
| 6 score | the placements and the inventory (short circuit); judge verdicts | `short-circuit.json`, ledger rows |

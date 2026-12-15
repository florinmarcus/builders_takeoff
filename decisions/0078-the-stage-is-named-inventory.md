# 0078. The stage between Scan and House is named Inventory

Date: 2026-12-15. Status: **accepted** (Florin, 15 Dec). Item W1.56. Builds on ADR 0068 (one glossary) and ADR 0057
(the stage itself). NRM 1 sections: none (naming).

## Context

- The stage that lists what a job has before anything is measured was called the "key set" (ADR 0055, 0057). Florin
  (15 Dec): "key set" is not a domain word. An estimator does not say it.

## Decision

```mermaid
flowchart LR
    s["Scan<br/>page by page:<br/>what each page shows"] --> i["Inventory<br/>all pages, per building:<br/>every item of work shown"] --> h["House<br/>how much of each item"] --> d["Draft"] --> r["Review file"]
```

1. The stage is the **Inventory**: across all pages, per building, every item of work the drawings show (dictionary
   item, building, storey, unit, where shown, type known or to confirm), before anything is measured.
2. Test 1 checks the inventory is complete against the drawings. The house measures only what the inventory lists.
3. Every current doc, diagram, glossary, report and reply says Inventory. The glossary row: "Inventory (code: keyset,
   keyset.json, extract.keyset, --keyset)".
4. Step 1 (W1.56): docs, diagrams and the `where.py` topic only. "Key set" stays the code name (modules, files, flags,
   types, prompts) until step 2 (parking lot P182: the code rename, with readers that still take old run folders).
5. Old records keep their words: experiment logs, ADRs, the work plan and parking rows written before 15 Dec. They are
   never rewritten for this.

## Consequences

- Docs and code use two names until P182 lands; the glossary row maps one to the other.
- Doc file names `2-keyset.md` and `2-keyset-schema.md` stay: the flow map, `where.py` topics and many links name
  them. They move with the code in P182.

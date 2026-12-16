# Parts: one row per part, between inventory and house (design, W1.140)

> Where am I: [map](../README.md) → [method](method.md) → **this page**. Decision:
> [ADR 0090](../../decisions/0090-parts-stage-in-sqlite.md) (proposed). Status: **design only, not built**. The
> proof test (section 5) runs before any build; fail = stop.

Florin, 16 Dec: "too much of a jump between the state of inventory and house". Today an entry goes straight to one
lump quantity. This page puts a state in between: the entry's **parts**, each a row, each with its own source.

## 1. The route, before and after

```mermaid
flowchart LR
    subgraph today["today"]
        k1[("keyset.json<br/>entry: node, unit")] --> h1["house call<br/>one expr, flat refs,<br/>basis paragraph"] --> j1[("house.json")]
    end
    subgraph proposed["proposed (ADR 0090)"]
        k2[("keyset.json<br/>FROZEN, read only")] --> load["code: load<br/>entry, source"]
        load --> db[("parts.sqlite<br/>one file per job run")]
        db --> pl["PARTS: model lists parts<br/>no numbers"] --> db
        db --> ms["MEASURE: one row per part<br/>code (geometry) or model"] --> db
        db --> v{"validate_parts<br/>DB constraints + named queries"}
        v -- "passes" --> ex["code: export"] --> j2[("house.json<br/>house-results.v1, unchanged")] --> draft["draft, API v1.0.0<br/>(unchanged)"]
        v -- "fails" --> ref[("run refused<br/>problems in the DB,<br/>no house.json")]
    end
```

Not moved now: scan, inventory, frame, draft, judge, review file, evals stay JSON/CSV. `validate_house` still runs
on the exported `house.json`.

## 2. State shape: `parts.sqlite` (schema `parts.v1`)

Database diagram: every table, its keys (PK, FK), the checks, and the links to the old JSON states (the
inventory entry in, the house quantity out). Picture for the phone (PK, FK, UK marked): [parts-er.png](../img/parts-er.png); source
`architecture/img/parts-er.mmd` (the same text as below).

Cardinality: an entry has 1..* parts; a part has exactly one of a measure or a question (0..1 each, the triggers
and `every_part_has_a_measure_or_question` make it one); a measure cites 1..* sources and a source is cited by
many measures (`measure_source`). An entry whose parts the model cannot list gets one part of kind `unknown`,
anchored on the entry's page, with a question: so every question hangs on a part.

```mermaid
erDiagram
    KEYSET_JSON_ENTRY ||--|| entry : "copied, read only (hash checked)"
    SCAN_AND_FRAME_JSON ||--|{ source : "copied, read only"
    run ||--|{ entry : "holds"
    run ||--|{ source : "holds"
    run ||--o{ problem : "refused by"
    entry ||--|{ part : "1..* parts"
    part_kind ||--o{ part : "kind of"
    source ||--o{ part : "anchor (never a frame id)"
    source |o--o{ part : "size source"
    part ||--o| measure : "measure, or"
    part ||--o| question : "question (exactly one)"
    measure ||--|{ measure_source : "1..* sources"
    source ||--o{ measure_source : "cited by"
    entry ||--|{ HOUSE_JSON_QUANTITY : "exported: 1 per level"
    measure }|--|| HOUSE_JSON_QUANTITY : "summed into"

    KEYSET_JSON_ENTRY {
        string id "e50"
        string node
        string type
        string building
        string storey
        string unit
        string page
    }
    SCAN_AND_FRAME_JSON {
        string page_ref "P349:d12"
        string schedule_row "P330:s2/r28"
        string frame_face "FR31"
    }
    run {
        string id PK
        string job "NOT NULL"
        string keyset_hash "NOT NULL"
        string schema "CHECK parts.v1"
        string status "CHECK ok or refused"
        string dictionary_hash "NOT NULL"
        string prompts "NOT NULL, prompt versions"
        string made_at "NOT NULL"
    }
    entry {
        string id PK "e50"
        string run_id FK
        string node "NOT NULL"
        string type "CHECK confirmed or to_confirm"
        string building "NOT NULL"
        string storey "CHECK storey enum"
        string unit "CHECK unit enum"
        string page_ref "NOT NULL"
    }
    source {
        string id PK "P349:d12"
        string run_id FK
        string kind "CHECK page, row, wall_run, room, frame, assumption"
        string page_ref "NOT NULL, the sheet it is on"
    }
    part_kind {
        string node PK
        string code PK "valley, apron, unknown ..."
        string meaning "NOT NULL, our words"
    }
    part {
        string id PK "e50.p1"
        string entry_id FK,UK "NOT NULL; UK with kind, anchor"
        string node FK "= entry.node (trigger)"
        string kind FK,UK "NOT NULL"
        string anchor FK,UK "NOT NULL"
        int count "CHECK > 0, NULL = asked"
        string size_source FK "NULL = asked"
        string storey
        string room
    }
    measure {
        string part_id PK,FK "part.id"
        real value "CHECK >= 0"
        string unit "= entry.unit (trigger)"
        string term "computes to value"
        string by "CHECK model or code"
    }
    measure_source {
        string part_id PK,FK "measure.part_id"
        string source_id PK,FK "source.id"
    }
    question {
        string id PK
        string part_id FK,UK "NOT NULL"
        string kind "NOT NULL"
        string text "CHECK not empty"
        string by "CHECK model or code"
    }
    problem {
        string id PK
        string run_id FK
        string rule "NOT NULL"
        string row_id "NOT NULL, entry or part id"
        string detail "NOT NULL"
    }
    HOUSE_JSON_QUANTITY {
        string id "e50.q1"
        string entry
        string node
        string unit
        real value "sum of the parts' measures"
        string level "building, storey, room, layer"
        string expr "parts' terms joined"
        string refs "union of parts' sources"
        string basis "written by code"
    }
```

| Table | Key | One row is | Written by |
|---|---|---|---|
| `run` | `id` | this run: job, keyset output hash, dictionary hash, prompt versions, schema `parts.v1`, status | code |
| `entry` | `id` (e50) | one inventory entry, copied from the frozen `keyset.json` | code (load) |
| `source` | `id` (P349:d12, P330:s2/r28, WR-P333/r4, FR31) | a thing a number can cite: page ref, schedule row, wall run, room size, frame face, assumption | code (load; frame and assumptions from the run) |
| `part_kind` | (`node`, `code`) | one kind of part a node may have (`valley`, `step`, `apron`, `upstand`, `junction` for flashing; `unknown` for every node), our words | code (from a kinds file, reviewed; never NRM text) |
| `part` | `id` (e50.p1) | one part of an entry: kind, anchor, count or ?, size source | model (PARTS), checked by code |
| `measure` | `part_id` | the one measure of a part: value, unit, term, who measured | code or model (MEASURE) |
| `measure_source` | (`part_id`, `source_id`) | one source of one measure | with `measure` |
| `question` | `id` | the question of one part (rule 4); at most one per part | model or code |
| `problem` | `id` | one failed rule: rule name, entry or part id | code (validator) |

The checks the database itself enforces (sketch; the build writes the exact DDL):

```sql
PRAGMA foreign_keys = ON;                       -- set on every connection by the store
CREATE TABLE entry (
  id TEXT PRIMARY KEY, node TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('confirmed','to_confirm')),
  page_ref TEXT NOT NULL, building TEXT NOT NULL,
  storey TEXT NOT NULL CHECK (storey IN ('lg','gf','ff','sf','tf','4f','roof','all')),
  unit TEXT NOT NULL CHECK (unit IN ('m','m2','m3','nr','kg','t','week','item')));
CREATE TABLE part (
  id TEXT PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES entry(id),
  node TEXT NOT NULL, kind TEXT NOT NULL, FOREIGN KEY (node, kind) REFERENCES part_kind(node, code),
  anchor TEXT NOT NULL REFERENCES source(id),           -- where on the drawings; never a frame id
  count INTEGER CHECK (count > 0),                      -- NULL = not known: needs a question
  size_source TEXT REFERENCES source(id),               -- NULL = no size on the drawings: needs a question
  storey TEXT, room TEXT,
  UNIQUE (entry_id, kind, anchor));                     -- the key two runs are compared on
CREATE TABLE measure (
  part_id TEXT PRIMARY KEY REFERENCES part(id),         -- one measure per part, at most
  value REAL NOT NULL CHECK (value >= 0), unit TEXT NOT NULL,
  term TEXT NOT NULL,                                   -- e.g. '4*0.812': code evaluates it, must equal value
  by TEXT NOT NULL CHECK (by IN ('model','code')));
CREATE TABLE measure_source (
  part_id TEXT NOT NULL REFERENCES measure(part_id), source_id TEXT NOT NULL REFERENCES source(id),
  PRIMARY KEY (part_id, source_id));
CREATE TABLE question (
  id TEXT PRIMARY KEY, part_id TEXT NOT NULL UNIQUE REFERENCES part(id),
  kind TEXT NOT NULL, text TEXT NOT NULL CHECK (length(text) > 0), by TEXT NOT NULL CHECK (by IN ('model','code')));
-- triggers (ABORT): measure.unit = its entry's unit; part.node = its entry's node; no measure on a part that has
-- a question, no question on a measured part.
```

A bad row fails at insert: the model's answer goes back in a fix turn (at most 2, as today), naming the row and rule.

### e50 as rows (F-012; ids and numbers only)

`entry`: `e50 | roof_cover.flashing_m | confirmed | B1 | all | m`.

Run 1, as it would have been stored (parts read off its `expr`):

| part | kind | count | term | value | by | sources |
|---|---|---|---|---|---|---|
| e50.p1 | valley | 4 | 4*0.812 | 3.25 | model | ? |
| e50.p2 | step | 4 | 4*((0.837+1.045)/0.80978)/0.77715 | 11.96 | model | ? |
| e50.p3 | junction | 1 | {FR31} | 18.44 | code | FR31 |
| e50.p4 | apron | 2 | 2*(4.423+12.521) | 33.89 | model | ? |
| e50.p5 | upstand | 3 | 3*2*(1.100+2.400) | 21.00 | model | ? |

Sources `?`: run 1 stored one flat list of 14 refs, so which ref belongs to which part is lost. That is the gap:
in `parts.v1` a part with no own source is refused.

Run 2: upstand 21.00, step 10.29, apron (dormer fronts) 2.00, apron 18.44 (frame `FR27`, the same face run 1 called
`FR31`), valley 3.26, and a part `valley` on the main roof with a question (drawn, no length). Total 55.0 against 88.5; answer 98.

## 3. Who writes, what code checks, when a run is refused

```mermaid
sequenceDiagram
    participant C as code
    participant DB as parts.sqlite
    participant M as model
    C->>DB: load entry (frozen keyset, hash), source (scan, frame)
    loop each entry group (sub, env, int, svc)
        M->>C: list_parts: kind, anchor, count or ?, size source (no numbers)
        C->>DB: insert part rows (FK, CHECK; a bad row: fix turn, at most 2)
    end
    C->>DB: measure parts code has geometry for (ADR 0089: rooms, openings, frame)
    M->>C: measure_part for the rest: term, sources
    C->>DB: insert measure, measure_source (term evaluated = value)
    C->>DB: validate_parts (named queries)
    alt no problem
        C->>C: export house.json, then validate_house
    else any problem
        C->>DB: problem rows, run.status = refused (no house.json, exit 2)
    end
```

| Rule (named query in `validate_parts`) | Fails when |
|---|---|
| `every_entry_has_a_part` | a listed entry (not `other`) has no part (an unlistable entry: one `unknown` part with a question) |
| `every_part_has_a_measure_or_question` | a part has neither (and the triggers stop it having both) |
| `count_matches_the_term` | a part with a count whose term does not multiply by that count (code reads the term) |
| `count_matches_the_schedule` | a part anchored on schedule rows whose count differs from the rows (a question, as today) |
| `every_measure_has_its_own_source` | a measure with no `measure_source` row |
| `size_source_cited` | a measure whose sources leave out its part's `size_source` |
| `term_computes` | the term does not evaluate to the value (1e-6) |
| `no_frame_id_as_anchor` | an anchor is a frame face (frame ids change per run: FR31 vs FR27) |

Refused = any row in `problem`. The run keeps its database (for the deep dive) and writes no `house.json`, as
`house.failed.json` works today.

## 4. Run 1 vs run 2, and the estimator's view

Two runs, one query: attach run 2 and join on the part key.

```sql
ATTACH 'r2/parts.sqlite' AS r2;
SELECT coalesce(a.entry_id, b.entry_id) AS entry, coalesce(a.kind, b.kind) AS kind,
       coalesce(a.anchor, b.anchor) AS anchor, a.count AS count_1, b.count AS count_2,
       ma.value AS value_1, mb.value AS value_2
FROM part a FULL JOIN r2.part b ON a.entry_id = b.entry_id AND a.kind = b.kind AND a.anchor = b.anchor
LEFT JOIN measure ma ON ma.part_id = a.id LEFT JOIN r2.measure mb ON mb.part_id = b.id
WHERE a.id IS NULL OR b.id IS NULL OR a.count IS NOT b.count OR abs(ma.value - mb.value) > 0.01 * mb.value;
```

(SQLite 3.39 or later has `FULL JOIN`.) For e50 this lists the run-1-only apron, the run-2-only dormer apron, the
18.44 m face under two kinds, and and the step parts measured 11.96 vs 10.29: before anyone reads a total.

The estimator reads the same rows: the `basis` in `house.json` is written by code from them ("5 parts: valley 4 x
0.812 m, <its page>; ..."), so the review file shows each part with its page, unchanged. A part row per review line
is a later step (review file context, ADR 0070), not this one.

## 5. The proof test (set before any build)

Ten noisy F-012 items from `runs-w1135` (movers and CODE-MEASURE), each with an expected-v2 answer:

| # | Entry | Node | Firm line(s) |
|---|---|---|---|
| 1 | e50 | roof_cover.flashing_m | R60 |
| 2 | e176 | drain.channel_m (slot drain) | R114 (expected-v2 X14) |
| 3 | e99 | wall_finish.plasterboard_finish | R67 R71 R72 |
| 4 | e284 | floor_finish.timber_skirting_m | R110 |
| 5 | e404 | wall_finish.plasterboard_extra_over (MR walls) | R68 |
| 6 | e109 | ceiling.plasterboard_board | R74 R78 R79 |
| 7 | e268 | wall_finish.paint_paint | R100 |
| 8 | e269 | ceiling.paint_paint | R101 |
| 9 | e401 | san_anc.shower_screen_nr | R105 |
| 10 | e89 | int_wall.stud_partition_insulation | R73 |

Steps: a script outside the repo (bt-cloud), the W1.135 frozen inventory and scan, a draft `parts.v1` prompt and
the part kinds for these 10 nodes, written first.

1. **Lists:** the model lists the parts of each item twice (no numbers). Same list = the same set of (kind, anchor,
   count). **Pass: the same list on >= 9 of 10.**
2. **Measures:** each part measured (code where it has geometry, else the model), twice. **Pass: >= 6 of 10 within
   10% of expected-v2 in both runs, and noise (band differs run 1 vs run 2) on <= 1 of 10.**

Today, for reference: band noise on 8 of 22 F-012 finish lines (CODE-MEASURE), e50 at 88.5 / 55.0 against 98.
**Fail on either step = stop**: no build; the ADR goes back to Florin with the result. Pass = build, then a rung
(ADR 0033, 0036). Thresholds: [rules register](rules-register.md), "Parts proof test".

## 6. The five questions (code guidelines) and the domain model

1. **Layer.** Stage: `extract/parts/` (list, measure, export). Model tasks: `list_parts`, `measure_part` (typed,
   ADR 0064). Domain: part kinds and the rules as pure functions. Edge: `extract/parts/store.py`, the only module
   that opens SQLite.
2. **State and validator.** `parts.sqlite` (`run.schema = parts.v1`), owned by the parts stage; its validator
   `validate_parts` = the DB constraints first, then the named queries above. The exported `house.json` keeps its
   owner's validator (`validate_house`).
3. **Rules.** The table in section 3; each with a test of known answer, first run at insert (constraints) or at the
   end of the stage (queries).
4. **Names.** `part`, `part kind`, `anchor`, `measure`, `term`, `parts store`: domain words, new glossary rows.
   No version in a module name (`parts/`, not `house9`).
5. **One job each.** Store (SQLite I/O), list (model task), measure (code or task), validate (rules), export
   (house.json). `house8.py` gives up the measuring of an entry as a lump; it does not gain a job.

**Domain model.** Picture: [parts-domain.png](../img/parts-domain.png); source `architecture/img/parts-domain.mmd`.

```mermaid
classDiagram
    direction LR
    class Inventory {
        <<aggregate root: Job scope>>
        keyset.json, frozen, hash
        verify()
    }
    class Entry {
        <<entity>>
        id, node, unit
        building, storey, type
    }
    class PartList {
        <<aggregate root: Measurement, NEW>>
        one entry's parts
        inv: 1..* parts per entry
        inv: a part has one measure XOR one question
        inv: a measure cites 1..* sources, its size source in
        inv: term computes to value, unit = entry unit
        inv: anchor is a page ref, never a frame id
        inv: entry + kind + anchor unique
        validate_parts()
    }
    class Part {
        <<entity>>
        kind, anchor
        count or asked
        size_source
    }
    class Measure {
        <<value>>
        value, unit, term
        sources, by model or code
    }
    class Question {
        <<value>>
        kind, text, by
    }
    class House {
        <<view: Measurement>>
        house.json, exported
        validate_house()
    }
    class Quantity {
        <<value>>
        entry, level
        expr, refs, basis
    }
    class PartsStore {
        <<repository>>
        parts.sqlite, one per job run
    }
    class Draft {
        <<aggregate root: Take-off>>
        draft.json, takeoff.csv
    }
    Inventory "1" *-- "1..*" Entry
    PartList "1" --> "1" Entry : parts of
    PartList "1" *-- "1..*" Part
    Part "1" *-- "0..1" Measure
    Part "1" *-- "0..1" Question
    House "1" *-- "1..*" Quantity
    PartList ..> House : exported to
    PartsStore ..> PartList : stores
    House ..> Draft : published API v1.0.0
```

Parts sit in the **Measurement** context (4): a new aggregate `PartList` (one entry's parts and
their measures), upstream of the `House`, which becomes a view built from it. Inventory stays the upstream
supplier (frozen, hash checked). The public API stays Measurement's published language, unchanged.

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

**Normal forms** (Florin, 16 Dec; [code guidelines](code-guidelines.md) section 6): every table is at least in
**second normal form** (first normal form: one value per cell, no lists, no packed ids, every number its own row
with its own source; and every non-key column depends on the whole key). **Third normal form** is the default (no
non-key column depends on another non-key column); the one exception is named in "Named exceptions" below. Packed refs (`P349:d12`, `P330:s2/r28`) live
only in the old JSON; code splits them on load and joins them again only when it writes the old `house.json`.

Database diagram: every table, every column with its type, PK, FK and UK, the checks, and the links to the old
JSON states (inventory entry and dictionary node in, house quantity out). Picture for the phone:
[parts-er.png](../img/parts-er.png); source `architecture/img/parts-er.mmd` (the same text as below).

Cardinality: an entry has 1..* parts; a part has exactly one of a measure or a question (0..1 each; the triggers
and `every_part_has_a_measure_or_question` make it one); a measure has 1..* factors; each factor has exactly one
source, and a source backs many factors. An entry whose parts the model cannot list gets one part of kind
`unknown`, anchored on the entry's page, with a question: so every question hangs on a part.

```mermaid
erDiagram
    KEYSET_JSON_ENTRY ||--|| entry : "copied, read only (hash checked)"
    DICTIONARY_JSON_NODE ||--|| node : "copied, read only"
    SCAN_AND_FRAME_JSON ||--|{ source : "copied, read only"
    run ||--|{ run_prompt : "prompt versions"
    node ||--o{ entry : "node of"
    node ||--|{ part_kind : "kinds of"
    entry ||--|{ part : "1..* parts"
    part_kind ||--o{ part : "kind of"
    source ||--o{ part : "anchor (never a frame face)"
    source |o--o{ part : "size source"
    source |o--o{ part : "count source"
    part ||--o| measure : "measure, or"
    part ||--o| question : "question (exactly one)"
    measure ||--|{ factor : "1..* factors (product)"
    source ||--o{ factor : "every number its source"
    entry |o--o{ problem : "refused by"
    part |o--o{ problem : "refused by"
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
    DICTIONARY_JSON_NODE {
        string id "roof_cover.flashing_m"
        string group
        string unit
    }
    SCAN_AND_FRAME_JSON {
        string ref "P349:d12, P330:s2/r28, FR31"
    }
    run {
        int id PK "one row: one file per run"
        string job "NOT NULL"
        string keyset_hash "NOT NULL"
        string dictionary_hash "NOT NULL"
        string schema "CHECK parts.v1"
        string status "CHECK ok or refused"
        string made_at "NOT NULL"
    }
    run_prompt {
        string task PK "list_parts, measure_part"
        string prompt "NOT NULL, parts.v1.md"
    }
    node {
        string id PK "dictionary key, never parsed"
        string nrm_group "NOT NULL"
        string unit "CHECK unit enum; the entry's unit"
    }
    entry {
        string id PK "e50"
        string node FK "NOT NULL"
        string type "CHECK confirmed or to_confirm"
        string building "NOT NULL"
        string storey "CHECK storey enum, all = whole"
        string page "NOT NULL, P329"
    }
    source {
        int id PK "surrogate"
        string kind UK "CHECK detail, dim, schedule_row, wall_run, room, frame_face, assumption"
        string page UK "P349; NULL only frame_face, assumption"
        string item UK "NOT NULL: d12, s2, r4, FR31"
        int row UK "schedule row 28; NULL otherwise"
    }
    part_kind {
        int id PK "surrogate"
        string node FK,UK "NOT NULL"
        string code UK "valley, apron, opening, unknown ..."
        string meaning "NOT NULL, our words"
    }
    part {
        int id PK "surrogate"
        string entry_id FK,UK "NOT NULL"
        int kind_id FK,UK "NOT NULL; its node = entry.node (trigger)"
        int anchor_source FK,UK "NOT NULL; page and item in source"
        int sign "CHECK 1 or -1 (opening = -1)"
        int count "CHECK > 0; NULL = asked, no measure; single item = 1"
        int count_source FK "NOT NULL when count is set"
        int size_source FK "NULL = asked"
        string storey "one storey"
        string room "one room, or NULL"
    }
    measure {
        int part_id PK,FK "part.id"
        real value "3NF exception: = sign x count x product of factors"
        string by "CHECK model or code"
    }
    factor {
        int measure_id PK,FK "measure.part_id"
        int pos PK "1, 2, 3 ..."
        string role "CHECK length, width, height, depth, slope, factor"
        real value "CHECK > 0"
        int source_id FK "NOT NULL"
    }
    question {
        int id PK
        int part_id FK,UK "NOT NULL"
        string kind "NOT NULL"
        string text "CHECK not empty"
        string by "CHECK model or code"
    }
    problem {
        int id PK
        string rule "NOT NULL"
        string entry_id FK "one of entry_id, part_id"
        int part_id FK "one of entry_id, part_id"
        string detail "NOT NULL"
    }
    HOUSE_JSON_QUANTITY {
        string id "e50.q1"
        string entry
        real value "sum of the parts' measures"
        string level "building, storey, room, layer"
        string expr "built by code from factors"
        string refs "built by code from sources"
        string basis "written by code"
    }
```

| Table | Key | One row is | Written by |
|---|---|---|---|
| `run` | `id` (one row) | this run: job, keyset output hash, dictionary hash, schema `parts.v1`, status, time | code |
| `run_prompt` | `task` | the prompt file one model task used (a list in a cell before: now one row per task) | code |
| `node` | `id` | one dictionary node: its NRM group and unit, copied (the node id is the dictionary's key, used whole, never parsed); the only home of a unit | code (load) |
| `entry` | `id` (e50) | one inventory entry, copied from the frozen `keyset.json`; no unit column (the load refuses an entry whose unit is not its node's) | code (load) |
| `source` | `id` (surrogate); UK (`kind`, `page`, `item`, `row`) | one thing a number can cite: a detail, a printed dimension, a schedule row, a wall run, a room, a frame face, an assumption; `P330:s2/r28` is page `P330`, item `s2`, row `28` | code (load; frame faces and assumptions from the run) |
| `part_kind` | `id` (surrogate); UK (`node`, `code`) | one kind of part a node may have (`valley`, `step`, `apron`, `upstand`, `junction` for flashing; `opening` for finishes; `unknown` for every node), our words | code (from a kinds file, reviewed; never NRM text) |
| `part` | `id` (surrogate); UK (`entry_id`, `kind_id`, `anchor_source`) | one part of an entry: kind, anchor, sign, count or ? with its source, size source, one storey, one room; no node column (from the entry) | model (PARTS), checked by code |
| `measure` | `part_id` | the one measure of a part: value (code: sign x count x product of the factors), who measured; no unit (from the entry's node) | code or model (MEASURE) |
| `factor` | (`measure_id`, `pos`) | one number of one measure: its role, value and source | code or model (MEASURE) |
| `question` | `id`; UK `part_id` | the question of one part (rule 4) | model or code |
| `problem` | `id` | one failed rule, on one entry or one part | code (validator) |

**A measure is a product.** `value = sign x count x f1 x f2 x ...`: the count is the part's (with its own source,
`count_source`), every other number one `factor` row. A NULL count always means asked: the part has a question
and no measure. A single item stores count 1 with its source (the drawing item it is counted from). A sum is never packed in a
factor: two drawn lengths are two parts (each with its own anchor). A deduction is its own part (kind `opening`,
`sign` -1) with its own count, factors (width, height) and sources; the entry total is the sum of its parts'
values. `measure_source` (the earlier sketch) is gone: sources live on the factors.

**Lists and repeating groups, table by table:** `run.prompts` was a list: now `run_prompt`. `source.id` and
`part.anchor` were packed: now `page`, `item`, `row` columns, and a part points at one source row. `part.id` was
packed (`e50.p1`): now a surrogate integer (`e50.p1` is shown, never stored). `problem.row_id` held two kinds of id:
now `entry_id` or `part_id`. `measure.term` held an expression: now `factor` rows. `storey` holds one value; `all`
is one value of the enum (the whole building), not a list. `room` holds one room; a part in two rooms is two parts.
`entry.id` (`e50`) and `node.id` are whole keys from the inventory and the dictionary, never split.

**Partial and transitive dependencies, table by table (2NF, 3NF):**

| Table | Key | Checked | Change |
|---|---|---|---|
| `factor` | (`measure_id`, `pos`) | role, value, source depend on the whole key (2NF: the only composite key with columns) | none |
| `part_kind` | `id`; UK (`node`, `code`) | meaning depends on the whole (node, code) | surrogate id, so `part` can point at a kind without a node column |
| `part` | `id` | `node` hung on `entry_id` (transitive) | **dropped**: read from the entry; `kind_id` points at `part_kind`, a trigger checks the kind's node is the entry's |
| `part` | `id` | the count was also a `count` factor (one fact twice) | **count lives on the part** with `count_source`; the `count` role is gone |
| `part` | `id` | `size_source` is the source the PARTS stage names; a factor's source is what MEASURE used | kept: two facts, checked equal by `size_source_cited` |
| `entry` | `id` | `unit` hung on `node` (transitive) | **dropped**: the unit is `node.unit` |
| `measure` | `part_id` | `unit` hung on the entry's node (transitive) | **dropped** |
| `measure` | `part_id` | `value` is computed from the part's sign and count and the factors | **named exception 1** (below) |
| `source`, `question`, `problem`, `run`, `run_prompt`, `node` | single keys | every column depends on the key alone | none |

### Named exceptions to third normal form

| # | Column | Depends on | Why it is stored | Guard |
|---|---|---|---|---|
| 1 | `measure.value` | `part.sign`, `part.count`, the `factor` values | SQLite has no product aggregate (`exp(sum(ln(x)))` loses exactness); code computes the value once at insert so every reader (export, compare, review) reads one number | rule `value_is_the_factors` refuses the run when it differs (1e-9) |

The checks the database itself enforces (sketch, without the triggers; it runs in SQLite 3.53 and refuses a duplicate source, a row on a non-schedule source, a factor with no source, an unknown role, a count with no source and a problem on two rows; the build writes the exact DDL):

```sql
PRAGMA foreign_keys = ON;                       -- set on every connection by the store
CREATE TABLE part_kind (id INTEGER PRIMARY KEY, node TEXT NOT NULL REFERENCES node(id), code TEXT NOT NULL,
  meaning TEXT NOT NULL, UNIQUE (node, code));
CREATE TABLE node (id TEXT PRIMARY KEY, nrm_group TEXT NOT NULL,
  unit TEXT NOT NULL CHECK (unit IN ('m','m2','m3','nr','kg','t','week','item')));
CREATE TABLE entry (
  id TEXT PRIMARY KEY, node TEXT NOT NULL REFERENCES node(id),
  type TEXT NOT NULL CHECK (type IN ('confirmed','to_confirm')), page TEXT NOT NULL, building TEXT NOT NULL,
  storey TEXT NOT NULL CHECK (storey IN ('lg','gf','ff','sf','tf','4f','roof','all')));
CREATE TABLE source (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('detail','dim','schedule_row','wall_run','room','frame_face','assumption')),
  page TEXT CHECK ((page IS NULL) = (kind IN ('frame_face','assumption'))),
  item TEXT NOT NULL, row INTEGER CHECK ((row IS NULL) = (kind <> 'schedule_row')));
CREATE UNIQUE INDEX source_key ON source (kind, coalesce(page, ''), item, coalesce(row, 0));
CREATE TABLE part (
  id INTEGER PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES entry(id),
  kind_id INTEGER NOT NULL REFERENCES part_kind(id),     -- its node = the entry's node (trigger)
  anchor_source INTEGER NOT NULL REFERENCES source(id),   -- where on the drawings; never a frame face (trigger)
  sign INTEGER NOT NULL DEFAULT 1 CHECK (sign IN (1, -1)),
  count INTEGER CHECK (count > 0),                        -- NULL = asked (a question, no measure); a single item is 1
  count_source INTEGER REFERENCES source(id),             -- set exactly when count is set (CHECK below)
  size_source INTEGER REFERENCES source(id),              -- NULL = no size on the drawings: needs a question
  storey TEXT, room TEXT,
  CHECK ((count IS NULL) = (count_source IS NULL)),
  UNIQUE (entry_id, kind_id, anchor_source));                -- the key two runs are compared on (by the source's columns)
CREATE TABLE measure (
  part_id INTEGER PRIMARY KEY REFERENCES part(id),        -- one measure per part, at most
  value REAL NOT NULL,                                    -- named 3NF exception 1: sign x count x factors
  by TEXT NOT NULL CHECK (by IN ('model','code')));
CREATE TABLE factor (
  measure_id INTEGER NOT NULL REFERENCES measure(part_id), pos INTEGER NOT NULL CHECK (pos > 0),
  role TEXT NOT NULL CHECK (role IN ('length','width','height','depth','slope','factor')),
  value REAL NOT NULL CHECK (value > 0), source_id INTEGER NOT NULL REFERENCES source(id),
  PRIMARY KEY (measure_id, pos));
CREATE TABLE question (
  id INTEGER PRIMARY KEY, part_id INTEGER NOT NULL UNIQUE REFERENCES part(id),
  kind TEXT NOT NULL, text TEXT NOT NULL CHECK (length(text) > 0), by TEXT NOT NULL CHECK (by IN ('model','code')));
CREATE TABLE problem (
  id INTEGER PRIMARY KEY, rule TEXT NOT NULL, detail TEXT NOT NULL,
  entry_id TEXT REFERENCES entry(id), part_id INTEGER REFERENCES part(id),
  CHECK ((entry_id IS NULL) <> (part_id IS NULL)));
-- triggers (ABORT): a part's kind belongs to its entry's node; an anchor is never a frame face; no measure on a part that has a question, no question on a measured part.
```

A bad row fails at insert: the model's answer goes back in a fix turn (at most 2, as today), naming the row and rule.

### e50 as rows (F-012; ids and numbers only)

`entry`: `e50 | roof_cover.flashing_m | confirmed | B1 | all | m`.

Run 1, as it would have been stored: its `expr` split into products, one factor row per number. A sum in the
`expr` becomes two parts (p2a, p2b; p4a, p4b; p5a, p5b). The `slope` factors are 1 / 0.80978 and 1 / 0.77715 from
run 1's `expr`.

| part | kind | sign | count | factors (role value) | value | by |
|---|---|---|---|---|---|---|
| e50.p1 | valley | 1 | 4 | length 0.812 | 3.248 | model |
| e50.p2a | step | 1 | 4 | length 0.837, slope 1.2349, slope 1.2868 | 5.320 | model |
| e50.p2b | step | 1 | 4 | length 1.045, slope 1.2349, slope 1.2868 | 6.642 | model |
| e50.p3 | junction | 1 | 1 | length 18.439 (frame face) | 18.439 | code |
| e50.p4a | apron | 1 | 2 | length 4.423 | 8.846 | model |
| e50.p4b | apron | 1 | 2 | length 12.521 | 25.042 | model |
| e50.p5a | upstand | 1 | 3 | factor 2, length 2.400 | 14.400 | model |
| e50.p5b | upstand | 1 | 3 | factor 2, length 1.100 | 6.600 | model |
| | | | | | **88.537** | |

e50.p1 is the part row (count 4, `count_source` <source>) and one `factor` row `(p1, 1, length, 0.812, <source>)`.
Every count's and factor's source and every part's anchor is `?` for run 1: it stored one flat list of 14 refs, so which ref backs which
number is lost. That is the gap: in `parts.v1` a factor with no source cannot be inserted (`source_id NOT NULL`).

Run 2: upstand 21.00, step 10.29, apron (dormer fronts) 2.00, apron 18.44 (frame `FR27`, the same face run 1 called
`FR31`), valley 3.26, and a part `valley` on the main roof with a question (drawn, no length). Total 55.0 against
88.5; answer 98.

## 3. Who writes, what code checks, when a run is refused

```mermaid
sequenceDiagram
    participant C as code
    participant DB as parts.sqlite
    participant M as model
    C->>DB: load entry (frozen keyset, hash), source (scan, frame)
    loop each entry group (sub, env, int, svc)
        M->>C: list_parts: kind, anchor, count (with its source) or ?, size source
        C->>DB: insert part rows (FK, CHECK; a bad row: fix turn, at most 2)
    end
    C->>DB: measure parts code has geometry for (ADR 0089: rooms, openings, frame)
    M->>C: measure_part for the rest: factors, each with its source
    C->>DB: insert factor rows; code sets measure.value = sign x product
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
| `count_matches_the_schedule` | a part anchored on schedule rows whose count differs from the rows (a question, as today) |
| `every_measure_has_a_factor` | a measure with no `factor` row (a factor with no source cannot be inserted) |
| `size_source_cited` | no length, width, height or depth factor of the part cites its `size_source` |
| `value_is_the_factors` | `measure.value` differs from sign x count x product of its factors (1e-9): the guard of named exception 1 |
| `measured_part_has_a_count` | a part with a measure has a NULL count (NULL means asked; a single item is count 1 with its source) |
| `no_frame_face_as_anchor` | an anchor is a frame face (frame ids change per run: FR31 vs FR27; the trigger stops it at insert, the query proves it) |

Refused = any row in `problem`. The run keeps its database (for the deep dive) and writes no `house.json`, as
`house.failed.json` works today.

## 4. Run 1 vs run 2, and the estimator's view

Two runs, one query: attach run 2 and join on the part key (entry, kind, and the anchor's source columns; surrogate ids differ per file).

```sql
ATTACH 'r2/parts.sqlite' AS r2;
WITH a AS (SELECT p.entry_id, k.code AS kind, s.kind AS sk, s.page, s.item, s.row, p.count, m.value
           FROM part p JOIN part_kind k ON k.id = p.kind_id JOIN source s ON s.id = p.anchor_source
           LEFT JOIN measure m ON m.part_id = p.id),
     b AS (SELECT p.entry_id, k.code AS kind, s.kind AS sk, s.page, s.item, s.row, p.count, m.value
           FROM r2.part p JOIN r2.part_kind k ON k.id = p.kind_id JOIN r2.source s ON s.id = p.anchor_source
           LEFT JOIN r2.measure m ON m.part_id = p.id)
SELECT coalesce(a.entry_id, b.entry_id) AS entry, coalesce(a.kind, b.kind) AS kind,
       coalesce(a.page, b.page) AS page, coalesce(a.item, b.item) AS item,
       a.count AS count_1, b.count AS count_2, a.value AS value_1, b.value AS value_2
FROM a FULL JOIN b ON a.entry_id = b.entry_id AND a.kind = b.kind AND a.sk = b.sk
  AND a.page IS b.page AND a.item = b.item AND a.row IS b.row
WHERE a.entry_id IS NULL OR b.entry_id IS NULL OR a.count IS NOT b.count OR abs(a.value - b.value) > 0.01 * b.value;
```

(SQLite 3.39 or later has `FULL JOIN`.) For e50 this lists the run-1-only apron, the run-2-only dormer apron, the
18.44 m face under two kinds, and the step parts measured 11.96 vs 10.29: before anyone reads a total.

The estimator reads the same rows: the `basis` in `house.json` is written by code from them ("5 parts: valley 4 x
0.812 m, <its page>; ..."), so the review file shows each part with its page, unchanged. `expr` and `refs` are built the same way: the only place packed refs are written. A part row per review line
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
3. **Rules.** The table in section 3, and 2NF with 3NF by default (code guidelines section 6; one named exception); each with a test of known answer, first run at insert (constraints) or at the
   end of the stage (queries).
4. **Names.** `part`, `part kind`, `anchor`, `measure`, `factor`, `parts store`: domain words, new glossary rows.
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
        inv: value = sign x count x product of factors
        inv: every factor and every count has its own source
        inv: an opening is its own part, sign -1
        inv: unit from the node only (3NF)
        inv: anchor is a drawing item, never a frame face
        inv: entry + kind + anchor unique
        inv: 3NF; one named exception: measure.value
        validate_parts()
    }
    class Part {
        <<entity>>
        kind, anchor source
        sign, count or asked
        count source, size source
    }
    class Measure {
        <<value>>
        value
        by model or code
    }
    class Factor {
        <<value>>
        pos, role, value
        source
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
    Measure "1" *-- "1..*" Factor
    House "1" *-- "1..*" Quantity
    PartList ..> House : exported to
    PartsStore ..> PartList : stores
    House ..> Draft : published API v1.0.0
```

Parts sit in the **Measurement** context (4): a new aggregate `PartList` (one entry's parts and
their measures), upstream of the `House`, which becomes a view built from it. Inventory stays the upstream
supplier (frozen, hash checked). The public API stays Measurement's published language, unchanged.

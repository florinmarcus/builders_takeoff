# Parts: one row per part, between inventory and house (design, W1.140)

> Where am I: [map](../README.md) → [method](method.md) → **this page**. Decision:
> [ADR 0090](../../decisions/0090-parts-stage-in-sqlite.md) (accepted, 16 Dec). Status: **design only, not built**. The
> proof test (section 5) runs before any build; fail = stop. Revised 16 Dec through four database reviews (every
> finding and its status: section 7, Review).

Florin, 16 Dec: "too much of a jump between the state of inventory and house". Today an entry goes straight to one
lump quantity. This page puts a state in between: the entry's **parts**, each a row, each number with its own source.

## 1. The route, before and after

```mermaid
flowchart LR
    subgraph today["today"]
        k1[("keyset.json<br/>entry: node, unit")] --> h1["house call<br/>one expr, flat refs,<br/>basis paragraph"] --> j1[("house.json")]
    end
    subgraph proposed["accepted (ADR 0090), not built"]
        k2[("keyset.json, dictionary,<br/>scan, kinds file<br/>read only, hashed")] --> load["code: load<br/>entry, node, thing, source, kinds"]
        load --> db[("parts.sqlite.tmp<br/>one file per job run")]
        db --> cl["code lists parts<br/>where it holds the list:<br/>rooms, schedule rows,<br/>wall runs, roof edges"] --> db
        db --> pl["model lists parts<br/>of model kinds only<br/>no numbers"] --> db
        db --> ms["MEASURE: terms and factors<br/>code (geometry) or model"] --> db
        db --> v{"validate_parts<br/>DB constraints + named rules"}
        v -- "passes" --> ex["code: export"] --> j2[("house.json<br/>house-results.v1, unchanged")] --> draft["draft, API v1.0.0<br/>(unchanged)"]
        v -- "fails" --> ref[("refused: problems in the file,<br/>no house.json")]
    end
```

Not moved now: scan, inventory, frame, draft, judge, review file, evals stay JSON/CSV. `validate_house` still runs
on the exported `house.json`. **The frame feeds nothing in `parts.v1`**: the frame is built by model calls, so its
faces (`FR31` in one run, `FR27` in the next) are no anchor and no source; roof edges, rooms and wall runs come from
the scan's vector geometry only. So the run needs no frame hash.

Out of scope for v1: NRM 1's second quantity (`also`): a line that needs one gets a second entry with its own node
and unit. Nodes in `kg` and `t` are a question in v1 (a weight needs a schedule this stage does not read); nodes in
`week` are count-only (counted on a printed number of weeks) or a question.

## 2. State shape: `parts.sqlite` (schema `parts.v1`)

**Normal forms** (Florin, 16 Dec; [code guidelines](code-guidelines.md) section 6): every table is at least in
**second normal form** (one value per cell, no lists, no packed ids, every number its own row with its own source;
every non-key column on the whole key). **Third normal form** is the default; the exceptions are named below.
Packed refs (`P349:d12`) live only in the old JSON; code splits them on load and joins them only when it writes the
old `house.json`. Every table is `STRICT` (a text in a number column is refused) and **append only** (every
`UPDATE` and `DELETE` aborts; with `recursive_triggers` on, so does `INSERT OR REPLACE`).

Database diagram: every table, every column with its type, PK, FK and UK, the checks, and the links to the old
JSON states. Picture for the phone: [parts-er.png](../img/parts-er.png); source `architecture/img/parts-er.mmd`
(the same text as below).

```mermaid
erDiagram
    KEYSET_JSON_ENTRY ||--|| entry : "copied, read only (hash)"
    DICTIONARY_JSON_NODE ||--|| node : "copied, read only (hash)"
    SCAN_JSON ||--|{ thing : "split on load (scan hash); never the frame"
    thing ||--o{ source : "its values"
    source_field ||--o{ source : "allowed field, origin"
    KINDS_FILE ||--|{ part_kind : "copied (hash)"
    run ||--|{ run_event : "status = last event"
    run ||--|{ run_prompt : "prompt per task"
    node ||--o{ entry : "node of"
    node ||--|{ part_kind : "kinds of"
    part_kind ||--o{ kind_factor : "plain factors"
    entry ||--|{ part : "1..* parts"
    part_kind ||--o{ part : "kind of"
    thing ||--o{ part : "anchor (kind = anchor_kind)"
    thing |o--o{ part : "counted on"
    source |o--o{ part : "size source"
    part ||--o| measure : "measure, or"
    part ||--o| question : "question (exactly one)"
    measure ||--o{ term : "0 (nr, item) or 1..* terms"
    term ||--|{ factor : "1..* factors (product)"
    source |o--o{ factor : "value read from"
    kind_factor |o--o{ factor : "or plain value"
    entry |o--o{ problem : "refused by"
    part |o--o{ problem : "refused by"
    entry ||--|{ HOUSE_JSON_QUANTITY : "exported"
    measure }|--|| HOUSE_JSON_QUANTITY : "summed into"

    KEYSET_JSON_ENTRY {
        string id "e50"
        string node
        string unit "must equal node.unit"
    }
    DICTIONARY_JSON_NODE {
        string id "roof_cover.flashing_m"
        string unit
    }
    SCAN_JSON {
        string ref "P349:d12, P330:s2/r28, vectors"
    }
    KINDS_FILE {
        string node
        string code
        string anchor_kind
    }
    run {
        int id PK "CHECK id = 1"
        string job "NOT NULL"
        string schema "CHECK parts.v1"
        string keyset_hash "NOT NULL"
        string dictionary_hash "NOT NULL"
        string scan_hash "NOT NULL"
        string kinds_hash "NOT NULL"
        string model_id "NOT NULL"
        string code_commit "NOT NULL"
        string made_at "NOT NULL"
    }
    run_event {
        int seq PK
        string status "CHECK running, ok, refused"
        string at "NOT NULL"
    }
    run_prompt {
        string task PK "list_parts, measure_part"
        string prompt "NOT NULL"
        string prompt_hash "NOT NULL"
    }
    node {
        string id PK "dictionary key, never parsed"
        string nrm_group "NOT NULL"
        string unit "CHECK unit enum"
    }
    entry {
        string id PK "e50"
        string node FK "NOT NULL"
        string type "CHECK confirmed, to_confirm"
        string building "NOT NULL"
        string storey "CHECK storey enum, all = whole"
        string page "NOT NULL"
    }
    thing {
        int id PK
        string kind UK "page, detail, dim, schedule_row, wall_run, room, roof_edge, pitch, assumption"
        string page UK "NULL only for assumption"
        string item UK "NULL for page, roof_edge"
        int row UK "schedule_row only"
        int x1 UK "roof_edge ends, mm, ordered"
        int y1 UK
        int x2 UK
        int y2 UK
        string storey "room only"
    }
    source_field {
        string thing_kind PK "dim, room, roof_edge ..."
        string field PK "value, area, length ..."
        string origin PK "printed, code, assumed"
    }
    source {
        int id PK
        int thing_id FK,UK "NOT NULL"
        string field UK "value, width, area, length, degrees ..."
        string origin "fits source_field: printed, code, assumed"
        real value "NOT NULL, 0 < v < 1e6"
    }
    part_kind {
        int id PK
        string node FK,UK "NOT NULL"
        string code UK "valley, apron, opening, unknown ..."
        string anchor_kind "CHECK, never assumption or pitch; page only for unknown"
        string listed_by "CHECK code or model"
        string meaning "NOT NULL, our words"
    }
    kind_factor {
        int id PK
        int kind_id FK,UK "NOT NULL"
        string code UK "sides ..."
        real value "0 < v < 1e6"
        int required "CHECK 0 or 1"
    }
    part {
        int id PK
        string entry_id FK,UK "NOT NULL"
        int anchor_thing FK,UK "NOT NULL; the part key"
        int kind_id FK "NOT NULL; node = entry.node"
        int sign "CHECK 1 or -1 (opening)"
        int count "NULL = asked; single item = 1"
        int count_thing FK "what was counted; set exactly with count"
        int size_source FK "NULL for nr, item, or asked"
        string storey "only when the anchor is no room; = entry"
    }
    measure {
        int part_id PK,FK
        real value "3NF exception 1, abs < 1e6"
        string by "CHECK model or code"
    }
    term {
        int part_id PK,FK "measure.part_id"
        int pos PK
    }
    factor {
        int part_id PK,FK "term"
        int term_pos PK,FK "term"
        int pos PK
        string role "CHECK length, width, height, depth, slope, factor"
        int source_id FK "or kind_factor_id, exactly one"
        int kind_factor_id FK "only for role factor; of the part's kind"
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
        string entry_id FK "or part_id, or neither"
        int part_id FK
        string detail "NOT NULL"
    }
    HOUSE_JSON_QUANTITY {
        string id "e50.q1"
        string entry
        real value "sum of the parts' measures"
        string expr "built by code"
        string refs "built by code"
        string basis "built by code"
    }
```

Cardinality: an entry has 1..* parts; a part anchors on one thing and has exactly one measure or one question; a
thing has 0..* values (sources); a measure has no terms (a count-only node) or 1..* terms; a term has 1..* factors;
a factor reads exactly one source or one plain factor of its part's kind.

| Table | Key | One row is | Written by |
|---|---|---|---|
| `run` | `id` = 1 | this file's run: job, schema, hashes of the keyset, dictionary, scan and kinds file, model id, code commit | code |
| `run_event` | `seq` | one status: `running`, then `ok` or `refused`; the status is the last event (derived, so no exception) | code |
| `run_prompt` | `task` | the prompt file and hash one model task used | code |
| `node` | `id` | one dictionary node, its NRM group and its unit (the only home of a unit); the id is the dictionary's key, never parsed | code (load) |
| `entry` | `id` (e50) | one inventory entry; the load refuses an entry whose unit is not its node's | code (load) |
| `thing` | `id`; UK (`kind`, `page`, `item`, `row`, `x1`..`y2`) | one drawn thing from the scan, by its natural key (or an assumption the run states, which is not from the scan): a page (only the `unknown` part anchors on it), a detail, a printed dimension, a schedule row, a wall run, a room (with its storey), a roof edge (from the scan's vectors; its ends rounded to 10 mm and ordered, so one edge has one id), a pitch as drawn, an assumption (rule 4: marked a guess) | code (load) |
| `source_field` | (`thing_kind`, `field`, `origin`) | which value a thing kind may carry and from where, fixed by the DDL: a dim's value (printed), a schedule row's width, height or count (printed), a wall run's and a roof edge's length (code), a room's area (printed or code) and perimeter (code), a pitch's degrees (printed), an assumption's value (assumed). A page and a detail carry no value | the DDL |
| `source` | `id`; UK (`thing_id`, `field`) | one value of one thing; field and origin must be a `source_field` row (a trigger), so no value row can be invented for a thing that carries none, and an assumption is never `printed` | code (load) |
| `part_kind` | `id`; UK (`node`, `code`) | one kind of part a node may have: its anchor kind (`opening`: schedule_row; room finish: room; flashing: roof_edge ...), who lists it (code or model), meaning in our words | code (the kinds file, reviewed; never NRM text) |
| `kind_factor` | `id`; UK (`kind_id`, `code`) | one plain factor of a kind (an upstand's `sides` = 2), and whether every term of the kind must use it: from the kinds file, never the model | code (load) |
| `part` | `id`; UK (`entry_id`, `anchor_thing`) | one part of an entry: kind, anchor (a thing), sign, count and its source (or asked), size source, a storey only when the anchor is not a room | code (code kinds) or model (model kinds) |
| `measure` | `part_id` | the one measure of a part: value (sign x count x the sum of its terms), who measured | code or model |
| `term` | (`part_id`, `pos`) | one product inside a measure: a girth (2 x 2.4 + 2 x 1.1) is two terms | code or model |
| `factor` | (`part_id`, `term_pos`, `pos`) | one number of a term: its role and where its value comes from (a source, or a plain factor of the part's kind) | code or model |
| `question` | `id`; UK `part_id` | the question of one part (rule 4) | code or model |
| `problem` | `id` | one failed rule, on an entry, a part, or the file | code (validator) |

**One anchor per thing; the part key is stable across runs.** A part is keyed by (entry, anchor thing). A thing has
a natural key from the scan, so the same drawn thing has the same key in every run that read the same scan; its
values live apart in `source` (a schedule row is one thing with a width and a height). The kind is a column, not
part of the key: a kind that differs on the same anchor shows as "kind differs". An anchor's kind must be its part
kind's `anchor_kind` (a trigger); an assumption or a pitch is never an anchor; a page anchors only the `unknown`
part. **Code writes the parts where it holds the list** (rooms, schedule rows, wall runs, roof edges); the model is
asked only for the kinds listed by `model`, and its answer type refuses any other kind. Whether code can tell a
valley, an apron and a step edge apart is shown by proof test step 0; if it cannot, those kinds are listed by the
model (still anchored on code's edges). **A raster sheet** (a picture plan, no vectors: F-007's plans) gives no roof
edges, wall runs or code rooms: parts that would anchor on them are listed by the model on the things the scan does
hold (a detail, a printed dimension, a room label's page), or become questions; code never traces a raster.

**A measure is a sum of products.** `value = sign x count x (term 1 + term 2 + ...)`, each term the product of its
factors. A factor reads its value from one source (`slope` = 1 / cos of a pitch, derived by code from the pitch as
drawn) or from a plain factor of the part's own kind (a trigger). **The model cites printed sources only**
(`origin` printed); anything not printed is a question, never a scaled or estimated number. A length, width,
height or depth never reads an assumption (a trigger). A count-only node (`nr`, `item`; `week` as above) has no
terms and may have no size source: its value is sign x count. A NULL count always means asked (a question, no
measure); a single item is count 1. **A count names the thing counted** (`count_thing`: a page whose symbols were
counted, a detail, a printed number, a schedule row; or, for a single item, its own anchor: a roof edge, wall run
or room, count 1), never a value row: a counted detail needs no invented value
(review round 3, R3-1). An opening is its own part with sign -1.

**Checked for partial and transitive dependencies (2NF, 3NF):**

| Table | Finding | Change |
|---|---|---|
| `part` | `node` hung on the entry | dropped; `kind_id`; a trigger checks the kind's node is the entry's |
| `part` | a room column beside the anchor (one part could name two things) | dropped: a room is the anchor itself; `storey` only when the anchor is not a room, and the part's or room's storey must be the entry's unless the entry is `all` (trigger) |
| `source` | one row per value repeated the thing's key (page, item ...) for each value | split: `thing` (the key, once) and `source` (one value per field) |
| `entry`, `measure` | `unit` hung on the node | dropped; `node.unit` |
| `factor` | `value` hung on its source | dropped: the factor points at the source |
| `run` | `status` changed over time | `run_event` rows; the status is the last one |
| `part` | `count` can equal the printed value of the thing counted | named exception 2 |
| `measure` | `value` follows from count, sign, terms, factors | named exception 1 |
| `factor` (composite key) | role and sources depend on the whole (part, term, pos) | none |
| other tables | single keys | none |

### Named exceptions to third normal form

| # | Column | Depends on | Why it is stored | Guard |
|---|---|---|---|---|
| 1 | `measure.value` | sign, count, factors' sources | SQLite has no exact product aggregate; code computes it once, in one function only (`measure_value`, domain layer), so every reader (export, compare, review) reads one number | rule `value_is_the_terms`: calls the same `measure_value`, relative tolerance 1e-9 |
| 2 | `part.count` | the value of `count_thing`, when that thing is a printed number (kind `dim`, field `value`) or a schedule row with a printed `count` | most counts are counted symbols or drawn items (a page, a detail), which carry no value; the count must live on the part for those | rule `count_is_its_source`: where the counted thing carries a printed count, the count equals it |
| 3 | the `length` source of a roof edge | the edge's ends (x1..y2) and the sheet's scale | measured once by code on load; every factor reads one row | rule `edge_length_is_its_ends` (1 mm) |

### The checks the database enforces

The sketch below runs as is in SQLite 3.53 (with the append-only triggers made by a loop, one pair per table:
`CREATE TRIGGER <t>_no_update BEFORE UPDATE ON <t> BEGIN SELECT RAISE(ABORT, 'append only'); END;` and the same for
`DELETE`). The store sets `foreign_keys` and `recursive_triggers` on every connection it opens. The build writes the
exact DDL.

```sql
PRAGMA foreign_keys = ON;                    -- on every connection the store opens
PRAGMA recursive_triggers = ON;              -- on every connection: INSERT OR REPLACE fires the delete trigger
PRAGMA application_id = 1112821844;          -- 'BTPT': a parts store, not any SQLite file
PRAGMA user_version = 1;                     -- parts.v1
CREATE TABLE run (
  id INTEGER PRIMARY KEY CHECK (id = 1),     -- one run per file
  job TEXT NOT NULL, schema TEXT NOT NULL CHECK (schema = 'parts.v1'),
  keyset_hash TEXT NOT NULL, dictionary_hash TEXT NOT NULL, scan_hash TEXT NOT NULL, kinds_hash TEXT NOT NULL,
  model_id TEXT NOT NULL, code_commit TEXT NOT NULL, made_at TEXT NOT NULL) STRICT;
CREATE TABLE run_event (                     -- the status is the last event: derived, not stored
  seq INTEGER PRIMARY KEY, status TEXT NOT NULL CHECK (status IN ('running','ok','refused')), at TEXT NOT NULL) STRICT;
CREATE TABLE run_prompt (task TEXT PRIMARY KEY, prompt TEXT NOT NULL, prompt_hash TEXT NOT NULL) STRICT;
CREATE TABLE node (id TEXT PRIMARY KEY, nrm_group TEXT NOT NULL,
  unit TEXT NOT NULL CHECK (unit IN ('m','m2','m3','nr','kg','t','week','item'))) STRICT;
CREATE TABLE entry (
  id TEXT PRIMARY KEY, node TEXT NOT NULL REFERENCES node(id),
  type TEXT NOT NULL CHECK (type IN ('confirmed','to_confirm')), page TEXT NOT NULL, building TEXT NOT NULL,
  storey TEXT NOT NULL CHECK (storey IN ('lg','gf','ff','sf','tf','4f','roof','all'))) STRICT;
CREATE TABLE thing (                         -- one drawn thing from the scan (or an assumption the run states); natural key
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('page','detail','dim','schedule_row','wall_run','room','roof_edge','pitch','assumption')),
  page TEXT CHECK ((page IS NULL) = (kind = 'assumption')),
  item TEXT CHECK ((item IS NULL) = (kind IN ('page','roof_edge'))),
  row INTEGER CHECK ((row IS NULL) = (kind <> 'schedule_row')),
  storey TEXT CHECK ((storey IS NULL) = (kind <> 'room') AND storey IN ('lg','gf','ff','sf','tf','4f','roof')),
  x1 INTEGER, y1 INTEGER, x2 INTEGER, y2 INTEGER,                    -- roof edge ends from scan vectors, mm, rounded to 10
  CHECK ((x1 IS NULL) = (kind <> 'roof_edge') AND (x1 IS NULL) = (y1 IS NULL)
         AND (x1 IS NULL) = (x2 IS NULL) AND (x1 IS NULL) = (y2 IS NULL)),
  CHECK (x1 IS NULL OR x1 < x2 OR (x1 = x2 AND y1 < y2))) STRICT;   -- ends ordered: one id per edge
CREATE UNIQUE INDEX thing_key ON thing (kind, coalesce(page,''), coalesce(item,''), coalesce(row,0),
  coalesce(x1,0), coalesce(y1,0), coalesce(x2,0), coalesce(y2,0));
CREATE TABLE source_field (                  -- which value a thing kind may carry, and from where (fixed by the DDL)
  thing_kind TEXT NOT NULL, field TEXT NOT NULL,
  origin TEXT NOT NULL CHECK (origin IN ('printed','code','assumed')),
  PRIMARY KEY (thing_kind, field, origin)) STRICT;
INSERT INTO source_field VALUES ('dim','value','printed'), ('schedule_row','width','printed'),
  ('schedule_row','height','printed'), ('schedule_row','count','printed'), ('wall_run','length','code'),
  ('room','area','printed'), ('room','area','code'), ('room','perimeter','code'), ('roof_edge','length','code'),
  ('pitch','degrees','printed'), ('assumption','value','assumed');        -- page and detail carry no value
CREATE TRIGGER source_field_fixed BEFORE INSERT ON source_field       -- no row after the seed rows above
BEGIN SELECT RAISE(ABORT, 'source_field is fixed'); END;
CREATE TABLE source (                        -- one value of one thing
  id INTEGER PRIMARY KEY, thing_id INTEGER NOT NULL REFERENCES thing(id),
  field TEXT NOT NULL, origin TEXT NOT NULL,                       -- checked against source_field (trigger)
  value REAL NOT NULL CHECK (value > 0 AND value < 1e6),
  UNIQUE (thing_id, field)) STRICT;
CREATE TABLE part_kind (
  id INTEGER PRIMARY KEY, node TEXT NOT NULL REFERENCES node(id), code TEXT NOT NULL, meaning TEXT NOT NULL,
  anchor_kind TEXT NOT NULL CHECK (anchor_kind IN ('page','detail','dim','schedule_row','wall_run','room','roof_edge')),
  listed_by TEXT NOT NULL CHECK (listed_by IN ('code','model')),
  CHECK ((code = 'unknown') = (anchor_kind = 'page')),               -- a page anchors only the unknown part
  UNIQUE (node, code)) STRICT;
CREATE TABLE kind_factor (                   -- plain factors (sides = 2) from the kinds file, never the model
  id INTEGER PRIMARY KEY, kind_id INTEGER NOT NULL REFERENCES part_kind(id), code TEXT NOT NULL,
  value REAL NOT NULL CHECK (value > 0 AND value < 1e6),
  required INTEGER NOT NULL CHECK (required IN (0, 1)),            -- 1: every term of the kind's parts uses it
  UNIQUE (kind_id, code)) STRICT;
CREATE TABLE part (
  id INTEGER PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES entry(id),
  kind_id INTEGER NOT NULL REFERENCES part_kind(id),
  anchor_thing INTEGER NOT NULL REFERENCES thing(id),
  sign INTEGER NOT NULL CHECK (sign IN (1, -1)),
  count INTEGER CHECK (count > 0 AND count < 1000000),   -- NULL = asked; a single item is 1
  count_thing INTEGER REFERENCES thing(id),              -- what was counted: a page, detail, dim or schedule row
  size_source INTEGER REFERENCES source(id),             -- NULL for a count-only node or when asked
  storey TEXT CHECK (storey IN ('lg','gf','ff','sf','tf','4f','roof')),  -- only when the anchor is not a room
  CHECK ((count IS NULL) = (count_thing IS NULL)),
  UNIQUE (entry_id, anchor_thing)) STRICT;   -- the part key: one anchor per thing, stable across runs
CREATE TABLE measure (
  part_id INTEGER PRIMARY KEY REFERENCES part(id),
  value REAL NOT NULL CHECK (abs(value) < 1e6),         -- named 3NF exception 1
  by TEXT NOT NULL CHECK (by IN ('model','code'))) STRICT;
CREATE TABLE term (                          -- one product inside a measure: a girth is two terms
  part_id INTEGER NOT NULL REFERENCES measure(part_id), pos INTEGER NOT NULL CHECK (pos > 0),
  PRIMARY KEY (part_id, pos)) STRICT;
CREATE TABLE factor (
  part_id INTEGER NOT NULL, term_pos INTEGER NOT NULL, pos INTEGER NOT NULL CHECK (pos > 0),
  role TEXT NOT NULL CHECK (role IN ('length','width','height','depth','slope','factor')),
  source_id INTEGER REFERENCES source(id), kind_factor_id INTEGER REFERENCES kind_factor(id),
  CHECK ((source_id IS NULL) <> (kind_factor_id IS NULL)),
  CHECK ((role = 'factor') = (kind_factor_id IS NOT NULL)),
  PRIMARY KEY (part_id, term_pos, pos),
  FOREIGN KEY (part_id, term_pos) REFERENCES term(part_id, pos)) STRICT;
CREATE TABLE question (
  id INTEGER PRIMARY KEY, part_id INTEGER NOT NULL UNIQUE REFERENCES part(id),
  kind TEXT NOT NULL, text TEXT NOT NULL CHECK (length(text) > 0),
  by TEXT NOT NULL CHECK (by IN ('model','code'))) STRICT;
CREATE TABLE problem (
  id INTEGER PRIMARY KEY, rule TEXT NOT NULL, detail TEXT NOT NULL,
  entry_id TEXT REFERENCES entry(id), part_id INTEGER REFERENCES part(id),
  CHECK (entry_id IS NULL OR part_id IS NULL)) STRICT;   -- a file-level rule names neither
-- part: the anchor's kind is the part kind's anchor kind (never an assumption or a pitch)
CREATE TRIGGER part_anchor_kind BEFORE INSERT ON part
WHEN (SELECT kind FROM thing WHERE id = NEW.anchor_thing) IS NOT (SELECT anchor_kind FROM part_kind WHERE id = NEW.kind_id)
BEGIN SELECT RAISE(ABORT, 'part_anchor_kind'); END;
-- source: the field and origin fit the thing's kind (an assumption is 'assumed', never 'printed')
CREATE TRIGGER source_field_fits BEFORE INSERT ON source
WHEN NOT EXISTS (SELECT 1 FROM source_field f JOIN thing t ON t.kind = f.thing_kind
                 WHERE t.id = NEW.thing_id AND f.field = NEW.field AND f.origin = NEW.origin)
BEGIN SELECT RAISE(ABORT, 'source_field_fits'); END;
-- part: a count is counted on a page, a detail, a printed number or a schedule row; a roof edge, wall run or room
-- only as a single item counted on itself (count 1, the part's own anchor); never an assumption or a pitch
CREATE TRIGGER part_count_thing BEFORE INSERT ON part
WHEN NEW.count_thing IS NOT NULL AND NOT (
     (SELECT kind FROM thing WHERE id = NEW.count_thing) IN ('page','detail','dim','schedule_row')
  OR ((SELECT kind FROM thing WHERE id = NEW.count_thing) IN ('roof_edge','wall_run','room')
      AND NEW.count_thing = NEW.anchor_thing AND NEW.count = 1))
BEGIN SELECT RAISE(ABORT, 'part_count_thing'); END;
-- part: its kind belongs to its entry's node
CREATE TRIGGER part_kind_of_node BEFORE INSERT ON part
WHEN (SELECT node FROM part_kind WHERE id = NEW.kind_id) IS NOT (SELECT node FROM entry WHERE id = NEW.entry_id)
BEGIN SELECT RAISE(ABORT, 'part_kind_of_node'); END;
-- part: a storey only off a room; the part's or the room's storey is the entry's, unless the entry is 'all'
CREATE TRIGGER part_storey BEFORE INSERT ON part
WHEN (NEW.storey IS NOT NULL AND (SELECT kind FROM thing WHERE id = NEW.anchor_thing) = 'room')
  OR ((SELECT storey FROM entry WHERE id = NEW.entry_id) <> 'all'
      AND coalesce(NEW.storey, (SELECT storey FROM thing WHERE id = NEW.anchor_thing))
          IS NOT (SELECT storey FROM entry WHERE id = NEW.entry_id))
BEGIN SELECT RAISE(ABORT, 'part_storey'); END;
-- factor: a slope reads a pitch; a length, width, height or depth never reads an assumption or a pitch
CREATE TRIGGER factor_source_fits BEFORE INSERT ON factor WHEN NEW.source_id IS NOT NULL AND (
  (NEW.role = 'slope') <> ((SELECT t.kind FROM source s JOIN thing t ON t.id = s.thing_id WHERE s.id = NEW.source_id) = 'pitch')
  OR (NEW.role IN ('length','width','height','depth')
      AND (SELECT t.kind FROM source s JOIN thing t ON t.id = s.thing_id WHERE s.id = NEW.source_id) = 'assumption'))
BEGIN SELECT RAISE(ABORT, 'factor_source_fits'); END;
-- factor: a plain factor belongs to the part's own kind
CREATE TRIGGER factor_plain_of_kind BEFORE INSERT ON factor WHEN NEW.kind_factor_id IS NOT NULL
  AND (SELECT kind_id FROM kind_factor WHERE id = NEW.kind_factor_id) IS NOT (SELECT kind_id FROM part WHERE id = NEW.part_id)
BEGIN SELECT RAISE(ABORT, 'factor_plain_of_kind'); END;
-- measure: a measured part's size source is never an assumption (an asked part may name one)
CREATE TRIGGER measure_size_not_assumed BEFORE INSERT ON measure
WHEN (SELECT f.origin FROM part p JOIN source f ON f.id = p.size_source WHERE p.id = NEW.part_id) = 'assumed'
BEGIN SELECT RAISE(ABORT, 'measure_size_not_assumed'); END;
-- measure XOR question
CREATE TRIGGER measure_not_asked BEFORE INSERT ON measure
WHEN EXISTS (SELECT 1 FROM question WHERE part_id = NEW.part_id)
BEGIN SELECT RAISE(ABORT, 'measure_not_asked'); END;
CREATE TRIGGER question_not_measured BEFORE INSERT ON question
WHEN EXISTS (SELECT 1 FROM measure WHERE part_id = NEW.part_id)
BEGIN SELECT RAISE(ABORT, 'question_not_measured'); END;
```

Run on a test file (good rows first: an upstand girth as two terms, a count-only screen counted on a schedule row,
a room part, an `unknown` part on a page with its question), each bad row is refused:

| Bad row | Refused by |
|---|---|
| the same anchor twice for one entry | UNIQUE (`entry_id`, `anchor_thing`) |
| an assumption as an anchor | trigger `part_anchor_kind` |
| a page anchoring a kind that is not `unknown` | CHECK on `part_kind` |
| a kind of another node | trigger `part_kind_of_node` |
| a count that names no counted thing | CHECK (`count`, `count_thing`) |
| a count counted on an assumption, a pitch, or another part's room; a roof edge counted on itself with count 4 | trigger `part_count_thing` |
| a `source_field` row after the seed rows | trigger `source_field_fixed` |
| a measured part whose size source is an assumption | trigger `measure_size_not_assumed` |
| a storey on a part anchored on a room | trigger `part_storey` |
| a room thing with no storey | CHECK on `thing.storey` |
| roof edge ends not ordered | CHECK on `x1`..`y2` |
| a roof edge with no ends | CHECK on `x1`..`y2` |
| the same thing twice | UNIQUE index `thing_key` |
| two values for one field of a thing | UNIQUE (`thing_id`, `field`) |
| a value of 2e6, and an infinite value | CHECK `value > 0 AND value < 1e6` |
| a value row on a detail (an invented value) | trigger `source_field_fits` |
| an assumption's value marked printed | trigger `source_field_fits` |
| a field the thing kind does not carry | trigger `source_field_fits` |
| text in a number column | `STRICT` |
| an origin not on the list (e.g. scaled) | trigger `source_field_fits` |
| a plain factor (`factor`) not from the kinds file | CHECK (`role`, `kind_factor_id`) |
| a plain factor of another kind | trigger `factor_plain_of_kind` |
| a slope not read from a pitch | trigger `factor_source_fits` |
| a length read from an assumption | trigger `factor_source_fits` |
| a factor on no term | FOREIGN KEY (`part_id`, `term_pos`) |
| a question on a measured part | trigger `question_not_measured` |
| a second run row | CHECK `id = 1` |
| an UPDATE, a DELETE, an INSERT OR REPLACE | trigger `append only` (REPLACE: with `recursive_triggers` on) |
| a status not on the list | CHECK on `run_event.status` |

`PRAGMA foreign_key_check` returned no rows and `integrity_check` returned `ok`.

The round 3 reviewer's script (`t3.py`, S3 `takeoff/bt-cloud/parts-review/`), adapted to `count_thing`, on this
DDL: a shower screen counted on detail d9, with no value row, is accepted; an invented value row on the detail, a
count on a room, a count on an assumption and an assumption marked printed are refused; so are a reversed edge, a
second part on one room, another kind's plain factor, a length from an assumption and INSERT OR REPLACE.

### e50 as rows (F-012; ids and numbers only)

`entry`: `e50 | roof_cover.flashing_m | confirmed | B1 | all | P329`; `node.unit` = m.

Run 1's 88.537 m in the new shape. Anchors `E1` to `E11` and `d9` stand for the roof edges (things from the scan's
vectors) and the lantern detail; run 1 does not say which drawn edge each number came from (one flat list of 14
refs): that is the gap. Each anchor is used once (the part key). Slopes are 1 / cos of two pitch sources.

| part | kind | anchor | sign | count | terms (factors: role value) | value | lister |
|---|---|---|---|---|---|---|---|
| p1-p4 | valley | E1, E2, E3, E4 (roof edges) | 1 | 1 each | length 0.812 | 4 x 0.812 = 3.248 | code |
| p5-p8 | step | E5, E6, E7, E8 (roof edges) | 1 | 1 each | length 1.882, slope 1.2349, slope 1.2868 | 4 x 2.991 = 11.962 | code |
| p9 | junction | E9 (scan roof edge; the frame named this face `FR31`, then `FR27`) | 1 | 1 | length 18.439 | 18.439 | code |
| p10 | apron | E10 (roof edge) | 1 | 1 | factor 2 (kind), length 4.423 | 8.846 | code |
| p11 | apron | E11 (roof edge) | 1 | 1 | factor 2 (kind), length 12.521 | 25.042 | code |
| p12 | upstand | d9 (lantern detail) | 1 | 3 | term 1: factor 2 (sides), length 2.400; term 2: factor 2 (sides), length 1.100 | 3 x 7.0 = 21.000 | model |
| | | | | | | **88.537** | |

Run 2 in the same shape: edge `E9` is apron 18.44 (run 1: junction: "kind differs"); the wing aprons `E10` and
`E11` are missing ("run 1 only"); two dormer-front aprons and a step on two cheeks only; valleys 3.26; a main-roof
valley part asked (drawn, no length: "asked vs measured" if run 1 had measured it). Total 55.0; answer 98.

## 3. Who writes, what code checks, when a run is refused

```mermaid
sequenceDiagram
    participant C as code
    participant DB as parts.sqlite.tmp
    participant M as model
    C->>DB: create; PRAGMAs; run row; run_event running
    C->>DB: load node, entry, thing, source, part_kind, kind_factor (hashes in run)
    C->>DB: one transaction: parts of code kinds (rooms, schedule rows, wall runs, roof edges)
    loop each entry group, model kinds only
        M->>C: list_parts: kind, anchor, count + thing counted or ?, size source (no numbers)
        C->>DB: BEGIN; insert; per-part rules; COMMIT, or ROLLBACK and a fix turn (at most 2)
    end
    C->>DB: measure: terms and factors (code where it has geometry, ADR 0089; else model, one transaction per answer, per-part rules before COMMIT)
    C->>DB: validate_parts: end rules, problem rows
    C->>DB: run_event ok or refused, close
    C->>C: rename parts.sqlite.tmp to parts.sqlite; ok: export house.json, then validate_house
```

**Reruns and crashes.** The file is built as `parts.sqlite.tmp` and renamed only at the end. A crash leaves the
`.tmp` with last event `running`; a rerun deletes it and starts again (the answer cache makes it cheap). A finished
file is opened read only (`mode=ro`), never for writing; the append-only triggers guard it as well.

**When rules run.** A per-part rule runs inside each answer's transaction, before `COMMIT`: a failing answer is
rolled back and goes back to the model as a fix turn, naming the part and the rule. End rules run once, after the
last answer.

| Rule (named query in `validate_parts`) | Runs | Fails when |
|---|---|---|
| `every_entry_has_a_part` | end | a listed entry (not `other`) has no part (an unlistable entry: one `unknown` part on its page, with a question) |
| `every_part_has_a_measure_or_question` | end | a part has neither (triggers stop both) |
| `measured_part_has_a_count` | per part | a measured part has a NULL count |
| `terms_fit_the_unit` | per part | a count-only node (`nr`, `item`, `week`) has a term; a `kg` or `t` node has a measure (v1: asked); another node's measure has no term, or a term has no factor |
| `roles_fit_the_unit` | per part | a term of an `m` node has not exactly one of length, width, height, depth; `m2` two; `m3` three (`slope` and `factor` do not count) |
| `size_source_read` | per part | a measured part of a non-count node has no size source, or no factor reads it |
| `model_cites_printed` | per part | a factor or size source of a model-measured part reads a source whose origin is not `printed` (the model cites what is printed; code measures the rest; an assumption is never a measured part's size: trigger `measure_size_not_assumed`) |
| `required_kind_factors_used` | per part | a term of a part lacks a plain factor its kind marks `required` |
| `value_is_the_terms` | per part | `measure.value` differs from `measure_value(part)` (sign x count x the sum of the terms' products; the one function the writer also uses) by more than 1e-9 x its size: guard of exception 1 |
| `count_is_its_source` | per part | a count differs from the printed value of its `count_thing` (a `dim` value or a schedule row's `count`): guard of exception 2 |
| `edge_length_is_its_ends` | end (after load) | a roof edge's length differs from its ends at the sheet's scale (1 mm): guard of exception 3 |
| `code_kinds_complete` | end | a thing in code's list for a code kind has no part |
| `foreign_keys_hold` | end | `PRAGMA foreign_key_check` returns a row |
| `file_intact` | end | `PRAGMA integrity_check` is not `ok` |
| `is_a_parts_store` | on open | `application_id` or `user_version` is not the parts store's |

Refused = any row in `problem`. The file is kept (for the deep dive) and no `house.json` is written, as
`house.failed.json` works today.

## 4. Run 1 vs run 2, and the estimator's view

A view in each file gives one row per part by its anchor's natural key; the compare joins two files on (entry,
anchor), shows the kind on each side, and lists asked against measured. Code refuses the compare unless the two
files read the same inputs (keyset, dictionary, scan and kinds hashes).

```sql
CREATE VIEW part_state AS                    -- one row per part, by its anchor's natural key
SELECT p.entry_id, k.code AS kind, t.kind AS anchor_kind, t.page, t.item, t.row, t.x1, t.y1, t.x2, t.y2,
       p.count, m.value, (q.id IS NOT NULL) AS asked
FROM part p JOIN part_kind k ON k.id = p.kind_id JOIN thing t ON t.id = p.anchor_thing
LEFT JOIN measure m ON m.part_id = p.id LEFT JOIN question q ON q.part_id = p.id;

ATTACH 'r2.sqlite' AS r2;
-- 1. refuse the compare unless both runs read the same inputs (code stops when this returns no row)
SELECT 1 FROM main.run a JOIN r2.run b
  ON a.keyset_hash = b.keyset_hash AND a.dictionary_hash = b.dictionary_hash
 AND a.scan_hash = b.scan_hash AND a.kinds_hash = b.kinds_hash;
-- 2. every part that differs, joined on (entry, anchor), kind shown, not joined
SELECT * FROM (
  SELECT coalesce(a.entry_id, b.entry_id) AS entry, a.kind AS kind_1, b.kind AS kind_2,
         coalesce(a.page, b.page) AS page, coalesce(a.item, b.item) AS item,
         CASE WHEN a.entry_id IS NULL THEN 'run 2 only'      WHEN b.entry_id IS NULL THEN 'run 1 only'
              WHEN a.asked AND b.asked THEN 'asked in both'  WHEN a.asked OR b.asked THEN 'asked vs measured'
              WHEN a.kind <> b.kind THEN 'kind differs'      WHEN a.count IS NOT b.count THEN 'count differs'
              WHEN abs(a.value - b.value) > 0.01 * abs(b.value) THEN 'value differs' ELSE 'same' END AS diff,
         a.count AS count_1, b.count AS count_2, a.value AS value_1, b.value AS value_2
  FROM main.part_state a FULL JOIN r2.part_state b
    ON a.entry_id = b.entry_id AND a.anchor_kind = b.anchor_kind AND a.page IS b.page AND a.item IS b.item
   AND a.row IS b.row AND a.x1 IS b.x1 AND a.y1 IS b.y1 AND a.x2 IS b.x2 AND a.y2 IS b.y2)
WHERE diff NOT IN ('same', 'asked in both');   -- asked in both: stable, not a difference (listed apart)
```

Tested on two small files (run 1: junction 18.439, apron 33.888, apron 5.0, an apron asked; run 2: apron 18.439
on the first edge, the second edge asked, apron 7.0 on the third, the fourth still asked): the query returns
`kind differs` (edge 1), `asked vs measured` (edge 2), `value differs` (edge 3). Edge 4, asked in both runs, is
stable, not a difference: it is left out here and listed apart (the same query with `diff = 'asked in both'`), so
the estimator sees the questions that stay open.

The estimator reads the same rows: the `basis` in `house.json` is written by code from them ("12 parts: valley
E1 0.812 m, <its page>; ..."), so the review file shows each part with its page, unchanged. `expr` and `refs` are
built the same way: the only place packed refs are written. A part row per review line is a later step (review
file context, ADR 0070), not this one.

## 5. The proof test (set before any run)

Run outside the repo (bt-cloud), on the W1.135 frozen inventories and scans, with a draft `parts.v1` prompt and the
part kinds of these nodes, written first. **2 runs a side** (ADR 0033). **Control:** today's house (`house.v15`)
run twice the same day on the same inputs. Model-listed and code-listed items are scored apart. An asked part is a
miss for accuracy; for noise, a part asked in both runs is stable.

**F-012** (answer sheet: expected-v2):

| # | Entry | Node | Firm line(s) | Lister |
|---|---|---|---|---|
| 1 | e50 | roof_cover.flashing_m | R60 | code edges; model kinds if step 0 says so; lantern upstands model |
| 2 | e176 | drain.channel_m (slot drain) | R114 (expected-v2 X14) | model |
| 3 | e401 | san_anc.shower_screen_nr | R105 | model |
| 4 | e99 | wall_finish.plasterboard_finish | R67 R71 R72 | code (rooms) |
| 5 | e284 | floor_finish.timber_skirting_m | R110 | code (rooms) |
| 6 | e404 | wall_finish.plasterboard_extra_over (MR walls) | R68 | code (rooms) |
| 7 | e109 | ceiling.plasterboard_board | R74 R78 R79 | code (rooms) |
| 8 | e268 | wall_finish.paint_paint | R100 | code (rooms) |
| 9 | e269 | ceiling.paint_paint | R101 | code (rooms) |
| 10 | e89 | int_wall.stud_partition_insulation | R73 | code (wall runs) |

F-012 model-listed items: e50, e176, e401 (3).

**F-007** (the second job with an approved sheet; scored on the sheet W1.135 used). Its plans are raster (no
vectors), so under the raster rule (section 2) code holds no rooms, wall runs or roof edges there; only the
schedules are read by code.

| Entry | Node | Firm line(s) | Lister | Anchor on a raster plan |
|---|---|---|---|---|
| e161 | ext_window.board_m | R27 | code | schedule row (window schedule) |
| e142 | wall_finish.plasterboard_board | R18 R19 | model | room (a room label on its page) |
| e91 | heating.wet_ufh_m2 | R29 | model | room (a room label on its page) |
| e8 | low_floor.build_up_m2 | R4 | model | detail (the floor build-up) |
| e51 | int_wall.block | R12 R13 | model | dim (a printed wall length) or detail (the wall type); no wall run |
| e32 | ext_wall.brick | R14 | model | dim (a printed wall length) or detail (the wall type); no wall run |
| e107 | lighting.pendant_point_nr | R38 | model | page (symbols counted on the plan) |
| e160 | fnd.strip_m | R3 | model | dim or detail (the foundation section) |
| e140 | power.twin_socket_nr | R49 | model | page (symbols counted on the plan) |
| e136 | lighting.wall_light_nr | R42 | model | page (symbols counted on the plan) |

A node whose code kind anchors on a vector thing (a wall run, a room outline) has a second kind in the kinds file
for raster plans, anchored on what a raster scan holds (a printed dimension, a detail, a room label); the kind is
chosen per job by whether the scan has vectors. F-007: 1 code-listed, 9 model-listed.

| Step | Pass mark (per job) | Fail |
|---|---|---|
| 0. e50 by name | Before the run, a person writes e50's parts from the drawings: each roof edge by page and its two ends read off the roof plan, its kind (valley, apron, step ...), count; numbers and refs only, kept with the evidence on S3, never in git. **Edge match:** a hand edge matches a code edge when both are on the same page and each end is within **100 mm** (at full size) of the code edge's end. Pass: both runs list exactly the hand list's anchors (every hand edge matched once, no extra). **Kinds:** if code's edge type (valley, apron, step) matches the hand kind on every matched edge, those kinds stay code-listed; else they become model-listed (anchored on code's edges) before step 1 | stop |
| 1. Lists | the same anchor set in both runs: code-listed items on all (F-012 7 of 7, F-007 1 of 1); model-listed items on F-012 3 of 3, F-007 >= 8 of 9 | stop |
| 2. Measures | F-012: >= 6 of 10 items within 10% of the answer sheet in both runs; model-listed items within 10% on no fewer than the control on the same items; **e50 within 10% of 98 in both runs**. F-007 (nearly all model-listed): within 10% on no fewer items than the same-day control, in both runs | stop |
| 3. Noise | band differs run 1 vs run 2 on no more items than the control **and** on at most 1 of 10 | stop |

**Watch the question count.** "The model cites printed sources only" turns what it used to estimate into
questions, so a run can look steady (noise) while it measures less. The report gives the asked parts per item and
per run beside the accuracy mark; an asked part already counts as a miss there, so more questions lower the score,
not hide it.

Today, for reference: band noise on 8 of 22 F-012 finish lines (CODE-MEASURE); e50 at 88.5 / 55.0 against 98.
Fail on any step: no build; the ADR goes back to Florin with the result. Pass: build, then a rung (ADR 0033, 0036).
Thresholds: [rules register](rules-register.md), "Parts proof test".

## 6. The five questions (code guidelines) and the domain model

1. **Layer.** Stage: `extract/parts/` (load, list, measure, validate, export). Model tasks: `list_parts`,
   `measure_part` (typed, ADR 0064; `list_parts` takes model kinds only). Domain: part kinds, the rules as pure
   functions. Edge: `extract/parts/store.py`, the only module that opens SQLite (tmp file, rename, read only after).
2. **State and validator.** `parts.sqlite` (`run.schema` = `parts.v1`, `user_version` 1), owned by the parts
   stage; its validator `validate_parts` = the DB constraints first, then the named rules above. The exported
   `house.json` keeps its owner's validator (`validate_house`).
3. **Rules.** Section 3, and 2NF with 3NF by default (code guidelines section 6; three named exceptions); each
   with a test of known answer, first run at insert (constraints) or at the end of the stage (queries).
4. **Names.** `part`, `part kind`, `anchor`, `measure`, `term`, `factor`, `kind factor`, `parts store`: domain
   words, glossary rows. No version in a module name (`parts/`, not `house9`).
5. **One job each.** Store (SQLite I/O), list (code lists, model task), measure (code or task), validate (rules),
   export (house.json). `house8.py` gives up the measuring of an entry as a lump; it does not gain a job.

**Domain model.** Picture: [parts-domain.png](../img/parts-domain.png); source `architecture/img/parts-domain.mmd`.

```mermaid
classDiagram
    direction TB
    class Inventory {
        <<aggregate root: Job scope>>
        keyset.json, frozen, hash
    }
    class Entry {
        <<entity>>
        id, node, building, storey, type
    }
    class Drawings {
        <<context: Drawings>>
        things: pages, rooms, roof edges, rows
        sources: printed, code or assumed values
        stable ids from the scan, never the frame
    }
    class PartList {
        <<aggregate root: Measurement, NEW>>
        one entry's parts
        inv: 1..* parts; key = entry + anchor
        inv: anchor kind = the part kind's anchor kind
        inv: code lists code kinds, the model the rest
        inv: a part has one measure XOR one question
        inv: value = sign x count x sum of term products
        inv: nr, item: no terms; else 1..* terms
        inv: roles fit the unit: m 1, m2 2, m3 3 linear
        inv: every number read from a source or the kinds file
        inv: the model cites printed sources only
        inv: 2NF, 3NF by default; append only
        validate_parts()
    }
    class Part {
        <<entity>>
        kind, anchor, sign
        count + counted thing, size source
    }
    class Measure {
        <<value>>
        value, by model or code
    }
    class Term {
        <<value>>
        one product
    }
    class Factor {
        <<value>>
        role, source or plain factor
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
    class PartsStore {
        <<repository>>
        parts.sqlite, one per job run
        tmp then rename; read only after
    }
    class Draft {
        <<aggregate root: Take-off>>
    }
    Inventory "1" *-- "1..*" Entry
    PartList "1" --> "1" Entry : parts of
    PartList "1" *-- "1..*" Part
    Part "1" --> "1" Drawings : anchored on
    Part "1" *-- "0..1" Measure
    Part "1" *-- "0..1" Question
    Measure "1" *-- "0..*" Term
    Term "1" *-- "1..*" Factor
    Factor ..> Drawings : value from
    PartList ..> House : exported to
    PartsStore ..> PartList : stores
    House ..> Draft : published API v1.0.0
```

Parts sit in the **Measurement** context (4): a new aggregate `PartList` (one entry's parts, their measures, terms
and factors), upstream of the `House`, which becomes a view built from it. Anchors and factor values point into the
**Drawings** context (things with stable ids from the scan, and their values; never the model-built frame). Inventory stays the upstream supplier
(frozen, hash checked). The public API stays Measurement's published language, unchanged.

## 7. Review

The review loop (Florin, 16 Dec): each round is two commits, `W1.140: review round N: findings` (this section
only: the round's findings and verdict) and `W1.140: fix round N: <ids>` (the design fixes, and those ids marked
fixed here). Status per round: open, partly, fixed.

| Round | Verdict | Findings commit | Fix commit |
|---|---|---|---|
| 1 (database review, 16 Dec; Florin approved the list) | fix first | 2cf8710 | ba8d241 (before this loop) |
| 2 (second database review, 16 Dec; Florin approved N1 to N8) | fix first | 6c8c3fc | 4c3d875 (design, before this loop) and this commit (marks; finding 14 wording) |
| 3 (third database review, 16 Dec; Florin: fix everything, then a round 4) | fix first (one high) | 3881dcd | c09137b |
| 4 (fourth database review, 16 Dec; Florin: go) | fix first (one high, in the test text). Reviewer: "good enough for the proof test once R4-1 is fixed; another round adds no value" | 9a3d2db | this commit |

| Id | Finding (short) | Severity | Raised | R1 review | R1 fix | R2 review | R2 fix | R3 review | R3 fix | R4 review | R4 fix |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | part key not stable across runs; code should list parts it can | fix first | R1 | open | fixed | partly (N1, N2) | fixed | fixed | fixed | fixed | fixed |
| 2 | a girth of one object does not fit one product: add `term` | fix first | R1 | open | fixed | fixed | fixed | fixed | fixed | fixed | fixed |
| 3 | count-only items forced to have factors | fix first | R1 | open | fixed | fixed | fixed | fixed | fixed | fixed | fixed |
| 4 | proof test: marks, control, runs a side, second job | fix first | R1 | open | fixed | partly (N4) | fixed | fixed | fixed | fixed | fixed |
| 5 | `STRICT` tables; finite values under 1e6 | fix first | R1 | open | fixed | fixed | fixed | fixed | fixed | fixed | fixed |
| 6 | compare: asked vs measured, `abs()`, input hashes | fix first | R1 | open | fixed | fixed | fixed | fixed | fixed | fixed | fixed |
| 7 | 3NF: one source one value, room table, storey, run status | fix first | R1 | open | fixed | partly (N2: room column) | fixed | fixed | fixed | fixed | fixed |
| 8 | append only | fix first | R1 | open | fixed | partly (N5: INSERT OR REPLACE) | fixed | fixed | fixed | fixed | fixed |
| 9 | rule `roles_fit_the_unit` | fix first | R1 | open | fixed | partly (units kg, t, week) | fixed: kg, t a question; week count-only or a question | fixed | fixed | fixed | fixed |
| 10 | pitch as drawn; plain factors from the kinds file | fix first | R1 | open | fixed | partly (N6) | fixed | fixed | fixed | fixed | fixed |
| 11 | run provenance; `application_id`, `user_version`; integrity rules | fix first | R1 | open | fixed | fixed | fixed | fixed | fixed | fixed | fixed |
| 12 | reruns and crashes: tmp file, transactions, read only after | fix first | R1 | open | fixed | partly (N8) | fixed | fixed | fixed | fixed | fixed |
| 13 | NRM 1 `also` second quantity | fix first | R1 | open | fixed (out of scope for v1) | fixed | fixed | fixed | fixed | fixed | fixed |
| 14 | named exception 1 (`measure.value`) is fine; use a relative tolerance and compute the value in one function only | fix first | R1 | open | fixed | fixed | fixed | fixed | fixed | fixed | fixed |
| N1 | roof edge id from scan vectors only, ends ordered; frame hash if the frame feeds a source; step 0 shows code tells edge kinds apart | blocker | R2 | - | - | open | fixed: frame feeds nothing; CHECK ordered ends; step 0 kinds test | fixed | fixed | fixed | fixed |
| N2 | one anchor per thing: split `thing` from `source`; drop `room_id` | fix first | R2 | - | - | open | fixed: `thing` + `source` | fixed | fixed | fixed | fixed |
| N3 | the model cites printed sources only; a length never cites an assumption | fix first | R2 | - | - | open | fixed: `source.origin`, `model_cites_printed`, trigger | fixed | fixed | fixed | fixed |
| N4 | proof test: model-listed marks, e50 within 10% of 98, noise vs control, edge match tolerance | blocker | R2 | - | - | open | fixed: section 5 | fixed | fixed | fixed | fixed |
| N5 | `recursive_triggers` on; INSERT OR REPLACE refused | fix first | R2 | - | - | open | fixed (tested) | fixed | fixed | fixed | fixed |
| N6 | a plain factor of the part's own kind; `required` checked | fix first | R2 | - | - | open | fixed: trigger, `required_kind_factors_used` | fixed | fixed | fixed | fixed |
| N7 | a `page` thing kind, used only by the `unknown` part | fix first | R2 | - | - | open | fixed: CHECK on `part_kind` | fixed | fixed | fixed | fixed |
| N8 | per-part rules inside each answer's transaction | fix first | R2 | - | - | open | fixed: "Runs" column | fixed | fixed | fixed | fixed |
| R3-1 | a count needs a value row (caused by N2): a counted detail had to get an invented value; count should name the thing counted | high | R3 | - | - | - | - | open | fixed: `count_thing` (a thing, not a value row); exception 2 reworded | fixed | fixed |
| P3-1 | an assumption's value may carry origin printed | note | R3 | - | - | - | - | open | fixed: origin `assumed`; `source_field` trigger | fixed | fixed |
| P3-2 | `source.field` free text: no list per thing kind | note | R3 | - | - | - | - | open | fixed: `source_field` table and trigger | fixed | fixed |
| P3-3 | a raster sheet (no vectors) gives no roof edges: say what happens to those parts | note | R3 | - | - | - | - | open | fixed: section 2, raster sheets | partly (R4-1: F-007 listers under the raster rule) | fixed (with R4-1) |
| P3-4 | compare: "asked in both" is not a difference | note | R3 | - | - | - | - | open | fixed: compare filters it, lists it apart | fixed | fixed |
| P3-5 | table comment: an assumption thing is not "from the scan only" | note | R3 | - | - | - | - | open | fixed: comment and table row | fixed | fixed |
| P3-6 | proof test: watch the question count ("printed only" raises it) in the accuracy mark | note | R3 | - | - | - | - | open | fixed: section 5, question count | fixed | fixed |
| R4-1 | proof test text: F-007 listers ignore the raster rule (e142 e91 e8 cannot be code-listed; e51 e32 anchors need checking); marks and control to match | high | R4 | - | - | - | - | - | - | open | fixed: F-007 listers and anchors under the raster rule; marks 1 of 1, >= 8 of 9; F-007 accuracy vs the control |
| P4-1 | `part_count_thing` refuses a single item counted on itself (a roof edge, wall run or room) | note | R4 | - | - | - | - | - | - | open | fixed: a single item counted on itself (count 1, own anchor) |
| P4-2 | `source_field` takes inserts after its seed rows | note | R4 | - | - | - | - | - | - | open | fixed: trigger `source_field_fixed` |
| P4-3 | `model_cites_printed` wording; an assumption may be a size source of a measured part | note | R4 | - | - | - | - | - | - | open | fixed: rule reworded; trigger `measure_size_not_assumed` |

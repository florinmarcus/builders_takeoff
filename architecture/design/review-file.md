# Review file v0

> Where am I: [map](../README.md) → plugin side → **this page**.

The file a draft take-off lives in (W1.7, [ADR 0004](../../decisions/0004-review-file-and-two-steps.md)). JSON is the
source of truth. Plain code checks it and makes the views. No model on any server.

```mermaid
flowchart LR
    s1["Step 1<br/>(Claude reads drawings)"] --> v1[("review.v1.json")]
    v1 --> s2["Step 2<br/>(with the builder)"] --> v2[("review.v2.json, v3 ...")]
    v1 & v2 --> chk{"check<br/>schema + rules<br/>+ versions"}
    chk -- ok --> xl["review.xlsx<br/>the estimator's file,<br/>one tab per section"]
    chk -- ok --> md["review.md<br/>for reading"]
    chk -- ok --> csv["review.csv<br/>flat list, rate blank"]
    chk -- not ok --> err["list of problems,<br/>plain English"]
```

## Where the check runs (W1.5a, ADR 0006)

```mermaid
flowchart LR
    sch[("review.schema.v0.json<br/>the contract")] --> sp["takeoff/schema.py<br/>reads the schema,<br/>standard library only"]
    sp --> rv["takeoff/review.py<br/>schema, then the rules"]
    rv --> app["Claude app sandbox<br/>a copy in each skill that runs it:<br/>review-check, draft-takeoff,<br/>review-takeoff, planning-takeoff<br/>(kept the same by a test)"]
    rv --> srv["council connector server<br/>(planning-harvest), via takeoff.api"]
    rv --> ci["our checks<br/>pytest, with no site-packages"]
```

- No third-party packages. `takeoff/schema.py` knows only the schema keywords we use. A new keyword is refused,
  not skipped, until the code learns it.
- A table of bad cases in `tests/test_review_stdlib.py` says which ones the schema rejects. The plain code must
  agree on every case, and so must `jsonschema` when it happens to be installed (it is not a dependency).
- Runtime kit: `plugin/skills/review-check/` runs the check on the example inside the Claude app and prints `ok`
  or the problems. Steps for a person: its `TRY-IT.md`. After changing `takeoff/`, refresh the copy with
  `python plugin/skills/review-check/run_check.py --sync` (a test fails until you do). In the kit the example
  files are named `rear-extension.vN.json`, because the commit gate keeps `review.v*.json` to `examples/` and
  `tests/`; the runner reads them under their `review.vN.json` names.
- Self-contained skills (W1.19): `draft-takeoff`, `review-takeoff` and `planning-takeoff` (W1.27) carry their own
  copy of the core too (and `draft-takeoff` and `planning-takeoff` their own `run_check.py`; `draft-takeoff` an
  example), so each skill runs when uploaded alone. `--sync` refreshes
  every copy; a test runs each skill folder copied alone to a temporary folder.

## The public API (W1.24, ADR 0013)

Other code (planning-harvest's council connector) imports only `takeoff.api`, from a pinned wheel. Dict in, dict or
text out: no files, no network, no plugin. `tests/test_public_api.py` pins each name, signature and return shape to
the version in `pyproject.toml`; changes are listed in [CHANGELOG.md](../../CHANGELOG.md).

```mermaid
flowchart LR
    doc[("review dict")] --> v["validate(review)<br/>list of problems"]
    doc --> fa["floor_area(review)<br/>m2, GEA or GIA, floors:<br/>level, m2, basis, source, confidence"]
    doc --> su["summary(review)<br/>per section: status, lines,<br/>open questions, confidence"]
    k["SCHEMA_VERSION, READS<br/>(review.v0)"]
    r["RULES<br/>one entry per section,<br/>our words, NRM 1 numbers"]
    subgraph api["takeoff.api (public)"]
      v & fa & su & k & r
    end
    files["takeoff.files<br/>load, versions, check_folder, latest<br/>(our tools only)"] --> doc
```

- `floor_area` reads the latest version after builder changes. Ground floor: the first standing `m2` line in
  `ground_floor`. Upper floors: each standing `m2` line in `frame_upper_floors` (`upper`, `upper 2` ...). `None`
  with no ground floor line or a review that is not valid. Basis: written (dimensioned, builder), scaled, or
  derived (anything else). Source: the line's main drawing, as its printed number, and page; `None` for a figure
  with no drawing. Confidence: the section's weakest dimension.
- `measure` is `GIA` only when every floor line's how-measured text says internal, net of walls, or GIA ("internal
  walls" does not count). Otherwise `GEA`. A GEA is never converted.
- `summary` returns `None` for a review that is not valid. `lines` counts lines not removed; `confidence` is
  `None` for a section that does not apply.
- The file helpers moved to `takeoff.files`; `from takeoff.review import check_folder` still works.

## The house-quantities API (W1.34, ADR 0060)

builders_estimate reads our house quantities through `takeoff.quantities` only, pinned to a tag `api-vX.Y.Z`
(today `api-v1.0.0`). Standard library only, in the wheel. `tests/test_public_api.py` pins its names, signatures and
fields under `API_VERSION`. The internal `extract.query` is the same `query` function.

```mermaid
flowchart LR
    ks[("keyset.json<br/>frozen, keyset.v2")] & h[("house.json<br/>house-results.v1")] --> L["load(keyset, house,<br/>dictionary=, transcripts=)"]
    L --> c{"schemas known? pair hash?<br/>key set unedited? numbers?<br/>storeys add up to the building?"}
    c -- no --> e["HouseError(problems)"]
    c -- yes --> H["House"]
    H --> le["list_entries()<br/>node, unit, outcome, result, measured_at,<br/>building_total, type: codes, page,<br/>drawing_no, revision, title_block"]
    H --> st["storeys()<br/>id, name (read or null), buildings"]
    H --> ro["rows(node=, type_code=, storey=,<br/>building=, kind=, layer=)<br/>rows + questions"]
    H --> q["query(node, ...)<br/>totals summed up"]
```

| Call | Gives |
|---|---|
| `load(keyset, house, dictionary=None, transcripts=None, strict=True)` | a `House`, or `HouseError` with every problem |
| `House(keyset_dict, house_dict, dictionary=None, sheets=None, strict=True)` | the same from dicts |
| `list_entries()` | per key set entry: `id, node, group, element, unit, outcome, result, measured_at, measured_at_from, buildings, storeys, rooms, building_total, type {codes, status, label, page, drawing_no, revision, title_block}` |
| `storeys()` | the storeys the quantities use, in building order: `id, name, buildings` |
| `rows(node=, type_code=, storey=, building=, kind=, layer=)` | `{"rows": [...], "questions": [...]}`; a row: `id, entry, node, group, element, type_codes, kind, unit, value, building, storey, room, layer, expr, basis, assumptions, checks, questions, sources [{ref, page, drawing_no, revision}]` |
| `query(node, ..., strict=False)` | `extract.query`'s answer: outcome, total, `by_building`, `by_storey`, `by_room`, sources, questions |
| `API_VERSION`, `HOUSE_READS`, `KEYSET_READS`, `KINDS`, `STOREYS`, `WHOLE_BUILDING` | `1.0.0`; `("house-results.v1",)`; `("keyset.v2",)`; the four kinds; storey ids in order; `"all"` |

- **The pair.** The house records the key set's output hash it measured (`house.keyset.output`). The loader
  recomputes the key set's hash (a hand edit fails) and refuses a house that measured another key set. On the 35
  real v13 houses (13 Dec) it refused 4: rung v13d's folders hold a key set version beside a house that measured
  another (P145).
- **Schemas.** A house schema not in `HOUSE_READS`, or a key set schema not in `KEYSET_READS`, is refused, as
  `takeoff.api.validate` refuses a review schema not in `READS`.
- **measured_at** (decision 1): from the dictionary node the entry is on (the `dictionary` file given, or the repo's
  `dictionary.v2.json` when its hash is the key set's); else the one the house wrote on the result (house8
  `stamp_results`, from 13 Dec); else read off the quantities. `measured_at_from` says which.
- **Type codes** (decision 2): the codes as printed, the key set's `page` (our P-id), and `drawing_no` and
  `revision` from that page's title block when the scan read them (`transcripts=`). Not read: both `None` and
  `title_block: "not read"`, never the page id in place of a drawing number. The title block is free text today,
  so about 77% of pages are read (P144).
- **storeys()** (decision 3): ids as the quantities use them; `name` as the key set names it, `None` when not read.
  The whole building is not a storey.
- **Whole building** (decision 4): `storey` is `None` in every row and entry. The files say `all`; the loader maps
  it. To select whole-building rows, pass `storey=WHOLE_BUILDING`. A line with no storey means the whole building
  (ADR 0059): an entry with a whole-building quantity beside storey quantities is compared with their sum and
  refused, equal (the same work twice) or not.
- **Building total** (decision 5): computed per entry, building and layer (`building_total`); per-storey values must
  add up to it, and it must equal the `building_total` house8 now stores on each result; otherwise `HouseError`.
- **Numbers** (decision 6): `value` is the house's computed value; when missing, its `expr` worked out if it is a
  plain sum (numbers, `+ - * /`, brackets). Otherwise the loader raises, naming the entry: never a silent drop.
  `query(..., strict=True)` raises the same way; its default still leaves such a value out (0 of 10,993 quantities on
  the 35 v13 houses, 13 Dec).
- **kind** is the row's outcome: `measured`; `assumed` (it cites a house assumption: a guess, AGENTS rule 4);
  `check` (a code question stands on its entry: the figure stays, an estimator checks it); `question` (no quantity:
  one row per entry, `value` None, its question ids). On the 35 v13 houses: 7,929 measured, 416 assumed, 700
  check, 1,174 question rows.
- **layer** filters by the quantity's layer (`whole`, `finish`, `paint`, `board` ...).
- **Questions come back beside the rows:** the key set's and the house's, on the entries the rows come from.
- **Release tags** (ADR 0060): `api-vMAJOR.MINOR.PATCH` on the merge commit, set by the coordinator after merge.
  Major: a name, signature or field removed or changed, or a schema dropped from `*_READS`. Minor: something
  added. Patch: a fix. Apart from the wheel's `vX.Y.Z`.

## What is in the file

```mermaid
flowchart TB
    f["review.vN.json"] --> h["header: job, drawings<br/>(file, sha256, pages, number,<br/>revision, scale, scale checked)"]
    f --> sp["header: specifications, optional<br/>(id S1.., file, title, revision,<br/>pages, sha256)"]
    f --> s["15 sections, fixed, in build order"]
    f --> q["questions, with answers"]
    s --> st["status: applies, or not applicable + reason"]
    s --> c["confidence: drawings, dimensions,<br/>specification, consistency<br/>(good / partial / missing + reason)"]
    s --> l["lines: ref, description, quantity, unit,<br/>source (drawing, page, how measured, basis,<br/>also: other drawings and pages),<br/>NRM 1 code (optional),<br/>spec_ref: spec, page, clause (optional)"]
    l --> ch["builder changes:<br/>version, field, was, now, why"]
```

- Schema: [takeoff/review.schema.v0.json](../../takeoff/review.schema.v0.json). Code: [takeoff/](../../takeoff/).
- Example (a made-up rear extension): [examples/rear-extension/](../../examples/rear-extension/).

## Rules the code checks, beyond the schema

1. The 15 sections are all there, in build order, each once.
2. "Not applicable" has a reason and no lines. "Applies" has confidence on all four dimensions.
3. A section that applies but has no lines must have a question.
4. Line refs are unique. Every line points to a drawing in the header, with a page that the drawing has.
   A line whose figures come from more than one drawing lists the others in `also` (drawing and page), each
   checked the same way (W1.19). The main drawing is the one measured from; `also` needs a main drawing.
   Each drawing names its `file`, its `sha256` and its number of `pages`, so anyone can find the same sheet and
   know it is the same file (source tracing, [ADR 0005](../../decisions/0005-team-and-review-loop.md) section 5).
5. **Basis** says how a quantity was found: `dimensioned` (written on the drawing), `scaled`, `counted`,
   `assumed` (a guess), `provisional` (a provisional sum), `builder` (said by the builder in step 2). Provisional
   and builder lines need no drawing.
6. A guess (`assumed`) must have a question on that line. So does a quantity scaled from a drawing whose scale was
   not checked. Nothing may be `scaled` from a drawing marked `no_scale` or `do_not_scale`: that is an error even
   with a question. Use `assumed`, with a question.
7. Step 1 writes version 1. Builder lines, changes, notes and answers belong to version 2 or later.
   A builder may change a line's description, quantity, unit, how measured, basis, or remove it. Nothing else
   changes in v0 (parking lot P6).
8. Each change's "was" equals the value before it. Values after changes keep their type (quantity a number, unit
   from the list).
9. Specifications (ADR 0024) are optional, so older files stay valid. Each has an id `S1`, `S2` ..., unique. A line's
   optional `spec_ref` (`{"spec": "S1", "page": 3, "clause": "F10/120"}`) must name a specification in the header,
   with a page that it has. It says where the description's specification comes from; it is never a quantity's
   source.

## Versions

```mermaid
flowchart LR
    a[("vN")] --> cmp{"vN+1 compared to vN"}
    b[("vN+1")] --> cmp
    cmp --> r1["every earlier value unchanged"]
    cmp --> r2["lists only grow at the end:<br/>lines, changes, notes, questions, answers"]
    cmp --> r3["new items carry version N+1"]
    cmp --> r4["version = N + 1, same job"]
```

Only `version`, `saved_at` and `made_by` may differ at the top. Files are named `review.v1.json`, `review.v2.json`.
The check runs on the whole folder: versions 1..N, no gaps.

## Commands

```
python -m takeoff check  examples/rear-extension          # all versions valid and append-only
python -m takeoff markdown examples/rear-extension > review.md
python -m takeoff csv      examples/rear-extension > review.csv
python -m takeoff xlsx     examples/rear-extension > review.xlsx
```

Step 2 writes the next version with `takeoff/step2.py` ([review-takeoff.md](review-takeoff.md)).

The views use the latest version. Removed lines are struck out in Markdown and left out of the CSV and the workbook.
review.md and review.csv hide the NRM 1 code (ADR 0004); the workbook shows it, for the estimator (ADR 0023).

## The workbook (review.xlsx, ADR 0023)

```mermaid
flowchart LR
    doc[("latest review.vN.json")] --> tx["views.to_xlsx<br/>zipfile + XML,<br/>standard library only"]
    tx --> s["Summary<br/>job, drawings + scale check,<br/>specifications,<br/>lines and open questions per section"]
    tx --> t["one tab per section that applies<br/>'2 Demolition and openings' ..."]
    tx --> q["Questions<br/>open ones, with section and line"]
    tx --> na["Not applicable<br/>section and reason"]
```

- Section tab columns: Ref, Description, Specification, Quantity, Unit, Basis, Drawing, Page, How measured, NRM 1
  code, Question. Specification is the line's `spec_ref` as text ("SP-01 Specification rev C, p3, F10/120"; ADR 0024).
- The Summary lists the specifications (or says there is none). review.md has a "Specifications used" table and,
  when the file lists specifications, a Specification column.
- Quantities are number cells. Text is inline strings. Header row bold and frozen. Description and How measured wrap.
- Tab names: section number and title, at most 31 characters, no `[]:*?/\`.
- Never a price: no rate or price column, no formulas. Same review, same bytes.
- Checked by `tests/test_xlsx.py` (read back with the evals importer's reader) and opened in Excel once by hand.

Shortcuts are in the [parking lot](../../requirements/parking-lot.md) (P5 to P11).

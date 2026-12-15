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

## The house-quantities API (W1.34, ADR 0062)

builders_estimate reads our house quantities through `takeoff.quantities` only, pinned to a tag `takeoff-house-api-vX.Y.Z`
(today `takeoff-house-api-v1.0.0`); `tests/test_public_api.py` pins it. `extract.query` is the same `query`.

```mermaid
flowchart LR
    ks[("keyset.json<br/>frozen, keyset.v2")] & h[("house.json<br/>house-results.v1")] --> L["load(keyset, house,<br/>dictionary=, transcripts=)"]
    L --> c{"schemas in *_READS?<br/>inventory hash = the one the house measured?<br/>inventory unedited? every value a number?<br/>storeys add up to the building total?"}
    c -- no --> e["HouseError(problems)<br/>each names its entry"]
    c -- yes --> H["House"]
    H --> le["list_entries()"] & st["storeys()"] & ro["rows(node=, type_code=, storey=,<br/>building=, kind=, layer=)<br/>rows + questions beside them"] & q["query(node, ...)<br/>totals"]
```

```mermaid
flowchart LR
    subgraph fields["how a field is filled"]
        ma["measured_at"] --> m1["dictionary node"] -. "else" .-> m2["house result<br/>(house8 stamps it)"] -. "else" .-> m3["read off the quantities"]
        dn["drawing_no, revision"] --> t1["the page's title block<br/>(transcripts=)"] -. "not read" .-> t2["None, title_block: not read<br/>never the page id"]
        sy["storey"] --> s1["files say all"] --> s2["API says None<br/>select with storey=WHOLE_BUILDING"]
        kd["kind"] --> k1{"row cites an assumption?"} -- yes --> ka["assumed"]
        k1 -- no --> k2{"code question on its entry?"} -- yes --> kc["check"]
        k2 -- no --> km["measured"]
        kq["entry with no quantity"] --> kqq["question (value None)"]
    end
```

| Call | Gives |
|---|---|
| `load(keyset, house, dictionary=None, transcripts=None, strict=True)` | a `House`, or `HouseError` with every problem |
| `House(keyset_dict, house_dict, dictionary=None, sheets=None, strict=True)` | the same from dicts |
| `list_entries()` | `id, node, group, element, unit, outcome, result, measured_at, measured_at_from, buildings, storeys, rooms, building_total, type {codes, status, label, page, drawing_no, revision, title_block}` |
| `storeys()` | `id, name` (as read, else None), `buildings`; the whole building is not a storey |
| `rows(...)` | `{"rows", "questions"}`; a row: `id, entry, node, group, element, type_codes, kind, unit, value, building, storey, room, layer, expr, basis, assumptions, checks, questions, sources [{ref, page, drawing_no, revision}]` |
| `query(node, ..., strict=False)` | outcome, total, `by_building`, `by_storey`, `by_room`, sources, questions; `strict=True` raises on a value that is not a number |
| `API_VERSION`, `HOUSE_READS`, `KEYSET_READS`, `KINDS`, `STOREYS`, `WHOLE_BUILDING` | `1.0.0`; `("house-results.v1",)`; `("keyset.v2",)`; the four kinds; storey ids in order; `"all"` |

| Rule | |
|---|---|
| Whole building (ADR 0059) | a whole-building quantity beside storey quantities of the same entry is refused, equal (counted twice) or not |
| Building total | per entry, building and layer; storeys add up to it; equal to the `building_total` house8 stores |
| Numbers | `value`, else a plain sum in `expr` (`+ - * /`, brackets); else `HouseError` naming the entry |
| Tags (ADR 0062) | `takeoff-house-api-vMAJOR.MINOR.PATCH`, set by the coordinator after merge; major: a name, field or schema removed or changed; minor: added; patch: a fix. Apart from the wheel's `vX.Y.Z` |
| Pieces on one key | several quantities may share (entry, building, storey, room, layer) on purpose, one per measured piece (two walls of one type in one room); each has its own `id` (`eN.qM`), stable for one house file (the loader's hash pins it), not across rebuilds. Sums add them; a draft line cites each by `id` |
| Real files | checked on the 35 v13 houses: experiment E83; parking lot P150 (title blocks), P151 (mismatched pairs) |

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

## From a house-route draft (W1.42, ADR 0070)

`extract/review_file.py` turns draft v13 into `review.v1.json`: an anti-corruption layer from Take-off to Review
file ([domain model](domain-model.md)). Plain code, no model, no schema change. Its one validator is this file's
check: a file that fails it is never written; a draft whose key check failed is refused.

```mermaid
flowchart LR
    d[("OUT/draft13/draft.json")] --> t["translate<br/>(pure)"]
    p[("OUT/pages.json<br/>OUT/transcripts/ (title block cards)")] --> t
    h[("house.json<br/>frame figures FRn")] -.-> t
    t --> v{"takeoff.review.validate"}
    v -- ok --> f[("OUT/review/review.v1.json")]
    v -- fails --> x["refused, exit 2"]
```

```
python -m extract.review_file OUT --job F-0xx [--to DIR] [--date YYYY-MM-DD]
```

| Draft | Review file |
|---|---|
| line with a quantity and a cited page | a line: `ref` = section number . k, `description`, `quantity`, `unit`, `nrm1_code` = the section's code |
| line with no quantity (item, or not measured) | a question in its section: "No quantity for: ..." with why; its own questions beside it |
| quantity whose sources cite no drawing page | a question: "Measured X for: ... No drawing page is cited (working) ..." (rule 4) |
| total row | left out: its parts are the lines |
| `section` (NRM 1 code) | section by `GROUP_SECTION` (every dictionary group; agrees with `nrm1-map.v1.json`); insulation layer of 1.1.3, 2.2.1, 2.3.2, 2.5.1, 2.7.1 -> Insulation; unknown code raises |
| `sources[].refs` | main drawing = first cited page (the line's own refs before its frame figures'); other pages in `also` |
| `sources[]` id, working, refs; `assumptions`; type status, codes, label; `line_id`; node | `how_measured`, as text (no field of its own) |
| flag `assumed` | basis `assumed`, a question on the line (each assumption, else a general one); `[assumed: ...]` stays in the description |
| ref RS-, OL-, WR-, RP- (measured by code off the sheet) | basis `scaled`; a question while the scale is not checked; `assumed` with a question on a no-scale sheet |
| unit `nr`; else | basis `counted`; else `dimensioned` |
| unit `kg` | `t`, divided by 1000, said in `how_measured`; any other unit off the list (week) refuses |
| line questions | questions on that line |
| draft questions | on `line_id`, else the entry's first line, else the writer node's section, else Provisional sums, exclusions and assumptions (job wide; Florin, 14 Dec: they stay there for now, P167) |
| pages | one header drawing per sheet: file, sha256, pages, and number, title, revision, scale from the transcript's title block card ("not read", "-", "none" when not printed) |
| scale | `do_not_scale` / `no_scale` from the card; `checked` where room sizes (RS-) were made (the bar agrees); else `not_checked` |
| no field | `confidence` per section by fixed rules: drawings (lines on a cited sheet), dimensions (lines with a quantity, guesses), specification (confirmed types), consistency (the key check passed) |
| writer problems | printed by the command, not in the file |

Not carried yet (parking lot P167): `spec_ref` from `specs.json`, the ruler's scale check, the job's title (the id
is used). Wired (W1.50): `extract.route` runs it after draft v13 and stops with exit 7 when it refuses
([the route end to end](extract.md#the-route-end-to-end-w150)); the plugin does not run the route yet (P164). Tests: `tests/test_review_file_from_draft.py` (tech golden L3,
L3B replay drafts; every quantity keeps its source, every question kept, a guess stays marked).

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

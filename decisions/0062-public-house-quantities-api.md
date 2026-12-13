# 0062. A public house-quantities API, versioned by takeoff-house-api-v tags

Date: 2026-12-13. Status: **accepted** (13 Dec, Florin; the first tag `takeoff-house-api-v1.0.0` on 4f1f2e7). Builds on ADR 0013 (the take-off core as a library), ADR 0057 (key set before
house), ADR 0058 (house v8), ADR 0059 (a line with no storey).

## Context

- builders_estimate (a client repo) prices our drafts and pins our `main` read-only. To get house quantities it
  reached into `extract/`: `extract.query`, the raw `keyset.json` and `house.json`. Any refactor there breaks it.
- It asked for one stable surface: load the frozen key set and its house as one checked pair, list the entries, the
  storeys, and every measured quantity as a number with its sources.
- `extract/` is laptop code with heavy dependencies (pymupdf, opencv). The wheel (`builders-takeoff-core`) ships only
  `takeoff/`, standard library only (ADR 0013).

## Decision

```mermaid
flowchart LR
    ks[("keyset.json<br/>keyset.v2, frozen")] --> L["takeoff.quantities.load()"]
    h[("house.json<br/>house-results.v1")] --> L
    d[("dictionary (optional)<br/>measured_at")] -.-> L
    t[("transcripts (optional)<br/>sheet, revision")] -.-> L
    L --> c{"checks"}
    c -- "unknown schema, pair hash differs,<br/>key set edited, storeys do not add up" --> x["HouseError"]
    c -- pass --> H["House"]
    H --> le["list_entries()"] & st["storeys()"] & ro["rows(node, type_code,<br/>storey, building, kind, layer)"] & q["query(node, ...)"]
    q -. "same function" .- eq["extract.query (internal name)"]
```

1. **A public module beside `takeoff.api`:** `takeoff.quantities`, standard library only, in the wheel. Its names are
   pinned in `tests/test_public_api.py` under its own `API_VERSION` (1.0.0). `takeoff.api` is unchanged: it stays
   dict in, dict out, no files; the house API's `load` reads files, so it lives apart.
2. **One implementation of `query`.** The function moves into `takeoff.quantities`; `extract.query` imports it and
   keeps its command line. Its output does not change.
3. **One loader, checked.** `load(keyset, house, dictionary=None, transcripts=None)` refuses with `HouseError`:
   - a house schema not in `HOUSE_READS` (`house-results.v1`) or a key set schema not in `KEYSET_READS`
     (`keyset.v2`), as `takeoff.api` refuses an unknown review schema;
   - a key set whose output hash does not match its content (edited after freeze);
   - a pair where the house's `keyset.output` is not the key set's output hash;
   - a dictionary whose hash is not the key set's;
   - quantities that do not add up: a value that is not a number (nor a plain sum), named by its entry; a storey
     outside the enum; a room with no storey; storeys that do not add up to the building total of their entry,
     building and layer; a building total unlike the one the house stored.
   `strict=False` keeps the object and lists the problems instead.
4a. **builders_estimate's six decisions (coordinator, 13 Dec):** `measured_at` per entry from the dictionary node,
   and written by code on each house result; type codes with page, `drawing_no` and `revision` from the title block,
   or `None` and `"not read"`; storey names as read, else `None`; the whole building is `storey None` (files keep
   `all`); the building total computed, checked, and stored on each result by code (`building_total`); a value that is
   not a number raises, and `extract.query` gets a `strict` flag (default unchanged: 0 drops on 35 v13 houses).
   `kind` is the row's outcome: measured, assumed (cites an assumption, rule 4), check (a code question on its
   entry), question; `layer=` is its own filter.
4. **A line with no storey means the whole building** (ADR 0059's direction). Storey `all` is the whole building.
   An entry that has a whole-building quantity beside storey quantities, in one building and layer, is compared
   with their sum, and refused either way: equal is the same work counted twice; different does not agree. No real
   house has one today (F-007, F-008, F-011, F-012 runs: 0).
5. **Version and tags.** `API_VERSION` is semantic:
   - major: a name, signature or field removed or changed in meaning, or a schema dropped from `*_READS`;
   - minor: a name, a field or a read schema added;
   - patch: a fix with the same surface.
   Each version merged to `main` gets the git tag `takeoff-house-api-vX.Y.Z` on that merge commit, set by the coordinator after
   the merge (no worker session creates or pushes tags; the push gate forbids it). The first is `takeoff-house-api-v1.0.0`, on 4f1f2e7.
   These tags are apart from the wheel's `vX.Y.Z` (ADR 0013): the wheel's version moves only with a wheel release,
   and lists the house API in `CHANGELOG.md` when it ships.
6. builders_estimate pins a tag, not `main`, and imports only `takeoff.quantities` names.

## Consequences

- `extract/` can change freely; a change to what the house file holds must keep `house-results.v1` readable, or add
  `house-results.v2` to `HOUSE_READS` first.
- Sheet and revision come from the transcripts' title-block lines, which a model wrote in free text: today they
  are found for about 77% of pages (13 Dec, 1,243 transcripts). The rest is `None`, never a guess (parking lot P150).
- `measured_at` comes from the dictionary the key set was built on. Without it (an old dictionary, the wheel alone),
  it is read off the quantities and `measured_at_from` says `quantities`.

## Options considered

- **Add the names to `takeoff.api`.** Rejected: `takeoff.api` never reads files (ADR 0013 section 3), and it would tie
  the house API's version to the review schema's.
- **Keep it in `extract/`.** Rejected: not in the wheel, and pulls in the laptop's dependencies.
- **Tags `vX.Y.Z` for both.** Rejected: one number for two surfaces moves when either changes.

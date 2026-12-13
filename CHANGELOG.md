# Changelog

The take-off core, distribution `builders-takeoff-core`, package `takeoff` ([ADR 0013](decisions/0013-takeoff-core-as-a-library.md)).
Semantic versioning; in 0.x a breaking change bumps the minor number. **Breaking** marks one. **Output** marks any
change to what `floor_area` or `summary` return, even within 0.x.

## Unreleased

- `takeoff.quantities` (W1.34, ADR 0062): the public house-quantities API, its own version `API_VERSION` 1.0.0,
  tagged `takeoff-house-api-v1.0.0`. `load` a frozen key set and its house as one checked pair; `list_entries`, `storeys`, `rows`,
  `query`. `takeoff.api` is unchanged.

- `takeoff.loop` and `takeoff/prompts/` (W2.7): the take-off loop, run as `python -m takeoff.loop`. Not public
  API; `takeoff.api` is unchanged.

## 0.1.0 (2026-12-02)

First version of the public API, `takeoff.api` (W1.24).

- `validate(review)`: problems in plain English; empty means valid.
- `floor_area(review)`: **output** (new). Ground floor and upper floors from the latest version, after builder
  changes; total, `GEA` or `GIA`, and per floor its basis, drawing and page, and confidence.
- `summary(review)`: **output** (new). Per section: status, lines standing, open questions, confidence.
- `SCHEMA_VERSION` is `review.v0`; `READS` is `("review.v0",)`.
- `RULES` v0: today's rules from the draft-takeoff skill, one entry per section, our own words, NRM 1 section
  numbers only.
- The file helpers (`load`, `versions`, `check_folder`, `latest`) move to `takeoff.files`. Not public. The old
  imports from `takeoff.review` still work.

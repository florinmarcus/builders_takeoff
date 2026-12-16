# 0091. The scan builds pieces of the building, with facts per page

Date: 2026-12-16. Status: **proposed** (Florin's walk-through, 16 Dec 2026; manager's note W1.144). Design:
[pieces](../architecture/design/pieces.md). Touches [ADR 0090](0090-parts-stage-in-sqlite.md) (its `thing` table).

## Context

The scan stores each page as loose lists (dimensions, tags, rooms, specs) with no links between them. The model
joins them later, differently each run (F-012 flashing 89 m vs 55 m, answer 98 m). ADR 0090's tables also have no
place for specs or tags.

## Decision (proposed)

The scan records building **pieces**, in two families: **spaces** (rooms; they hold finishes) and **elements**
(wall runs, openings, floors, roof slopes and edges, foundations, stairs, fittings, services, drains, external works),
plus a fixed set of "not a piece" (title block, general note, site, legend, revisions). Each piece keeps one id across
pages; each page adds facts with its page as source. A thing that fits nothing is `unknown` plus a question.
Words: item (was entry), dim (was part), squaring (was house).

## Before accepting

W1.143 shows the split holds on every job, with numbers: share of items per family, misfits, cross-page matches.
Then ADR 0090's SQLite design is redone on pieces and facts, and the proof test runs on that.

## Consequences

The scan and the inventory change; the house becomes squaring of stored dims. Dictionary, NRM rules, scoring,
checks and the house API stay. The W1.141 proof test waits.

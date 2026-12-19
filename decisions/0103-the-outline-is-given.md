# 0103. The storey's outline is given; the core no longer decides what the building is

Date: 2026-12-18. Status: **proposed** (Florin's go, relayed by the manager, 18 Dec; Florin merges the PR: it
changes `bim/reader/core/`). Brief W1.180 (its second part).

Fixes for one drawing kept moving others because the core decided which lines are the building (largest group,
outer ring, walk, clash ranking). Florin: stop designing how to find the outline; for now it is given. The core's
job becomes: for each side of the given outline, the band whose outer face is on the side and whose inner face runs
along it. The outline is an input beside the scale (the Duplex: its reference footprint; F-009: drawn by hand, kept
in S3); with none, the reader asks. Each wall's printed length is its side's axis length, always passed; a wall
without one is never offered. The first reader (`bim/reader/walls.py`), which nothing else used, is removed.

Design: [bim-reader.md, today: the outline is given](../architecture/design/bim-reader.md#today-the-outline-is-given-w1180-florin-18-dec).
Finding the outline is not built (parking lot P238). Builds on ADR 0102 (habits) and 0099 (design for variation).

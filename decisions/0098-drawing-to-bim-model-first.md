# 0098. Drawing to BIM model first; quantities and the draft later

Date: 2026-12-17. Status: **proposed** (Florin, 17 Dec, to the manager: drop the wall quantity and the draft line
from the first full-circle step; brief W1.167). Design: [bim.md, the full circle](../architecture/design/bim.md#the-full-circle).

This shows the choice: the first full-circle step stops at a scored BIM model; quantities and the draft come later.

```mermaid
flowchart LR
    pdf["drawing"] --> reader["drawing reader"] --> v{"BIM model validator"} --> bim[("our BIM model")] --> score["score against<br/>the original"]
    bim -. "later" .-> qty["quantities, draft line"]
```

## Context

"Build a BIM model" (ADR 0094, decision 10, D5) set the first full-circle step as: the drawing reader for the Duplex
ground floor's external walls, the comparer's score, one wall quantity and one draft line. Reading drawings into a
valid BIM model is the hard part and the one that fails on real drawings. A quantity read off a BIM model we cannot
yet trust adds work and hides where the misses come from.

## Decision

The first full-circle step ends at the score: our BIM model against the original, wall by wall. The wall quantity
and the draft line leave it; they come after the drawing reader and the BIM model validator score well. The score's
rules are written into the design before its first run and frozen; any change needs Florin's yes, one at a time.

## Options and cost

| Option | Cost | Why not, or why |
|---|---|---|
| Keep the quantity and the draft line in step 1 | more code now (measuring rules, the NRM mapping, the line) | effort away from the drawing reader, the weak part |
| **Chosen: drawing to BIM model first** | the end-to-end draft waits | all effort on reading drawings; the score shows where we miss |

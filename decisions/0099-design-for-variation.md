# 0099. Design for variation: fixed hand-overs, variation inside stages

Date: 2026-12-17. Status: **proposed** (Florin, 17 Dec, to the manager: a design for variation, not more if-else;
brief W1.170). Design: [bim.md, variation stage by stage](../architecture/design/bim.md#variation-stage-by-stage),
[bim-reader.md, finders and the resolver](../architecture/design/bim-reader.md#design-for-variation-finders-and-the-resolver-w1170),
[domain-model.md, three kinds of wall](../architecture/design/domain-model.md#three-kinds-of-wall-kept-apart).

This shows the choice: stages hand over fixed shapes; inside a stage, many plug-ins run and evidence decides.

```mermaid
flowchart LR
    a["stage N<br/>plug-ins: all run"] -- "fixed shape" --> b["stage N+1<br/>plug-ins: all run"] -- "fixed shape" --> v{"BIM model validator<br/>(the one stateful object)"}
```

## Context

The first run on 8 real ground floor plans accepted 5 of 118 external walls (bim-reader.md, real-plan run). The
drawing reader is one path written for one style: hatched closed rectangles, one leaf per wall, numbers in rows.
Real plans draw walls in solid or grey fill, two heavy lines, layered lines, cavity leaves, at an angle, among
clutter. Adding a branch per style grows an if-else that nobody can test whole.

## Decision

1. **Fixed hand-overs.** Each stage hands the next one fixed data shape (a drawing list, one checked scale per
   drawing, wall candidates, dimensions, openings). A new style never changes a hand-over shape.
2. **Variation inside a stage, as plug-ins or as data.** Plug-ins: one interface, many implementations; all run on
   every drawing and each result carries its evidence; a resolver decides by the evidence, never by which plug-in
   ran first. Data: tolerances in the rules register, measuring rules as rule cards.
3. **A functional core for reading.** Finders and the resolver are pure functions on immutable data. The only
   stateful object is the BIM model validator, which guards the BIM model.
4. **Three kinds of wall, kept apart:** the wall candidate (drawing side), the wall (BIM model), the take-off line
   (quantity side). One class each; translations between them are small separate functions; the IFC file is a
   translation at the edge.
5. **The AI is one more plug-in** behind the same interface, used where code would need a third special case
   (ADR 0094, decision 8).

## Options and cost

| Option | Cost | Why not, or why |
|---|---|---|
| One path per drawing style, chosen by a style guess | small now | a wrong guess loses the whole drawing; styles mix on one sheet |
| First plug-in that matches wins | small | order decides, not evidence; hidden coupling between finders |
| **Chosen: all plug-ins run, evidence decides; fixed hand-overs** | a resolver and an evidence type; each finder tested alone | a new style is a new plug-in, tested alone; nothing else changes |

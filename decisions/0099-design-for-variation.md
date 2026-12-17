# 0099. Design for variation: fixed hand-overs, variation inside stages

Date: 2026-12-17. Status: **proposed** (Florin, 17 Dec, to the manager: a design for variation, not more if-else;
brief W1.170).

**Decision.** Stages hand each other fixed data shapes; drawing styles and other variation live inside a stage, as
plug-ins that all run and carry evidence, or as data. Reading is pure functions; the BIM model validator is the one
stateful object; the AI is a labeller (it names candidates from a closed set), never a finder.

**Why.** The first run on 8 real ground floor plans accepted 5 of 118 external walls: the drawing reader was one path
for one style, and a branch per style would grow an if-else nobody can test whole.

**How:** the design is the source of truth: [bim.md, variation stage by stage](../architecture/design/bim.md#variation-stage-by-stage),
[bim-reader.md, finders and the resolver](../architecture/design/bim-reader.md#design-for-variation-finders-and-the-resolver-w1170),
[domain-model.md, three kinds of wall](../architecture/design/domain-model.md#three-kinds-of-wall-kept-apart).

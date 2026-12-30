# 0148. A floor's layers are printed words, held in the BIM model

Date: 2026-12-29. Status: **proposed**; the piece stopped with two marks missed.
Brief: [W1.333](../requirements/briefs/W1.333.md). Design: [build-ups](../architecture/design/build-ups.md).

## Context

We hold floor areas and not what the floors are made of. The words are mostly printed, in many styles: lists, prose, call-outs on a section, clauses of a specification.

## Decision

1. A build-up is in the BIM model, not beside it: the validator refuses a layer thickness that the layer's own words do not print.
2. A layer is its printed words. We do not sort it into a list of materials: that is the NRM step's work.
3. The AI says by id which pieces are layers and which floor they are of. Code copies the words and reads the sizes.
4. Nothing printed is a question, one for each storey's floor. A usual build-up is never put in.
5. A size away from its own material word, and a label printed apart, are asked about and not held.
6. Two notes that differ are both held, under one question that names both. No sheet wins by its kind.

## Consequences

- The draft must turn printed words into an NRM section.
- A drawing and a specification that say the same in other words raise a question.
- Two AI calls or more a job.

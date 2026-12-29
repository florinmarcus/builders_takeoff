# 0154. Every row of treads is measured by itself, and what is drawn must prove its outline

Date: 2026-12-29. Status: **proposed**, by the manager's brief. Brief: [W1.345](../requirements/briefs/W1.345.md). Goes on from [ADR 0143](0143-the-ai-names-the-lines-of-a-stair.md), which stands.
Design: [stairs and their openings](../architecture/design/bim-reader-job.md#stairs).

```mermaid
flowchart LR
    w[/"the AI's words"/] --> r["the longest row<br/>of treads"] --> o["its outline"] --> p{"do the lines drawn there<br/>prove ends, corners and width?"}
    r -- "four or more left" --> r
    p -- yes --> s["sure"]
    p -- no --> q["its own question"]
```

## Context

On five new houses the code found 20 of 33 flights and was sure of 4 of 22 outlines, one of them wrong with no question (W1.340). The AI's words were steady. Our code took one stair from a place that held two, and let a stair end where its row happened to break.

## Decision

1. A place gives as many outlines as its treads make rows: each a run, or a stair with its turn. Each has its own sign, doubts and question; a question about one never stands for another.
2. An outline is sure only where the drawing shows its ends, its corners and its landing. Where it does not, the outline is measured and is a question.
3. The word of the AI does not say where a stair ends: the last step of winders is often the line of a side or a wall, so code takes the line that stands where that step must be.
4. A stair not sure is asked about on every storey, the lowest too.

## Consequences

- **This says nothing about how many staircases there are.** A staircase is one object for each floor climbed, all its runs together (Florin, 29 Dec 2026). Joining the runs and counting them is the next piece; until then two runs of one staircase may both be held as sure stairs (P555).
- A floor may have more questions than before, one a stair. On the known floors it has fewer.
- The rules were made on ten houses, all known now. A blind test comes before a reading calls the code (P430).
- A stair cut by the cut line counts as far as its plan draws it (P554).

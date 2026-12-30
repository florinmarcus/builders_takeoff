# 0196. A stair that starts here comes off up to its break line

Date: 2026-12-30. Status: **proposed**, by the manager's brief [W1.416](../requirements/briefs/W1.416.md). It goes on from [ADR 0169](0169-a-stair-comes-off-the-floor-it-is-drawn-on-assumed-and-asked.md), point 6. Design: [up to the break line](../architecture/design/bim-reader-job.md#up-to-the-break-line).

```mermaid
flowchart LR
    a["a stair that starts here,<br/>measured past its break line"] --> b{"solid on one side,<br/>dashed or absent on the other?"}
    b -- yes --> c["the solid side comes off,<br/>assumed and asked"]
    b -- no --> d["asked, nothing off"]
```

## Context

ADR 0169 asks about a stair measured past its break line and takes nothing off. On ten known houses that was 5 sure stairs, about 10 m2 of hall counted as floor.

## Decision

1. The outline is cut at the break line, in the flight that line crosses, and the side drawn solid comes off. What is past the line keeps its floor.
2. The drawing decides the side. Where solid and dashed do not tell, nothing is cut and it is asked.
3. Between two floors a stair is cut only where its rising numbers or its arrow run to the line; an arriving stair has a break line too, and there the whole opening is no floor.
4. It stays assumed and asked about every time.

**Weighed:** the larger side, or the smaller: each is wrong on some of the five. All the steps drawn solid and no break line, as proof that the whole outline is drawn steps: it parts the seven known cases rightly, but it is a rule of its own (P1100).

## Consequences

- `stairs.json` holds two more things, and the step `measure` is run again on old readings; no AI.
- A plan that draws the steps past the line solid is asked about, as before.

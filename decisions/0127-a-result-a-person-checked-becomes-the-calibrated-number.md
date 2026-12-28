# 0127. A result a person has checked on the drawing becomes the calibrated number

Date: 2026-12-28. Status: point 1 **accepted** by Florin on 28 Dec 2026 ("We do change the calibrated"). Points 2 to 5 are the manager's way to do it, **proposed**: Florin
can change them. Brief: [W4.13](../requirements/briefs/W4.13.md). Design: [the golden set](../architecture/design/golden-set.md#a-person-checked-it).

```mermaid
flowchart LR
    ours["our measure of a line"] --> eye{"a person looks at it<br/>on the drawing"}
    eye -- "right" --> cal[("calibrated number;<br/>the firm's kept beside it")]
    eye -- "wrong" --> fix["our reading is mended"]
    cal --> later["every later change<br/>is checked against it"]
```

## Context

On F-007 our list and the calibrated take-off differ by 9% on ceilings and 45% on skirting. All three lines compared still carry the firm's number. The ceilings
line is within half a per cent of all the area inside the outside walls, walls included: most likely another way of measuring, not another building. The manager said that setting our
own measure as the calibrated number would be marking our own homework. Florin: that is what a unit or integration test does, and a person has looked at the drawings.

## Decision

1. A line of ours that a person has checked on the drawing becomes the calibrated number. This is a second way beside the red team (ADR 0111), and it ends the
   firm's presumption (ADR 0114) for that line.
2. What was checked is said: the line, the picture, who by role, the day. A look at a room's outline checks its floor area; it does not check a height or a finish.
3. **It says which way it is measured**, as NRM 1 takes it: a ceiling is the area that gets the finish, not the whole floor area.
4. The firm's figure stays beside ours (`firm_quantity`), with the likely reason for the difference.
5. **Such a line guards against change; it is no proof that we are right.** A match with it is reported as "same as the checked result", apart from matches with lines
   measured by someone else. How right we are on a new job is shown only on a job never seen, and on the holdout, whose lines never change this way.

## Consequences

- A change in method later shows at once which lines moved.
- A slip that we and the person both miss stays. A fresh measure without sight of ours is still the better check where a line is big money.
- The code that builds a calibrated take-off knows only the red team's pass (`_check_red_team`); it learns this second way as its own piece.

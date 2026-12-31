# 0230. One picture, one question, one answer; the marks stand in the question's file

Date: 2026-12-31. Status: **proposed**. Shape: the architect's comment on [issue 423](https://github.com/florinmarcus/builders_takeoff/issues/423).
Brief: [W1.489](../requirements/briefs/W1.489.md). Design: [one picture, one question](../architecture/design/run.md#one-picture-one-question-w1489).

## Context

In Florin's trial the pictures misled: every mark said "1", walls ran on past the room, one question coloured four spaces for one line, and the stair that is taken off a floor was not shown.

## Decision

- **Only what the answer changes is coloured.** Code takes it from the lines that the answer can move, not from a list by kind of question, so a new kind needs nothing.
- **The marks are facts in the question's file**, in metres on the floor's plan. The picture draws them and works out nothing; a screen can use the same.
- **The clean piece of the sheet stands beside the marked one**, same cut, same size.
- **Before stop 2 the whole house is held once**, to know which stair comes off a floor: held alone, a first floor passes for a house of its own.
- **A grey space is asked in three plain steps.** The answer's file does not change.

Not taken:
- **a cut-out round the place, larger**: a person finds a place by the whole plan. To look at again if a reader cannot find a small mark on a real sheet;
- **the clean sheet as a file of its own**: two files are looked at one after the other, and not side by side.

## Consequences

- A picture is twice as wide. On a phone it has to be turned or zoomed.
- `question.json` of stops 2 and 3 holds more: `stairs_off`, `marks`, and `ask` with each space. A run begun before writes its open questions again; its answers stand.

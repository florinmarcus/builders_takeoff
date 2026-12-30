# 0198. A roof light is a hole in its own room's ceiling

Date: 2026-12-30. Status: **proposed** (the manager said yes on 30 Dec; the element and the reader are built; the reader runs once the finder of boxes, W1.420, is in).
Brief: [W1.419](../requirements/briefs/W1.419.md). Design: [roof lights](../architecture/design/bim-reader-job.md#roof-lights-built-w1419-prototype-step).

## Context

No step holds a roof light and nobody is asked, so three of five known houses have 27.6 m2 too much ceiling. The BIM model knows one kind of hole: in a floor, opening the ceiling of the storey below. A roof light cuts no floor.

## Decision

- A new element: a hole in a ceiling, that belongs to a room. Flat and sloping ceilings use the same one.
- Code finds boxes: crossed, or plain with a roof light's word in them. The AI says by id what each is. Code measures the box.
- The hole in the BIM model has its whole size. The list decides by the standard which small ones stay in.
- A box over a wall or in two rooms is refused and asked about, never cut in two. Over a stair, a void or a hole in the floor above only what is ceiling comes off.
- A light comes off the ceiling of the room it lies in, on the plan where that ceiling is the roof. An upper one always does. A lower one, which may be the upper one seen through an opening, does only where it is known to be clear of
  the floor above; under that floor never, and where the floors are not laid over each other it is asked about.
- In a sloping ceiling: the size on plan, assumed, with a question.

Not taken:
- **the same element as a hole in a floor**, with no storey below: every rule of it is about a floor, and the floor area would fall;
- **a part of a sloping ceiling**: a flat ceiling has no element of its own, so there would be two ways to hold one thing;
- **one light on two floors comes off the lower one** (the first wording): it could keep a sure light on in the attic for a doubt about the floor below;
- **by the word alone, with no AI**: the word also stands on roofs seen from above, in notes and on arrows;
- **by the cross alone**: it is also the sign of a void, and of a washing machine.

## Consequences

- The gain on known houses sits on three houses. An oval is not found yet.
- It needs the one finder of boxes (W1.420) in main. It does not wait for sloping ceilings, which the BIM model does not hold yet (parked, P1060); the slope question goes once a slope is read.

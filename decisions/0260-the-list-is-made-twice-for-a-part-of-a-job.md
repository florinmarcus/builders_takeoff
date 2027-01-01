# 0260. For a part of a job, the list is made twice from one BIM model

Date: 2027-01-01. Status: accepted by the architect (W1.543, ticket 341).

## Context
The dry lining firm often prices a part of a job: some kinds of work, some floors, some rooms. The draft held the whole house, so its totals were too large for them. Kinds of work could be ruled out already.

## Decision
1. The first stop asks once whether the whole job is theirs. Only after "a part" does the second stop ask which rooms of each floor are not.
2. The BIM model holds the whole floor. The list is made from it twice by the same code: for their rooms, and for the rest, which stands on a sheet of its own. No amount is found by taking one from the other.
3. Of an inside wall the stretch counts that has one of their rooms on either side. No wall is cut.
4. A floor that is not theirs is not read, and is named as not their work, never as not measured.

## Why
- Counted on 22 floors of 10 known houses. Of the inside walls with a room of theirs beside them, all together on a floor, the metres beside other rooms only are 9 to 45% for one room, 4 to 32% for two rooms side by side, and 0 to 9% for all rooms but one. The architect's limit for counting them whole was 10%.
- Two lists that add up to the whole are a proof. A rest found by taking away always adds up, and proves nothing.

## Consequences
- A part costs a second list, in seconds, and no question to the AI.
- Under a floor that was not read the ceiling stays in doubt.
- Work in the old house and beyond it (NRM 2, 3.2.3) is another question on the same picture, and another item.

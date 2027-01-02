# 0260. A part of a job is cut from the finished list, in one place

Date: 2027-01-01. Status: accepted by the architect (W1.543, ticket 341).

## Context
The dry lining firm often prices a part of a job: some floors, some rooms. The draft held the whole house, so its totals were too large for them. A first build made the list twice from the start, for their rooms and for the rest. Then every piece of code that reads the list had to know that it may hold a part. Five did not, and each gave a wrong number or lost a question, in three rounds of review.

## Decision
1. The BIM model, the list, the answers and the doubts are of the whole floor. None of them knows of a part.
2. The finished list is cut once, by `scope.parted`, called in `listing.draft`: into what is theirs and the rest, which stands on a sheet of its own. Each list's totals are added up again.
3. Of an inside wall the stretch counts that has one of their rooms on either side. No wall is cut.
4. A doubt that may be about their part stays a question: rather one too many than one too few.
5. The first stop asks once whether the whole job is theirs. A floor that is not is not read, and is named as not their work, never as not measured.

## Why
- One place to know is kept by kind, and not by memory: a new reader of the list is right without having heard of a part.
- Counted on 22 floors of 10 known houses: of the inside walls with a room of theirs beside them, the metres beside other rooms only are 9 to 45% for one room, 4 to 32% for two side by side, 0 to 9% for all rooms but one. The architect's limit for counting them whole was 10%.
- Each of the two lists is measured by its own stretches and doors, so that they add up to the whole is a proof.

## Consequences
- A part costs no second list and no question to the AI.
- A cut line keeps the words of the whole's measuring, and says after them what is here.
- Work in the old house and beyond it (NRM 2, 3.2.3) is another question, and another item.

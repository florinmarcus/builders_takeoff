# 0280. A note that points to another sheet is followed to its end, and the end is told

Date: 2027-01-02. Status: **accepted** as a direction (Florin, 2 Jan 2027, in the architect's session: "I find this important, especially on the big drawing. I think this becomes fundamental information"; "You need to design the proper version"). The design is the architect's: [notes that point to another sheet](../architecture/design/sheet-pointers.md). Builds the cross-references of [ADR 0109](0109-job-discovery-is-the-first-stage.md). Item W1.598.

## Context

Plans send the reader to other sheets for wall types, heights, sizes and details. The tool follows one kind, the tag of a door or a window, and only where a person named the schedule. Any other note was neither followed nor told.

## Decision

1. Every pointer on a sheet we use comes to one of a few ends, and the draft tells it. None is dropped or chosen in silence.
2. It stands on a register of the folder: one record of the sheets for every step.
3. Pointers are followed from the plans that are measured, outward, each once.
4. What is found there is read by the same reader that a named sheet has, and carries the way it came.
5. Where the two sheets disagree, the one that the note points to holds until the person answers, in doubt. It never changes a length measured off a plan. **Proposed: how we measure is Florin's word.**
6. A missing sheet is one question for all of them, and a line that waits for one says so.

## Rejected

- **The AI reads the whole set and answers.** It would give numbers and sheets that nobody can check, and differ from one run to the next.
- **Only a list of the notes, and the person looks.** It tells, and takes nothing off the person's hands. It is what the second step gives on the way, not the end.
- **Reading every sheet with every reader.** Slow on a large set, and a size found with no pointer to it has no wall to belong to.

## Price

A register has to be right before anything stands on it. The one that was written in December did not pass its review, and is read anew.

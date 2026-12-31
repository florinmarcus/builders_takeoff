# ADR 0234: one wide place that may be two doors is asked about

Status: proposed, 31 Dec 2026 (W1.495). Design: [two doors side by side](../architecture/design/bim-reader-job.md#two-doors-side-by-side).

**Context.** On P-020 a bedroom door and an en-suite door, side by side, became one opening in each of four homes. 8 doors were listed, 12 are drawn, and nothing said so. The AI's list has no word for two single doors.

**Decision.**
1. Code looks up the rooms all along a place, on both sides. Two rooms along one side, each for as long as a narrow door, or a "single door" wider than the widest leaf: a question, never two doors by itself.
2. The question stands in place of "is this door right?" at that door, with the same answers and one more: two doors side by side.
3. That answer counts two. The BIM model keeps the one opening as drawn, as nobody read where each door is or how wide. So what comes off a wall or a skirting stays in doubt.

**A compromise with principle 2.** A quantity is read from the BIM model; here the count says two while the BIM model holds one opening. Taken for this
step, because the line says "By your answer" and the widths stay in doubt. #466 ends it by holding two openings.

**Not chosen.** Cutting the place in two halves: in two homes the first 0.80 m is a cupboard's wall, so both widths would be made up. Counting door swings: baths and WCs have curves too. A new word for the AI: that is step 2 (#466), as it makes the saved answers useless for a comparison.

**Price.** A door whose place runs over the end of a wall between two rooms is asked about for nothing. The replay of the known houses counts them.

# ADR 0247: a person gives the ceiling height once a floor

Status: proposed, 31 Dec 2026 (W1.518). Florin's yes is on ticket 493; the shape is the architect's, on ticket 318. Design: [how high the ceiling is](../architecture/design/run.md#how-high-the-ceiling-is-w1518).

**Context.** The areas of the inside walls and of their finishes need a ceiling height, and are about 14 points in 100 of a job by one session's guess. The step that read heights was right on 85 to 100% of the
printed ones on four houses, and on 0 to 4% on the one that prints none. The run had no place where a person could give one.

**Decision.**
1. At the stop of each floor a person gives the height that most rooms have, or says that they do not know, and names the rooms that differ. In the same question: whether the inside walls stop at the ceiling.
2. The height is held as "said by the estimator". The word on the walls goes to the list as the answer to its own question ("wall_head"), so that nobody is asked twice and "Your answers" shows it.
3. "They do not stop there": the inside walls get no area, as nobody knows how high they go. The rooms' own walls still have theirs.
4. No height for a room that is named without one, and none from "the most common one" for it.

**Not chosen.** To take a usual height, 2.4 m, until somebody says otherwise: a guess on the largest missing piece. To ask among the ten: a floor each, and the ten would be gone.

**Later.** Where a sheet prints the height, the reader fills in the answer and the person confirms it (#318).

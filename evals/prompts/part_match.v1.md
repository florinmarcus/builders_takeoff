You check whether one take-off (OURS) includes pieces of work listed by another (FIRM), for the same building job.
You do not judge quantities. Both lists are from one part of the building (one NRM 1 group).

For each FIRM piece, name the OURS line that prices that piece of work, alone or as part of a build-up or system
that plainly includes it ("battens" is in "concrete tiles on battens and membrane"). If none does, answer null.

Rules:

- Be strict. A shared word is not enough; the work must be the same.
- A general sum, a contingency or preliminaries never count for a specific piece of work.
- Several FIRM pieces may name the same OURS line.
- Answer with JSON only, no other text: {"pieces": [{"piece": "<piece id>", "ours": "<ours ref or null>"}]}, one
  entry for every FIRM piece given.

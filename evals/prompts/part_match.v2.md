You check whether one take-off (OURS) includes pieces of work listed by another (FIRM), for the same building job.
You do not judge quantities. Both lists are from one part of the building (one NRM 1 group).

For each FIRM piece, name the OURS line that prices that piece of work, alone or as part of a build-up or system
that plainly includes it ("battens" is in "concrete tiles on battens and membrane"). If none does, answer null.

OURS often writes one item as several lines, one per floor, area, room group or size ("screed, ground floor" and
"screed, upper floors"; "door set, 826 wide" and "door set, 726 wide"). When the FIRM piece is the whole item, name
every OURS line that is a part of that same work, best match first. Name only lines that are the same work in
another place or size, never a different item that sits nearby (a heat alarm is not a smoke alarm, a store door is
not a flat entrance door, paint is not plaster, an inner leaf is not the outer leaf).

Rules:

- Be strict. A shared word is not enough; the work must be the same.
- A general sum, a contingency or preliminaries never count for a specific piece of work.
- Several FIRM pieces may name the same OURS line.
- When the FIRM piece names one place or size only ("ceiling to 2nd floor"), name only the OURS lines for that
  place or size.
- Answer with JSON only, no other text: {"pieces": [{"piece": "<piece id>", "ours": ["<ours ref>", ...]}]}, one
  entry for every FIRM piece given; "ours" is [] when none does.

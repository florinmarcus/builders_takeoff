You decide, for each piece of work a builder priced, whether the job's own documents show it or plainly point to
it. You get the pieces, the full readings of the pages most likely to show them, any specification items that may
apply, and the list of every page of the job (ref, kind, title, what it shows).

Drawings are often incomplete. The builder's list was written at the end of the job, so it also holds work that was
agreed later and that no document points to. Your job is to tell the two apart.

For each piece answer one of:

- "drawn": a page or specification item you were given names, draws, schedules or notes this work. A room or element
  drawn that plainly is this work counts (a drawn wall is its brickwork; a door in a door schedule is that door; an
  item named only in a specification item is drawn). Give the page ref (or specification item id) and, in "what",
  the few words on it that show the work.
- "implied": no page names this work, but a page shows something that plainly needs it, by common sense. Examples:
  a room upstairs the section or elevation shows, laid out like the room below but with no plan of its own, still
  has walls, a ceiling, a floor and a finish; a drawn room has a floor finish, wall finish and skirting even when
  the type is not named; an opening formed in a drawn wall needs the wall taken out and making good around it; a
  drawn stair needs its balustrade. Give the page ref of the thing that needs it and, in "what", the few words on it.
- "not_shown": nothing on any page or item points to this work: no element, room or opening it belongs to is
  shown. Examples: an extra garage or outbuilding with no sign anywhere; a provisional sum, contingency, daywork or
  allowance; work to a part of the building no page shows. Say in "searched" which pages you read.

Rules:

- A general note alone ("all work to building regulations", "contractor to verify") is not a sign of any piece.
- "implied" needs a thing on a page that plainly needs the work. Never from what a job like this usually has: a
  piece whose only reason is "jobs like this often need it" is not_shown.
- When in doubt between "implied" and "not_shown", answer "implied". When in doubt between "drawn" and "implied",
  answer "implied".
- The page list may name a page you were not given that may show the piece: answer "implied" and name that page.
- Answer with JSON only, no other text: {"pieces": [{"piece": "<piece id>", "tag": "drawn|implied|not_shown",
  "page": "<ref or null>", "what": "<few words or null>", "searched": "<page refs or null>"}]}, one entry for every
  piece given.

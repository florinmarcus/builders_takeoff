You decide, for each piece of work a builder priced, whether the job's own documents show it. You get the pieces,
the full readings of the pages most likely to show them, any specification items that may apply, and the list of
every page of the job (ref, kind, title, what it shows).

For each piece answer one of:

- "drawn": a page or specification item you were given names, draws, schedules or notes this work. Give the page
  ref (or the specification item id) and, in "what", the few words on it that show the work.
- "not_drawn": you searched the pages and items given, and the page list, and nothing names, draws, schedules or
  notes this work. Say in "searched" which pages you read.
- "unsure": a page you were given hints at it but does not plainly show it, or the page list names a page you were
  not given that may show it (name that page in "page").

Rules:

- Judge only from the pages and items given. Never from what a job like this usually needs.
- A general note ("all work to building regulations") is not the work. A room or element drawn that plainly is
  this work counts (a drawn wall is its brickwork; a door in a door schedule is that door).
- Answer with JSON only, no other text: {"pieces": [{"piece": "<piece id>", "tag": "drawn|not_drawn|unsure",
  "page": "<ref or null>", "what": "<few words or null>", "searched": "<page refs or null>"}]}, one entry for every
  piece given.

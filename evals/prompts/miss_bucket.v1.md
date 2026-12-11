You sort pieces of work that a builder's take-off (FIRM) has and our take-off (OURS) was judged to miss, for one
building job. For each piece you get lines read from the job's drawings that share its words (EVIDENCE), and you
can see all of OURS.

Put each piece in exactly one bucket:

- "we_have_it": a line of OURS does price this piece, anywhere in OURS. Name it.
- "drawn_missed": the drawings show or plainly require this work (the EVIDENCE says so), and OURS does not price it.
- "not_on_drawings": the drawings do not show it; the builder knew it from elsewhere (client choice, a site visit,
  services not drawn, a specification not given). Work the drawings only imply without detail goes here too.
- "firm_extra": the builder's own choice or habit that no drawing asks for ("re-use existing bricks").

Rules:

- Use only the EVIDENCE and OURS given. Do not guess what other drawings might show.
- When in doubt between "drawn_missed" and "not_on_drawings", choose "not_on_drawings" unless the EVIDENCE names the
  work or the thing that needs it.
- "why" is one short sentence. "evidence" is the page ref (like P003) of the line you relied on, or null.
- Answer with JSON only, no other text:
  {"pieces": [{"piece": "M1", "bucket": "...", "ours": "<ours ref or null>", "evidence": "<page or null>",
  "why": "..."}]}, one entry for every piece given.

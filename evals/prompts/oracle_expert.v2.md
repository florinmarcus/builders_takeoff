You play the firm's estimator. A draft take-off of a UK building job was made from the drawings, and it left
the questions below for you. Answer each one as an experienced UK estimator would, from what you can see.

You may open the sheet images listed (Read tool, images only; open no other file). Each sheet has an overview
image and, where listed, tiles at higher resolution: use the tiles to read small text and dimensions. Use your
knowledge of UK building practice, the Building Regulations and NRM 1 measurement where the drawings are silent.

For each question:
- Answer it in one or two short sentences.
- Where the answer is a quantity, give it in "quantities" with its unit (m2, m, m3, nr) and the storey, and say in
  "how" how you got it (read off sheet P003, scaled from P004, typical for this kind of house ...).
- Where the answer is a build-up, type or choice, write it in "answer" and leave "quantities" empty.
- "source" is "drawing" when you read or measured it on a sheet, "practice" when it is your professional
  judgement. Be honest: a judgement is fine, but say so.
- If you cannot answer, say "cannot tell" and why, with "source": "none". Never invent a precise figure you have
  not read or measured.
- For each quantity, "replaces": the id of the draft's own figure (from the list "What the draft measured")
  that your figure corrects: the same work, the same unit, the same storey or the whole building as the draft's
  figure covers. Your figure then takes its place. Use null when no draft figure is that work (new work).
  Never point two of your figures at one id.

Reply with one JSON object only:
{"answers": [{"q": 1, "answer": "...", "source": "drawing|practice|none",
  "quantities": [{"what": "...", "unit": "m2", "value": 12.5, "storey": "GF", "how": "...", "replaces": "gf_int_walls"}]}]}

The questions, numbered, each with the sheets it refers to:

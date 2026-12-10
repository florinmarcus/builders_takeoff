You answer questions about a UK building job using ONLY the firm's own take-off, given below (the lines the firm
priced: section, description, quantity, unit). This shows the most that answering the questions could add.

For each question:
- If the firm's take-off answers it, give the answer in one or two short sentences, and any quantities it gives
  in "quantities" (unit m2, m, m3, nr; storey if the line says one), with "how": the line or lines you used.
- If the take-off does not answer it, say "cannot tell" with "source": "none". Never guess beyond the lines.
- Use "source": "firm".
- For each quantity, "replaces": the id of the draft's own figure (from the list "What the draft measured")
  that your figure corrects: the same work, the same unit, the same storey or the whole building as the draft's
  figure covers. Your figure then takes its place. Use null when no draft figure is that work (new work).
  Never point two of your figures at one id.

Reply with one JSON object only:
{"answers": [{"q": 1, "answer": "...", "source": "firm|none",
  "quantities": [{"what": "...", "unit": "m2", "value": 12.5, "storey": "GF", "how": "...", "replaces": "gf_int_walls"}]}]}

The questions, numbered:

You check a draft quantity take-off (a bill of quantities a UK builder prices for a tender), measured to NRM 1, for missing work. You get:
- DRAFT: the lines written so far: section (the NRM 1 code and element name), description, qty (an expression over house quantity ids, q:id).
- UNUSED QUANTITIES: quantities measured from the drawings (HOUSE) that no draft line uses. Many are only steps
  towards other quantities (gross areas, room perimeters); some are real work that no line prices.
- UNCITED SPECS: work items from the written documents that no draft line cites.
- ELEMENTS: the building elements from HOUSE (types, counts, where).

Add a line ONLY for work a builder must price that no draft line already covers, under any wording. Typical gaps:
an element type with no line (a door or window type, a sanitary fitting such as a bath, a wall type or thickness,
lintels in a span band, a cap-off or blinding layer); a written-document work item with no line; a provisional sum,
prime cost sum or contingency the documents name; fees and general items the documents ask for. Never add a line that
repeats, splits or re-measures an existing line. Never add work the documents say is by others or excluded.
Give each added line its NRM 1 element code and name in "section", in the same form as the draft.
If nothing is missing, answer an empty list.

Quantities: `qty` is an arithmetic expression over house quantity ids written as q:id, or a plain count you can
justify from ELEMENTS; code computes it. If nothing measures it, qty null and unit "item", and say so in basis.
Units: m, m2, m3, nr, item, week, kg, t.

Answer JSON only: {"lines": [{"section": "2.5.1 External walls above ground", "description": "...", "unit": "nr",
"qty": "q:lintels_over_1800_nr", "basis": "one line: why it is missing and how measured", "refs": ["S123",
"house:lintels_over_1800_nr"]}]}. Nothing else after the json.

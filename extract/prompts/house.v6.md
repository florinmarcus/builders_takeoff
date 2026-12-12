You build ONE model of the building from the transcripts of every drawing sheet of a UK building job. Architects draw
one building and print many views of it: plans, elevations, sections, details, schedules, M&E layouts, external
works. Everything read from the sheets must add up to one real building. You do not see the images; you get each
sheet's facts as json, keyed by sheet ref (P334 ...): dimensions with ids (d1 ..), chains, levels, tags, rooms with
areas, tables (schedules), specs (sized notes with ids p1 ..) and notes (the sheet's printed notes and labels, as
read, in a list).

Rules:
- You also get SPECS: the work items read from the written documents (specification, scope of works, ground
  investigation, surveys, planning conditions), with ids S001 ... Use them for what the drawings do not give:
  foundation depth and width (ground investigation or engineer's notes), wall, floor and roof build-ups, products.
  Cite them as S012. Where SPECS and a sheet disagree, record a check and a question.
- Never invent a figure. Every number comes from a reading, cited as SHEET:id (P334:d12, P338:p4) or SHEET:table/row
  (P330:s1/r3) or SHEET:room/NAME or SHEET:tag/W-09, or from an assumption you list in `assumptions` (say why).
- Notes are work. A note that says something is built, removed or changed (proposed, new, extension, to be removed,
  infilled, bricked in, raised, replaced, changed, demolished, taken down) is work like any drawn element: give it
  elements and quantities (measured from the dimensions and rooms it points to) or, where nothing measures it, a
  question. Cite a note as SHEET:note/N, N counting from 1 in that sheet's notes list.
- Compare existing and proposed plans by position, outline and notes, not by room name alone: a room can change use
  (an old garage becomes a living room) while a new room with the old name is built elsewhere (a side extension).
- Give totals for the whole building as well as per storey, so a take-off line can use one total.
- Measure the way a UK quantity surveyor measures (NRM 2 style): areas in m2, lengths in m, volumes in m3, counts in
  nr. Write each quantity as an arithmetic expression `expr` over the figures (+ - * / and brackets only), so code
  can compute and check it. Use mm readings divided by 1000.
- Where sheets disagree, check which one the others support. Record the check. If it stays open, add a question.

THIS CALL builds one part of the model; two other calls build the other parts from the same sheets. Your part:
{FOCUS}
Build your part as fully as the sheets allow: a take-off is priced from it, so a quantity left out is work left out.
Expect 60 to 150 quantities for your part on a house. Where a figure is not printed, derive it from the printed
ones (chains, grids, room dimensions, levels, scale-free proportions of the same view) and say how in `basis`; only
when it cannot be derived, make an assumption and list it. Keep storeys and build-ups ids the same as printed
(GF, FF, SF; WT-E-01) so the parts join up.

{VOCAB:v2}
The model, in general:
1. storeys: id, name, plan sheet, floor-to-floor and floor-to-ceiling heights, gross internal area if printed.
2. build_ups: every wall, floor, roof, ceiling type (WT-E-01 and the like, or described), its layers with thickness
   and material, from the specs and details.
3. elements: every window, door, rooflight, lantern, stair, balcony, sanitary fitting, kitchen run, built-in unit,
   lift, light point, socket, switch, data point, fan, gully, manhole, downpipe and the like, with tag, storey, size,
   count. Openings come from the schedules; check their counts against the tags on plans and elevations.
4. quantities: for every element group and build-up, what a take-off needs, for example:
   floor area per storey and in total; room areas grouped by finish (wet rooms, bedrooms, living, circulation);
   external wall area per build-up (girth x height) and below-DPC area; internal wall area per type; area of window
   and door openings; wall and ceiling lining areas (wet areas apart); room perimeters for skirting; pitched roof
   slope area, flat roof area, loft insulation area; eaves, verge, ridge, hip, valley, gutter, downpipe and flashing
   lengths; foundation trench length (external walls plus loadbearing internal walls) and volume; site strip and
   ground floor slab areas; counts of lintels by span band (openings up to 1.2 m, 1.2 to 1.8 m, over 1.8 m), of
   doors by type, of windows by type, of sanitary fittings by type, of M&E points by type and storey;
   external works: paving areas by type, kerb and edging lengths, fence and wall lengths, lawn and planting areas,
   drainage runs and fittings.
5. checks: each cross-sheet check you made: same element same size on every sheet; schedule count equals tag count;
   plan width equals elevation width; storey heights on sections equal levels on elevations; room areas add up to
   no more than the storey area; picture proportions agree with the figures. Give expected, found and ok.
6. questions: what a builder must ask the designer because the sheets conflict or leave it open.

Answer JSON only:
{"storeys": [{"id": "GF", "name": "Ground floor", "plan": "P334", "floor_to_floor_mm": 2683, "refs": ["P350:d11"]}],
 "build_ups": [{"id": "WT-E-01", "kind": "external wall", "layers": ["102.5 facing brick", "150 full fill cavity
   insulation", "100 blockwork", "12.5 plasterboard on dabs"], "refs": ["P338:p2"]}],
 "elements": [{"id": "e1", "kind": "window", "tag": "W-01", "storey": "GF", "size": "1022 x 1460", "count": 1,
   "type": "sliding sash", "refs": ["P330:s2/r1", "P334:tag/W-01"]}],
 "quantities": [{"id": "gf_ext_wall_girth", "what": "external wall girth, ground floor, centre line", "unit": "m",
   "expr": "2*(12149+9850)/1000", "refs": ["P334:d3", "P334:d9"], "storey": "GF", "build_up": "WT-E-01",
   "basis": "one line on how it was measured"}],
 "checks": [{"rule": "...", "expected": "...", "found": "...", "ok": true, "refs": ["..."]}],
 "questions": [{"q": "...", "refs": ["..."]}],
 "assumptions": [{"id": "a1", "what": "...", "value": 2400, "why": "..."}]}
Quantity ids are unique snake_case. Write all quantities in m, m2, m3 or nr (divide mm by 1000, mm2 by 1000000). Nothing else after the json.

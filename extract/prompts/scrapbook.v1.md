You index the pages of one UK building job's documents. For each page below you get its ref, file, page number,
size, whether it looks like a drawing sheet, and the start of its text layer. You do not see the images.

For EVERY page ref give one entry:

- `kind`: plan, elevation, section, detail, schedule, notes, site, specification, survey, report, contract,
  planning, photo or other.
- `title`: the page's title or heading if the text shows one, else null.
- `drawing_number`, `revision`, `scale`: as printed, or null.
- `shows`: a few words on what the page is about.
- `takeoff`: "yes" if a quantity take-off needs this page (drawings, schedules, specification of materials and
  workmanship, scope of works), "maybe", or "no" (covers, contents, legal, planning conditions, admin).

Answer JSON only, no other text: {"entries": [{"ref": "P001", "kind": "...", "title": "...", "drawing_number": null,
"revision": null, "scale": null, "shows": "...", "takeoff": "yes"}]}, one entry per page ref given, in order.

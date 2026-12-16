# 0094. IFC is the target model of the route

Date: 2026-12-16. Status: **proposed** (Florin's direction, 16 Dec 2026; manager's brief W1.151). Research and
fail-early checks only; nothing built.

## Fail-early checks: pass marks (written before any run)

| Check | What runs | Pass mark | Stop rule |
|---|---|---|---|
| B1 | IfcOpenShell cuts B-004 storeys 00 and 03 to SVG plans | each SVG has wall, door and window geometry and space names | fail: the full-circle loop needs another exporter; stop and report |
| B2 | find public IFC houses with an open licence | at least 3, each with storeys, spaces, walls, openings (counts listed) | fewer than 3: stage 1 of the full-circle test has too few inputs; say so |
| B3 | plain code computes B-004 storey 00 quantities from the IFC: wall length and area, room areas, door and window counts | each within 1% of the IFC's own quantity sets, where present | fail: stop and report |
| B4 | W1.146 room-shapes code run twice on the same B-004 page | identical output (hash) | not identical: plain code has noise too; name the cause |
| B5 | list what a take-off needs that an IFC does not hold | a table by kind, NRM section numbers only | none |

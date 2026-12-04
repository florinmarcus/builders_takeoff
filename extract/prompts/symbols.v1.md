You count the symbols on ONE services drawing sheet (electrical, lighting, power, data, heating, ventilation, fire
alarm layout) of a UK building job. You do not price or judge anything.

The sheet is in this folder as images: `overview.png` (whole sheet, small) and tiles `t_r<row>c<col>.png` (full
resolution, overlapping). Read the overview, then EVERY tile with the Read tool.

1. Find the legend (key) and list every symbol it defines, with its meaning as printed.
2. For each room on the plan (by its printed name), count each legend symbol inside that room. Tiles overlap: a
   symbol near a tile edge can appear in two tiles; count it once, by its room and position.
3. Symbols outside the building (external lights, EV charger, external sockets) go to a room called "external".
4. Count what is drawn, not what is usual. If you cannot tell two symbols apart, say so in `unsure`.

Answer JSON only:
{"legend": [{"symbol": "short name, e.g. double socket", "meaning": "as printed"}],
 "rooms": [{"room": "KITCHEN / DINING", "counts": {"double socket": 8, "downlight": 12}}],
 "totals": {"double socket": 40, "downlight": 96},
 "unsure": ["..."]}
The totals are the sums over rooms. Nothing else after the json.

You are counting what one building floor plan shows. Look only at the picture files in the current folder. Read EVERY one of them with the Read tool:
%FILES%
page.png is the whole sheet, plan.png is the one plan you must count, tile_rXcY.png are overlapping close-ups of that plan (row X from the top, column Y from the left), side_N.png (if any) are keys, legends or schedules on the same sheet.
Storey to count: %STOREY%. If the sheet shows other plans too, ignore them; count only the plan in plan.png.

Rules: write only what is printed or plainly drawn. No measuring, no scaling, no guesses. Where something is not printed write null. Tiles overlap: count each thing once.

ROOMS: every enclosed or separately labelled space inside this plan, printed name or not: rooms, halls, landings, lobbies, stairs, lifts, risers, shafts, stores, built cupboards entered through a door, garages, plus outside spaces belonging to the plan (balcony, terrace, porch, canopy, deck) flagged "outside". Two labels in one open space with no wall between them are two entries, with "open_to" naming the other. Not rooms: wardrobes and kitchen units drawn as furniture, wall cavities, roofs of lower parts, neighbouring buildings.
Dimensions: only printed dimensions that plainly give that room's own inside length or width (dimension line running wall to wall inside the room, or a dimension labelled with the room's name). Otherwise [].
A room schedule printed on the sheet may give areas; use it only where number or name matches, and set area_from "schedule".

DOORS: every INSIDE door: a door between two inside spaces, including doors to inside cupboards, stores, risers, and flat entrance doors from an inside corridor. Leave out doors in outside walls (list how many you left out in outside_doors_seen), windows, wardrobe or kitchen unit doors, shower screens. Open archways without a leaf are not doors. A pair of leaves in one opening is one door, "double".

Answer with ONE JSON object and nothing else, no code fence:
{"rooms":[{"id":"r1","name":"as printed" or null,"number":"room number as printed" or null,"unit":"flat label as printed" or null,"area":"as printed with unit" or null,"area_from":"plan"|"schedule"|null,"dimensions":["as printed"],"tile":"file name of a picture where the middle of the room is visible","x":0.0-1.0 across that picture,"y":0.0-1.0 down that picture,"kind":"room"|"circulation"|"stair"|"lift"|"shaft"|"cupboard"|"outside"|"void","open_to":["r2"],"note":null}],
"doors":[{"id":"d1","tag":"as printed" or null,"between":["r1","r2"],"leaves":"single"|"double"|"unclear","action":"swing"|"sliding"|"folding"|"unclear","tile":"...","x":0.0,"y":0.0,"note":null}],
"outside_doors_seen":0,
"wall_types_marked":true|false,"wall_types_how":"tags on walls, or hatch or colour with a key, or null",
"new_and_existing_told_apart":true|false,"new_existing_how":null,
"printed_scale":"as printed" or null,
"could_not_read":["short plain notes"]}
"between" uses room ids. x and y are the rough middle of the room (or the door). Before you answer, go over plan.png once more, corner to corner, and check that no space or door is missing and none is written twice.

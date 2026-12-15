# Causes of accuracy loss: F-007 and F-002 (15 Dec 2026)

One cause = one mechanism. Gap ids are rows of gaps.md (scored on main affa01e, drawn-set-v2, pair judge count-once with pull;
F-007 v3 and v2 drafts, F-002 v3 draft; G078-G086 are test 1 misses of the r7 inventories). Class: GENERIC (any job with the
element), COMMON-SPECIFIC (a feature many jobs have), ONE-OFF (this job's drawings or the firm's habit). Status: open; fixed:
synthetic only (a merged fix passes its synthetic case but the real run still shows the gap or did not reach it); held on real
run; not ours. Money: not scored (no rates in the cloud ideal set).

| id | mechanism | class | reason | stage | gaps | lines | jobs | fix | status | old vs new (F-007) |
|---|---|---|---|---|---|---|---|---|---|---|
| K1a | No finish entry for one storey (floor or ceiling) | GENERIC | any multi-storey job | inventory | G035, G037, G038, G039, G052, G078, G079 | 5 | F-002, F-007 | W1.46, W1.64, W1.73 | fixed: synthetic only, W1.73 (rule `roomfinish`; F-007, F-012 not rerun) | R4 (v2 side) as K1b |
| K1b | One unspecified floor finish entry per storey; the firm has one line per finish or room | GENERIC | any job with more than one floor finish | inventory/judge | G002, G003, G004, G005, G071, G072, G073, G074 | 8 | F-002, F-007 | W1.59 (C13), W1.64, W1.73 | fixed: synthetic only, W1.73 (floorsplit changed 0 entries in r7 F-007 v3-a: a printed screed counted as a finish named; fixed, and rule `roomfinish`) | R4 3.2.1 firm 116.72 m2: old 98.09 / 97.65 (10-25%), new not found / not found |
| K2 | Judge leaves our wall finish line in no group | GENERIC | any job with wall finishes | judge | G014, G015, G050, G051 | 2 | F-007 | none | open | R20, R21 3.1.1 group 106.08 m2: old p120 92.25 (10-25%), new not found |
| K3 | Draft sums wet and dry rooms into one line | COMMON-SPECIFIC | wet and dry rooms | draft | G076 | 1 | F-002 | W1.64 | fixed: synthetic only | - |
| K4 | Wall finish measured on an assumed basis | GENERIC | any job with wall finishes and no stated basis | house | G048, G049 | 2 | F-007 | none | open | R18, R19 3.1.1 group 414.67 m2: new v3 375.71 (within 10%) beats old 161.16 (>50%) |
| K5a | No foundation run entry in m | GENERIC | every new build or extension | inventory | G001, G034, G086 | 1 | F-007 | W1.59 (C7) | fixed: synthetic only (r7: 1 of 4 inventories has a 1.1.1 m run) | - |
| K5b | No skirting entry in m, or no skirting decoration entry | GENERIC | every job with rooms | inventory | G019, G056, G075, G080, G085 | 2 | F-002, F-007 | W1.64, W1.73 | fixed: synthetic only, W1.73 (rule `roomfinish`: skirting per storey in m, decoration for a painted kind) | R26 3.2.1 firm 145.84 m: old 164.92 / 140.65 (10-25% / within 10%), new not found |
| K5c | No abutment flashing entry where a glazed roof meets a wall | COMMON-SPECIFIC | glazed roofs and lean-tos are common | inventory | G070, G081 | 1 | F-002 | W1.59 (C7), W1.64 | open (test 1 detects it (W1.59 C7, W1.64); r7 still misses it) | - |
| K5d | No entry in m for work where the extension meets the existing house | COMMON-SPECIFIC | every extension joins a house | inventory | G066, G068 | 2 | F-002 | W1.64, W1.67 | open (W1.67 narrowed the rule to a printed joint; r7 F-002 not flagged) | - |
| K5e | Element listed only in m2 or nr; the firm line needs m | GENERIC | any element NRM 1 lets a firm measure in more than one unit | inventory | G020, G057 | 1 | F-007 | none | open | R27 2.6.1 firm 19.81 m: old 15.94 / 12.75 m (10-25% / 25-50%), new unit (ours 19.2 m2) |
| K6 | Wall runs read from the picture: block and stud kinds on shared fills, heights assumed | GENERIC | any PDF without CAD layers | scan | G008, G009, G012, G013, G042, G043, G046, G047 | 4 | F-007 | W1.60 (C8a) | fixed: synthetic only (C8a kinds only; heights (C8b, P183) not done) | R16, R17 2.7.1 stud group 87.96 m2: new v3 67.83 (10-25%) beats old 63.06 / 44.98 (25-50%) |
| K7 | No wall runs on the sheet; the house measured another wall | COMMON-SPECIFIC | small jobs with picture-only sheets | house | G069 | 1 | F-002 | none | open | - |
| K8 | External faces measured net from FFL; the firm measured gross | ONE-OFF | firm's measuring habit; wait for the NRM 2.5.1 rule card | house | G010, G011, G044, G045 | 2 | F-007 | none | open (our cards say NRM 1 2.5.1 does not deduct openings: change our draft, not the firm line) | - |
| K9 | Symbols call miscounts services points or sums kinds into one line | GENERIC | any job whose services are drawn as symbols | scan | G023, G024, G025, G027, G033, G060, G061, G062, G065 | 5 | F-007 | none | open | R36 5.8.3 firm 10: old 10 / 10 (within 10%); R37 firm 5: old 6 / 6 (10-25%); new one line 37 vs group 29 (25-50%) |
| K10 | Legend key row sent to the wrong or a shared node | GENERIC | any job with a legend | inventory | G026, G030, G064 | 2 | F-007 | W1.59 (C1), W1.60 (C1c) | fixed: synthetic only (r7: no twin socket or external light node in 4 of 4 (K11)) | R49 5.8.2 firm 10: old 10 / 10 (within 10%), new 1 (>50%) |
| K11 | Twin check makes the rung5 and legend25 rebuilds fail; items fall to the catch-all | GENERIC | any job with a twin item | inventory | G084 | 1 | F-007 | none | open | - |
| K12 | One consumer unit on two nodes | GENERIC | every job with services | inventory | G029 | 1 | F-007 | W1.63 | held on real run (W1.63: one node in 4 of 4 r7 inventories; the check breaks the rebuild (K11)) | - |
| K13 | House misses a basin in one wet room | COMMON-SPECIFIC | wet rooms on most jobs | house | G022, G059 | 1 | F-007 | W1.60 (C3) | fixed: synthetic only | R33 5.1.1 firm 5: old 5 / 5 (within 10%), new 4 / 4 (10-25%) |
| K14 | Type question entry never measured by the house | GENERIC | any element with a type question | house filter | G021, G058 | 1 | F-007 | W1.59 (C6) | held on real run (W1.59 C6: r7 inventories list wet_ufh_m2 in 4 of 4; house side not rerun) | R29 5.6.1 firm 116 m2: old 108.21 / 103.36, new v3 not found, v2 103.2 |
| K15 | Judge leaves remote-switched sockets out of the group | GENERIC | any split services line | judge | G031, G032 | 2 | F-007 | W1.61, W1.63, W1.65, W1.66 | open (pull fixes W1.61-W1.66 rescored; still out on v3) | - |
| K16 | Judge pairs across units (merged into K5e: the pairing is right, the m entry is missing) | GENERIC | any element with lines in two units | judge | - | 0 | - | none | not ours (see K5e) | - |
| K17 | No foundation depth printed: a question (correct under rule 4) | ONE-OFF | this job's drawings lack the depth; the question is right | house | G006, G007, G040, G041 | 2 | F-007 | none | not ours (rule 4: a question is right) | R11 1.1.1 firm 7.81 m2: old p120 8.78 from a guessed depth (rule 4), new 1-item question |
| K18 | Item named on no transcript, or the drawings print a count the firm line does not use | ONE-OFF | firm's habit on this job | inventory/judge | G016, G017, G018, G053, G054, G055, G028, G063 | 4 | F-007 | none | not ours (not on drawings or doubtful tag) | - |
| K19 | Floor insulation measured over about one eighth of the area | ONE-OFF | this job's sheets | house | G036 | 1 | F-007 | none | open | - |
| K20 | Room inside area 32.4 vs firm 37.0 | ONE-OFF | this job's sheets | house | G067 | 1 | F-002 | none | open | - |
| K21 | Line left as a 1-item question; the firm line is in m | ONE-OFF | unclear from the sheets | house | G077 | 1 | F-002 | none | open | - |
| K22 | Stairs listed as questions only (group 2.4 empty) | GENERIC | any job with stairs | inventory (test 1) | G082 | 1 | F-002 | test 1 group rule | open (test 1 detects it) | - |
| K23 | Door row held only by the catch-all node | GENERIC | any legend door | inventory (test 1) | G083 | 1 | F-007 | none | not ours (drawn, no firm line) | - |

Rows in gaps.md: 86. Causes: 28 (K16 merged into K5e, no gaps left).

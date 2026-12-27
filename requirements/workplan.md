# Work plan

Item IDs: `W<area>.<n>`. The manager edits this file. Finished items are removed (git keeps them). Next free:
`python tools/next_id.py w`. Since the clean slate ([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md))
only items for the BIM-model route, the scoring and the gates stay here.

## Roadmap to the pilots ([ADR 0112](../decisions/0112-both-pilot-firms-first.md))

Both pilot firms, in this order. The lists stay with us until there is something functional; only then does an estimator at a
firm look (Florin, 26 Dec).

| Step | What a firm gets | For | State |
|---|---|---|---|
| 1 | a rough list: outside walls and their openings, one job (W1.226) | first firm | done on F-013 (26 Dec), by the prototype |
| 2 | inside walls, rooms, inside doors, wall type and status (W1.227) | both | **next** after W1.230 ([ADR 0115](../decisions/0115-rooms-next-inside-the-outside-walls.md)); designed; partitions by type (W1.228) and rooms (W1.232) built |
| 3 | wall, floor and ceiling finishes, from the rooms | both | not designed |
| 4 | floors, roof, foundations and the rest | first firm | not designed |
| 5 | one live tender with each firm | both | after the holdout score |

## The grid: every piece on every practice job

One loop for every piece, and what "functional" means: [ADR 0116](../decisions/0116-what-functional-means-and-one-loop-for-every-piece.md).
Updated after every run. `yes`: run, result in the row's page. `-`: not run. `n/a`: not in that job's scope.

| Piece | F-002 | F-005 | F-007 | F-008 | F-009 | F-011 | F-012 | F-013 | B-002 | B-004 |
|---|---|---|---|---|---|---|---|---|---|---|
| Outside walls, windows, outside doors (prototype) | - | - | yes | yes | yes | - | yes | yes | n/a | n/a |
| Heights found by code (W1.230) | - | - | yes | yes | prints few | - | yes | no readable text | - | - |
| Partitions by type (W1.228) | - | - | - | - | - | - | - | - | one floor | - |
| Rooms: **not passed, 71% sure on unseen floors, mark 80%** ([W1.249](../architecture/design/bim-model-inside.md#result-of-the-fresh-run)); stopped by the loop's own rule, two rounds without a gain (W1.232; run blind in W1.236; now with two looks of the AI, open lines ended, rooms that rest on one marked, wall ends run on, [W1.246](../architecture/design/bim-model-inside.md#result-of-ends-run-on); then [W1.248](../architecture/design/bim-model-inside.md#result-of-one-word-one-slit) on B-004; unchanged by [W1.247](../architecture/design/bim-model-inside.md#result-of-outside-corners)): held as sure, reading 1 / 2, mark 80%; floor and ceiling on B-002 only | - | yes, 50% / 50% | yes, 82% / 82% | yes, 65% / 60% | yes, 83% / 83% | yes, 93% / 100% | yes, 77% / 77% (tuned on); first floor 92% / 92% | - | one floor, tuned on; not run since W1.232 | middle floor 95% / 90%; ground floor 81% / 81% (both known beforehand) |
| Inside doors (W1.254: the BIM model takes them; no door read from a drawing yet) | - | - | - | - | - | - | - | - | - | - |
| Finishes from rooms | - | - | - | - | - | - | - | - | - | - |

Next, in order: the count of rooms, areas and doors on all 10 jobs, frozen (W1.234); rooms fixed and on `main` (W1.233);
rooms on B-004, then on the first firm's jobs, code unchanged; the causes counted; then the biggest one fixed. Rooms stopped
(27 Dec); inside doors are next (W1.254). Six unread floors stay shut until doors are built, then one fresh run scores both.

## Area 1: the BIM-model route and its scoring

| ID | Item | Who | State |
|---|---|---|---|
| W1.226 | First rough list from the BIM model, F-013: outside walls, windows, outside doors (prototype, off `main`) | worker | done (26 Dec): 6 of 8 lines within 10%, not blind; list, readings and code in S3 `takeoff/bt-cloud/proto-w1.226/` |
| W1.228 | Step 1 of that design: new partitions by type on one plan of B-002, a rough list for the second firm; the BIM model's part is product code, the reading stays scratch | worker | built (26 Dec), both marks passed: [result](../architecture/design/bim-model-inside.md#result-of-step-1); on `main` |
| W1.230 | Heights found by code, **finders on `main`** (26 Dec), matching a height to its wall not built: level finders for elevations and sections ([whole job, heights](../architecture/design/bim-reader-job.md#5-heights)), on drawn sheets, then on 5 work jobs | worker | done (26 Dec): 14 of 35 heights the AI read are confirmed as printed |
| W1.231 | Wall tables of the outside, made blind by hand from printed numbers only, against our BIM model: F-007 twice, F-012 once | estimator sessions, manager compares | done on totals (26 Dec, [handover](handover.md#next)): one real slip found, in how lengths were scored. Next use: the first run that saves its walls one by one |
| W1.232 | Rooms in the BIM model, found by code between the walls; the floor check; one floor of B-002 | worker | done (26 Dec), via W1.233: 9 of 9 named rooms held, within 3.6% of print, repeat 8 of 9, not blind: [result](../architecture/design/bim-model-inside.md#result-of-step-4) |
| W1.233 | W1.232's four open findings fixed, and the same kinds of fault looked for in the whole diff | worker | done (26 Dec): review `ship`, no number on the B-002 list moved |
| W1.234 | A blind count of every practice job, frozen: rooms, printed areas and sizes, inside doors, floor by floor | worker | in progress (26 Dec) |
| W1.235 | The floor check asks about a space open where an outside wall is missing or refused, named or not | worker | built (26 Dec): on B-002 it asks about the large room and the refused wall; 4 new questions, 2 of them no missed room (P275); no area moved |
| W1.236 | The rooms reading run, code unchanged, on one plan each of B-004, F-012, F-007, F-009; every miss given one cause | tester | done (26 Dec): both marks failed on all four; 53 of 69 misses are a wall refused by the BIM model, 40 of them by `no-crossing` (P277): [result](../architecture/design/bim-model-inside.md#result-of-step-5) |
| W1.237 | Found pieces and traced walls settled into one set before any is offered (P277): `bim/reader/job/settle.py` | worker | done (26 Dec), its last review finding fixed in W1.238: rooms held on the same saved readings 15 / 23 before, 36 / 33 after, of 81; fresh readings 38 / 31; next causes: `faces-parallel` (P278), walls not found (P279): [result](../architecture/design/bim-model-inside.md#result-of-the-settling) |
| W1.238 | The list of what gave way in `settle.py` holds no false entry: rounding is no move (second review finding of W1.237) | worker | done (26 Dec): 17 false entries gone from the lists of 10 replays; no wall, room or score moved |
| W1.239 | Each face of a wall measured on one drawn line, the wall cut where a face steps (P278): `bim/reader/job/faces.py` | worker | done (26 Dec): rooms held on the same 16 saved readings 138 before, 180 after, of 324; fresh readings 47 / 36 of 81; two floors not seen before 15 / 28 of 43; next cause: walls not found (P279): [result](../architecture/design/bim-model-inside.md#result-of-one-line-faces) |
| W1.240 | Room names, areas, sizes and the room list read from the page's text; a held room with nothing printed is "not checked" (P281): `bim/reader/job/room_names.py` | worker | done (26 Dec), its second review's findings settled in W1.241: names read 421 of 465 on 24 plans not used to build it, 154 of 161 on the replayed ones, no number wrong; on 30 saved readings no scored room is held over 10% out with no flag (12 before; W1.250 finds 3 merged rooms with no flag); rooms held 306 before, 288 after, of 572; 185 checked, 103 with nothing printed; next: walls not found (P279): [result](../architecture/design/bim-model-inside.md#result-of-room-names) |
| W1.241 | Every area on a sheet is tied to a name, in the room list, or listed as "area read, no name"; the list names each area's source; a strength is no room number (P284, part) | worker | done (26 Dec): the 30 readings built again, every room result as in W1.240: [as built](../architecture/design/bim-reader-job.md#room-names) |
| W1.242 | The AI is asked for whole walls, each found strip shaded on the picture, then looks again once at what code shows is still open (P279): `proto/w1232/look_again.py` | worker | done (26 Dec): three jobs never run before 36 / 39 of 48 rooms held; the six floors 57 / 57 before, 90 / 87 after, of 124; wrong areas with no flag 3 / 4 (corrected in W1.250; P280): [result](../architecture/design/bim-model-inside.md#result-of-two-looks) |
| W1.243 | W1.242's page says what the repo code does; the limits stand beside the counts | worker | done (26 Dec), PR #176 |
| W1.244 | An open line ends where the sheet prints one room; an edge along a held wall names it (P280): `bim/reader/job/open_lines.py` | worker | done (26 Dec), saved readings built again: wrong areas with no flag 3 / 4 before, 2 / 2 after (corrected in W1.250); six floors 90 / 87 to 94 / 91 of 124; three new jobs unchanged, 36 / 39 of 48: [result](../architecture/design/bim-model-inside.md#result-of-the-open-lines) |
| W1.245 | A room that rests on an open line, with nothing printed to check it, is held as assumed; one question for each line (P287) | worker | done (26 Dec): no room lost; held as sure on three new jobs 36 / 39 to 30 / 33 of 48, on six floors 94 / 91 to 92 / 88 of 124: [result](../architecture/design/bim-model-inside.md#result-of-the-marks) |
| W1.246 | A wall's end that stops a slit short is run on to the wall it meets, where the AI said the gap is closed (P279, first part): `bim/reader/job/ends.py` | worker | done (26 Dec), saved readings built again, looked at beforehand: held as sure on three new jobs 30 / 33 to 33 / 33 of 48, on six floors 92 / 88 to 100 / 99 of 124; no room lost: [result](../architecture/design/bim-model-inside.md#result-of-ends-run-on) |
| W1.247 | Outside walls run to where their middle lines cross, scraps a longer one covers left out, the storey closed after its rooms: `bim/reader/job/corners.py` | worker | done (26 Dec), saved readings built again, looked at beforehand: the ring closes in 3 of 18 readings (none before), nothing inside it unheld; rooms unchanged; a wall that steps cannot pass `walls-close` (P289): [result](../architecture/design/bim-model-inside.md#result-of-outside-corners) |
| W1.248 | A second end's word counts only on its own slit (P288); a scrap of leaf in the corner of two walls costs no whole wall (P279, part) | worker | done (26 Dec), saved readings built again, chosen from them: see [result](../architecture/design/bim-model-inside.md#result-of-one-word-one-slit) |
| W1.249 | Thin glass screens asked by id and held as edges; a gap prompt in general words; then a fresh run, frozen first: `bim/reader/job/screens.py`, `proto/w1232/glass.py` | worker | done (26 Dec): four unseen floors, found 82 / 84 and sure 60 / 60 of 85 (71%, mark 80%), one wrong area with no flag (closed in W1.250), ring closed on none; glass: 2 more found on each of two known floors, none on the unseen: [result](../architecture/design/bim-model-inside.md#result-of-the-fresh-run) |
| W1.250 | No wrong room area in silence: gaps said closed that stand open are asked about (P290), the scorer counts two rooms held as one, lines of a screen joined with no rounded keys (P291): `bim/reader/job/left_open.py`, `proto/w1236/merged.py` | worker | done (26 Dec), 30 saved readings built again, all known floors: no room lost, sure unchanged; wrong areas with no flag on the four floors of W1.249 1 / 0 before, 0 / 0 after; one left on F-012 in both readings; counts of W1.242 to W1.248 corrected: [result](../architecture/design/bim-model-inside.md#result-of-no-silent-gap) |
| W1.251 | Each line of our own across a room asked about by id, "one room or two", and taken away where the sheet shows one (P280) | worker | dropped, never merged (27 Dec): sure 60 / 60 to 62 / 62 of 85 on known floors, by a rule fitted on one of them (F-005); false lines by one eye 35 / 35 to 26 / 26. Two "fix first": a text code cannot place counted as the one name; then missing tests (records 878ffdc8caf2, da33d9fa1780, on the branch `claude/bim-w1.251`, local only, never pushed) |
| W1.252 | The same change with a drawn case for each guard | worker | dropped, never merged (27 Dec), same numbers. Two "fix first": guards with no case; then an area printed with no name did not stop a join (records 09d2d32fad0c, eb25e737e836, on the branch `claude/bim-w1.252`, local only, never pushed). One reason under both: a list of what may stop a join always missed a text. Redesign rule in P280 |
| W1.253 | Printed areas that do not fit: a cause for each room on the 30 saved readings, before any code (P286) | worker | done (27 Dec), no code: 28 / 27 rooms; the cupboard cause holds 5 / 4, all on F-008, and each cupboard prints its own area, so the change as ordered wins none: [brief](briefs/W1.253.md) |
| W1.254 | Inside doors, part A: what the frozen count holds, how many doors have a wall held to stand in, the marks and the plan, before any code; then the build | worker | measured (27 Dec), no code: 251 doors on 13 known floors; a held wall between the right two rooms for 224 / 227 (89% / 90%); a size printed by 24, on 2 jobs, none on B-004: [brief](briefs/W1.254.md). Part B, first PR (27 Dec): the BIM model's opening add takes mark, leaf, leaf size, fire rating and status, with `leaf-size` and `status-unanswered`; doors counted by size. Door schedules found in our storage for B-004, F-005, F-008 and F-011. The finder is next, on B-004 and F-007 |
| W1.255 | Drawn cases use made-up values; the rule written in [testing.md](../architecture/design/testing.md#made-up-values) and the brief template | worker | done (27 Dec), no behaviour changed: [brief](briefs/W1.255.md) |
| W1.151 | Drawing reader: PDF drawings to a BIM model, saved as an IFC file ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md), [drawing reader](../architecture/design/bim-reader.md)) | worker | in progress (increment 2: walls on the generated Duplex plans) |
| W1.152 | Clean slate: remove the old route, the old plugin and the night run; docs, ADRs and lists cleaned ([ADR 0095](../decisions/0095-clean-slate-for-the-bim-model-route.md)) | principal engineer | in progress (17 Dec) |
| W1.159 | Always-valid BIM model: one add API; every add checked by plain code and refused with a reason (a door in a wall and narrower than it, wall ends join, rooms close and match the printed area, a storey's room areas sum to its floor area) ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 5) | worker | next: add contract and wall checks 1 to 7 built (W1.161 part A, [bim model](../architecture/design/bim-model.md)); doors, windows, rooms not yet |
| W1.161 | Full circle, step 1 ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 10, D5, D17, D18): the BIM model's add contract and checks 1 to 7 (first part of W1.159); a basis on every number; the firm-style sheet; the drawing reader into the BIM model validator. The wall quantity and the draft line left this step ([ADR 0098](../decisions/0098-drawing-to-bim-model-first.md), proposed). No AI. Stop rule D14 | worker | done locally; carried on in W1.167 (PR #108 superseded) |
| W1.167 | The drawing reader's look-again rounds tested on tiny sheets; a refused dimension string asks a question; the score of our BIM model against the original (rules frozen first), run on the Duplex ground floor ([ADR 0098](../decisions/0098-drawing-to-bim-model-first.md)) | worker | in progress |
| W1.162 | Work-set survey ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) D16): the 8 work-set jobs only, never the holdout; drawing kinds, counts, vector or picture, style (line weights, hatching, dimensions, text). Numbers and kinds only in git; the generated Duplex set is matched to it | worker | next |
| W1.160 | Quantities from the BIM model: plain code from geometry under our NRM-based measuring rules, one named rule per quantity, each with its source ([ADR 0094](../decisions/0094-route-builds-a-bim-model.md) decision 4) | worker | next: not built, no design doc yet; after W1.159 |
| W1.86 | Expected set ([ADR 0085](../decisions/0085-expected-set-in-our-terms.md)): the firm's drawings-only take-off rewritten once in our terms, approved by Florin, then the static answer key | worker | built on invented jobs; first real job next |
| W1.16 | Eval runner and scorer on Florin's laptop ([evals](../architecture/design/evals.md)) | manager | built; no default drafter until the BIM route drafts |
| W1.11 | NRM 8-word-run hash list from the private copy, for the commit gate (ADR 0049) | loop engineer | later |

## Area 3: quality

| ID | Item | Who | State |
|---|---|---|---|
| W3.1 | Eval: compare a draft with an estimator's own take-off, element by element | tester | later |

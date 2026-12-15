# 0089. Code measures room finishes: the model names rooms and finishes, code multiplies

Date: 2026-12-15. Status: **proposed** (the manager's brief W1.107, night run, ADR 0039; Florin to accept). Not built.
Item W1.107. Evidence: W1.103 noise run, W1.106 diagnosis (S3 `bt-cloud/w1106/REPORT.md`), cause K44
([causes](../evals/findings/causes.md)). Design: [extract](../architecture/design/extract.md),
[rules register](../architecture/design/rules-register.md) ("Wall finishes and ceilings against code geometry").
Copy for Florin beside the evidence: S3 `bt-cloud/w1107/DESIGN.md`.

## Context

The house measures wall finishes and ceilings by hand in the model: perimeter x height less openings, room by room,
and ceilings as room areas. The same inputs gave two different answers (W1.106, F-012, numbers only):

| Line | Run 1 | Run 2 | Answer | Why run 1 was off |
|---|---|---|---|---|
| plasterboard finish (R67, R71, R72) | 228 m2 | 720 m2 | 758 | took the inner face of the external walls only |
| ceiling paint (R101) | 565 m2 | 429 m2 | 422 | took the roof storey's whole outline, eaves voids in |
| F-007 plasterboard split (R18, R19) | GF 243, FF 245 | GF 222, FF 266 | GF 218, FF 197 | room choices: open sides, assumed perimeters |

Code already holds every number these lines need: room perimeters and areas (wall runs `WR-<ref>/rN`, room sizes
`RS-`), printed room areas (the scan), storey heights (the frame), opening sizes (the door and window schedules).
W1.107 built three checks that catch a wrong run and send it back (A, B, F). A check catches noise; it does not
remove it, and each send-back costs a fix turn.

## Decision (proposed)

The model stops multiplying. It names, per room: the room (a code room id where one exists, else the printed
chains), the finish of each surface (wall, ceiling, floor; by layer), the openings in it (schedule tags), and any
part not finished (a tiled wall, a sloping ceiling and its share). Code computes:

```mermaid
flowchart LR
    m["model (int call)<br/>per room: code room id,<br/>finish per surface + layer,<br/>openings (tags), exceptions"] --> c["code<br/>wall = perimeter x height - openings<br/>ceiling = area (x slope where named)<br/>floor = area"]
    wr[("WR- rooms<br/>RS- rooms<br/>printed areas")] --> c
    fr[("frame heights<br/>roof slope")] --> c
    sch[("door / window<br/>schedules")] --> c
    c --> q["house quantities<br/>basis: written by code"]
    m -- "a room with no code room<br/>and no chain" --> ask["question (rule 4)"]
```

1. **Rooms are code's.** A room is a code room (WR-, RS-) or a room the printed chains size (the model cites the
   chain ids, code computes). An open side follows the wall runs: the code room is measured once for the joined space.
2. **Finishes are the model's.** Which finish, which layer, which rooms: read from the plans, finishes schedule,
   spec. A finish on part of a room's walls (tiles to 1.2 m) is named as an exception with its printed size.
3. **Code multiplies.** Wall = perimeter x the storey's height less the openings the model names (schedule sizes);
   ceiling = the room's area, x the roof's slope / plan where the model names a sloping ceiling; floor = area.
4. **No number without a source** (rule 4): a room with no code room and no chain is a question, never a guess.
5. **A, B and F stay** as guards for what the model still measures by hand (rooms on picture plans, exceptions).

## Consequences

- The W1.106 swings in wall finishes and ceilings go: two runs that name the same rooms give the same numbers.
- The model's answer gets shorter (names, not arithmetic); a new prompt version (`house.v17.md`), never an edit.
- Needs: a room list per storey in the house's input (code rooms with ids, perimeters, areas; picture plans have
  none yet: F-007's rooms come from chains), an opening size per schedule tag, a `room_finish` answer shape and its
  validator in `extract/measurement/`.
- Risk: code rooms are wrong where the wall runs are (F-012 sf: rooms include cold lofts, W1.93 rule 2). The
  ceiling band (B) and the communal check stay to catch them.
- Measured by a rung (ADR 0033, 0036): two drafts a side on the work jobs; kept only if better on McNemar.

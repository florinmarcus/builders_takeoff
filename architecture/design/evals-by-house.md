# The table by house (W1.551)

> Where am I: [architecture](../ARCHITECTURE.md) → [evals](evals.md) → **this page**. What is measured, and when a change is better: [the standard](evals-standard.md).

How far off we are, [net and gross](evals-standard.md#what-we-measure), and how much of it the draft warned of: for every house, by one tool. **Built: the floor of rooms, the [lengths of walls](#walls-metre-by-metre), the [number of doors](#doors-one-by-one), and the verdict.**

```mermaid
flowchart TD
    m[("our own measure,<br/>a plain file")] --> r["rows, by place alone: ours<br/>beside the true rooms"]
    l[("list.json")] --> p["plain(): our lines, their outlines,<br/>their open questions"] --> r
    r --> s["over, under, missed<br/>= NET and GROSS"]
    k["KINDS: what each<br/>question can move"] --> w
    s --> w{"each m2 of the gross"}
    w -- "a question is about<br/>that very room" --> a["warned of"]
    w -- "within 5% and<br/>under 1 m2" --> b["small"]
    w -- "else" --> c["SILENT"]
    a & b & c --> h["the table by house"]
    h -- "old beside new" --> v["better, worse,<br/>or not proven"]
```

```
uv run python -m evals.net_gross plain OURS.json P-009=RUN [P-010=RUN ...]           # our file, out of runs that are done
uv run python -m evals.net_gross MEASURE.json --new OURS.json [OURS_2.json] [--old ...] [--saved]
```

- **A row.** A space of ours goes to the one true room it shares most area with, if at least a tenth of it lies there. A true room that one space of ours covers by half or more joins that space. What hangs together is one row, with one sum of ours and one true sum. So two rooms run together cost what their sum is off, and the table says beside it how many such rows there are.
- **Which question warns** is read from `KINDS` in `bim/joblist/doubts.py`, by the architect's ruling on [#482](https://github.com/florinmarcus/builders_takeoff/issues/482): of a room we hold, one that can change a floor area and names that room; of missed rooms, one that can add floor, as the next point says; or a space that the draft names there as not counted. A question that would stand there even if we were right warns of nothing (`SAYS_NOTHING`). One such question on one line warns of its whole row.
- **How much a question on missed rooms warns of.** Each missed room that the draft does not name is taken by itself: a question at a place in it, or within 0.5 m of it where the place is in no true room, as on a wall, warns of it up to the m2 it says; with no amount, of all of it. In one room two spaces in no room add up, as they never overlap; of two kinds of question the larger counts, as both may be about the same floor. What is asked there above the room itself may be other missed rooms of that floor, as one open space may hold several, and so may an amount with no place. What a floor check says is not filled is never added on top. A question with its place elsewhere, or in a room that is named already, warns of nothing.
- **An older list** does not say how many m2 a space in no room has. Then net and gross are printed, the silent part is not ("not comparable"), and the verdict says nothing of it on that house: so it is never "better" then, as the silent part may have gone up. The silent part of the other houses is compared as ever, and a rise there makes it "worse". No house is played again for it.
- **Small** is within 5% and under 1 m2: not warned of, and not called silent.
- **One reading alone is told as a blind set is**, two things and never one number (Florin, [#482](https://github.com/florinmarcus/builders_takeoff/issues/482)): did it run, with each floor that did not, its m2 and why; and net and gross of the floors that ran. A floor that was read badly has run: its error stays in.
- **Why a floor did not run** is taken from [the run's status file](run.md#the-status-file), from its last start; with none there, "why: not written down". A run that broke off has no draft: none of its floors ran. Code picks one of seven fixed reasons: the run's own words may hold a file's name, so they are neither printed nor kept in our file; they stand in the status file.
- **Beside another version a floor or a house we did not read is missed whole**, else a change that makes hard floors stop would look better; warned of only where the draft says that it was not measured.
- **Ground that nobody measured** is in no sum. What we hold there is told beside.
- **The verdict** is the table ["Is a change better?"](evals-standard.md#better-or-worse), by the overall gain. It says all together in m2, how many houses got better and how many worse, whether the two ways disagree, and each house that got worse, or has more wrong with no word, with its m2. Of two readings a side the mean counts, and the larger difference between two of one side is the noise. A floor that ran in every old reading and not in every new one has stopped running.
- **It stops** where the rows do not hold every m2 of both files once, where net is not ours less true, where warned, small and silent are not the gross, where the rooms of our list do not add up to its own total, at a house or floor that the measure does not have or that stands twice, and at a kind of question or of space that it does not know.
- **Out of our own list** (`plain`): `list.json` holds each question as data under `doubts`, written by `doubts.as_data`: its kind, floor, what it names, its place, how many m2 may be missing where that is known as it is made, and whether it is settled. Nothing is read out of words. A list made before W1.551 has no such key: the tool stops, and the house is played again. A floor of the first stop that is on no list was not measured, and the draft says so, so it counts as told. OURS.json holds outlines of real drawings: keep it outside every checkout. The [replay](evals.md#replay) does not see the key, so it is no move.
- **Who runs it.** The scoring session: the measure stays shut to the builders. The tool opens the files it is given, and no storage. It prints house ids and m2, no name and no place.
- **A vague warning.** A question of the reading that we have no kind for is `reader`, whatever it asks: one about a room's name alone counts as one about the room. It is kept as a warning, and a column says how many m2 rest on it alone (P1462).

## Walls, metre by metre

```
uv run python -m evals.net_gross_walls MEASURE.json --new OURS.json [OURS_2.json] [--old ...] [--saved]
```

OURS.json is the same file. The rules are the scorer's, fixed by hash on [#482](https://github.com/florinmarcus/builders_takeoff/issues/482) before the fresh run.

```mermaid
flowchart LR
    t["a metre of<br/>a true wall"] --> n{"one of ours beside it:<br/>of the same kind, 300 mm or<br/>less off, turned 5 degrees or less?"}
    n -- "yes, the nearest" --> h["held: counts<br/>once on both sides"]
    n -- no --> m["MISSED"]
    o["a metre of ours<br/>that holds none"] --> v["OVER"]
    m --> a{"near a wall that a<br/>question names, a wall read and<br/>not held, or a loose end?"}
    v --> b{"does a question name this<br/>wall, or is a loose end near?"}
    a & b -- yes --> w["warned of"]
    a & b -- no --> s["SILENT"]
```

- **Three tables, by one rule**, each with its own verdict, and never added together:

| Table | What it holds | Laid beside each other along |
|---|---|---|
| inside walls | | their middle |
| outside walls | open air on the other side, or earth, which is told beside | the outer face |
| shared walls | something built on the other side that is not of this job: a neighbour's house, a corridor, a shaft | the near face, the one in the room |

- **A wall of the wrong kind** is missed in the one table and over in the other, as the draft asks for the wrong thing there. Beside both stands how many metres are the same ones, and what they are called.
- **Metres, not walls**: into how many pieces either side cuts a wall does not matter. So there is no "under": a wall too short is missed for the rest.
- **Two parts, no "small"**: a wall 20 mm too long is silent by 20 mm. What lies in pieces under 0.15 m is added up beside the table.
- **What warns**: a question that can change that length and names that wall, for every metre of it that is over; for what is missed, such a question on any wall of ours within 0.5 m of it. A wall read and not held warns of one missed wall: the one at its place, or with no place the one with the least missed. An outside wall not held is one wall, outside or shared: it warns in one of the two tables, not in both.
- **An open ring** warns of a whole straight stretch, missed or over, that comes within 0.5 m of a loose end. Its question names every outside wall of the floor, so those names count for nothing.
- **A side shared only in part**: a person gave metres and no place. They are laid where the truth has shared metres beside that side, and what is left of them where the side begins. **It favours us**, so the table says how many metres they are.
- **A side that a person said is not of this home** (W1.571) is no wall of ours, as the draft has it on a sheet apart (`our_walls._without`). Of some metres of a side, with no place, they are taken where it begins: a guess that may count against us, never for us. **Not done** (P1475): a room that is not of this home, or not their work, still counts as our floor, and an inside wall that the draft takes off with it as our wall: one too many, against us; no scored run has such an answer.
- **Ours, out of the list**: `around` holds the way round the outside of each floor as the draft's own line has it, and where those walls show in the rooms: wall, from, to, written by the code that makes the line (`quantities.way_round`). So our metres are the draft's. Bare faces will not do: where a wall stops at the side of the next, its end shows and is in no face. On 12 of 32 real floors they were off, by up to 3.67 m; an outline made apart from our code showed the line right on 10 of them, and can say nothing of the two with slanting walls. A list made before has no such key and no score for outside walls, and the tool says so. Where the ring does not close there is no line: each wall counts by its face, and the table says "ring open". Which sides are shared stands in the answer of the [second stop](run.md#a-wall-shared-with-a-neighbour-w1531), not in the list (P1463).
- **Boxing, or "either way" in the measure**: no wall and no mistake. Ours there come out of the count, but a true wall nearer by takes them first. So does "can not tell", where the sheet does not show whether an outside wall is shared.
- **Beside the table** too: metres held 100 to 300 mm off; held rightly and asked about; silent stretches over 1 m, each by the id of its wall.
- **Not measured is no 0.** A floor whose walls nobody measured has `walls: null`, and one where nobody marked what is shared has neither a shared wall nor `shared_marked`: no score, and it is named. So is one kind alone that nobody measured (W1.577, for doors as for walls): where no floor of the house has one of that kind, or where a floor says `"not_measured": ["inside"]`, which wins over what stands there, as it is not whole. Ours of that kind there are in no sum: neither too many nor silent. What nobody can tell ("either way", "can not tell", boxing) does not show that somebody looked. `"looked_for": ["inside"]` says that somebody did and there is none: then ours are too many; of shared walls `shared_marked` says the same. Of doors by number, null for a kind is the same as not measured. A word that is no kind stops the tool.
- **Known limit: a wall not held has no length in the list** (P1463). So it warns of all that is missed of its one wall, also where it was a short piece. It favours us: beside the table stands how many metres are warned of by that alone.
- **Known limit.** Of two pairs the nearer goes first by the middle of the stretch they share, not metre by metre: it differs only where two walls of ours cross beside one true wall.

## Doors, one by one

```
uv run python -m evals.net_gross_doors MEASURE.json --new OURS.json [OURS_2.json] [--old ...] [--saved]
```

```mermaid
flowchart LR
    t["a true door"] --> n{"one of ours of the same kind<br/>0.5 m or less off?"}
    n -- "yes, the nearest" --> h["held, each once"]
    n -- no --> m["MISSED"]
    o["one of ours<br/>that holds none"] --> v["OVER"]
    m --> a{"a question on a door that we<br/>lack there, or on one of ours<br/>1 m or less off?"}
    v --> b{"does a question<br/>name this door?"}
    a & b -- yes --> w["warned of"]
    a & b -- no --> s["SILENT"]
```

- **Two tables**, inside doors and outside doors, never added together. A pair of leaves is one door. **Both wait for Florin's word** ([#482](https://github.com/florinmarcus/builders_takeoff/issues/482)): until then no score of doors by this tool is told as final. Two doors side by side in one opening are two. Windows, and openings with no door in them, are in neither.
- **By place**: the middle of the opening. The 0.5 m is a guess, so the table says how many were held further off than 0.25 m.
- **Of the wrong kind**: missed in the one table and over in the other, and told beside both.
- **What warns**: a question that can change the number of such doors, or add one. Of a door that is over, one that names it. Of a missed door, one on a door of ours within 1 m. Whether a second door stands at one opening of ours (`door_in_front`, `door_before_way`) is asked of that opening: of what is missed within 1 m, and of that door itself where it is over. And each question on a door that is not in the list warns of one missed door more: at its place, or by all the rooms it names, 0.5 m or less off, or with neither any one it may be; once over both tables, as many as can be paired. Questions on a door's width (`no_width`, `schedule`), and that on all the openings of a floor (`openings_asked`), warn of nothing. Where the draft says that a floor was not measured, all its doors are warned of.
- **Where we have numbers and no places**, as of the houses scored so far, the difference by floor is all there is: one missed and one made up cancel unseen. Net is as ever; gross and silent are "at least". Such floors are a sum of their own, and give no verdict. Warned of: as many missing doors as the draft names as lost, no more; one too many is silent, as nobody knows which of ours it is. A floor where only some doors were counted is `"in part"` in the measure: no score, and named.
- **"Either way" in the measure**: nobody can tell its kind. It is in neither table, nor is one of ours that holds it; both are told beside.
- **Ours** is what stands on the draft's lines; the file stops where its doors do not add up to them. Size, type and mark are not scored. Where nobody counted there is no score, and never a 0.
- **Known limit.** The kind `door` asks whether a door is there, or how wide it is (P1464), and no words are read. So it warns always. It favours us: beside the table stands how many are warned of by it alone.
- **Known limit.** Two doors side by side have one place in the list, the middle of their opening, so a wide pair of them can lie over 0.5 m from both true doors.

**Code:** `evals/net_gross.py`: `score`, `verdict`, `plain`; `evals/net_gross_walls.py` and `evals/our_walls.py`, their tests `tests/test_net_gross_walls.py`; `evals/net_gross_doors.py` and `evals/our_doors.py`, their tests `tests/test_net_gross_doors.py`. Tests: `tests/test_net_gross.py`, every size invented and each sum by hand.

## What was refused

Floors that [we do not support](run.md#not-supported), over many jobs (`evals/refused.py`, W1.579): by the name in our list, the largest first, with the m2 in rooms and about how many in no room. It says where the most work would come back if we read such floors.

```
uv run python -m evals.refused P-009=RUN [P-010=RUN ...]
```

It reads the runs' status files, of the last start of each run, and opens no drawing and no measure. A run with no draft stops it, as nobody knows what it would refuse. A floor that a person brought back is not in it. It prints ids, floors by number, names of our own list and m2.

**Old beside new**, `net_gross` says under its verdict what a change refuses (`refused`), of the floors that ran before: those that had 10% gross or more, and those that were under it and are lost, each by name; and net and gross of what still runs, with its m2. Where we have numbers alone, as of doors, the refused floors are named and not judged, as nobody knows their gross. The verdict itself stays as it is: a floor that ran and does not run makes it "worse". The architect judges a change that is meant to refuse by these figures instead, until Florin has agreed on that.

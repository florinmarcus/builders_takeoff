# A wall our code cannot finish

> Where am I: [architecture](../ARCHITECTURE.md) → [drawing reader](bim-reader.md) → [the walls](reader-walls.md) → **this page**. What a fault is, and where it is logged: [when something breaks](faults.md). Why: [ADR 0276](../../decisions/0276-a-wall-our-code-cannot-finish-costs-that-wall.md).

One wall that our code trips over costs that wall, and not its floor (W1.558). It is set aside, told as not held, and the floor is read without it.

```mermaid
flowchart TD
    s["step 04, from its files"] -->|"it ends"| ok["as ever"]
    s -->|"refused, unreadable,<br/>too heavy"| stop["the floor is not measured,<br/>as ever"]
    s -->|"a fault of ours, and the AI has<br/>labelled gaps or spaces already"| stop
    s -->|"a fault of ours<br/>before that"| l["into the log first"] --> i["the same once more, from the same files"]
    l2["without what was in hand,<br/>where the fault says it"]
    i -->|"it ends: the fault<br/>did not come back"| ok
    i -->|"it trips again"| l2
    l2 -->|"it ends"| a
    l2 -->|"no help, or nothing in hand"| h["without all walls and pieces"]
    h -->|"it ends"| n["by halves, till the fewest are found that<br/>the step can do without: the longer half<br/>goes back in first"]
    h -->|"nothing helps"| first
    n -->|"12 tries done,<br/>or too much goes"| first["the first fault:<br/>the floor is not measured"]
    n --> a["those are told as not held;<br/>the rest is as if they<br/>had never been read"]
    a --> r["left_out.json: the next build<br/>of this floor leaves out the same"]
```

- **What can be left out**: a strip the AI calls a wall, a wall it traced, a piece it boxed; by their ids, before the step uses any. No step inside is touched, and none knows of it: a try starts from the files and writes its answers last, so nothing of a try that tripped stays.
- **The fewest** (`fewest.py`): the step is first done once more as it was, as a fault may not come back (a file that was busy), and then it costs no wall. Then what was in hand when it tripped, where the fault says so; else all of them, then by halves. Where one of two would do, the shorter goes, but one in hand goes before it, as it costs one try. With 64 walls one cause takes 11 tries on average and 14 at most, two causes 18 and 24. A try is the whole step, 5 to 349 s on eleven real floors. **At most 12 tries** (`MOST`, the architect's number): then the floor is lost, with its first fault.
- **Left out may be a neighbour of the wall at fault**, so the words never say which one is guilty.
- **Only a fault of ours starts it**, by its kind and never by its words. What stops the first time by plan goes through at once, and so does a floor too heavy. In the search, a try that stops by plan is one that did not help; one that grows too heavy ends the search, with the first fault.
- **Too much**: no room is held; or an outside wall was left out, and the ring does not close without it. Then the first fault is told, and neither a record nor the answers of any try are left: a try that ended wrote a floor with too few walls.
- **The record** `left_out.json`, beside the floor's answers: the ids, the fault, how many tries, and a mark of the walls as read, the sheet and our code. With the same mark the next build leaves out the same at once. With another one, as after a mend, everything is tried again. The glass step, which has the floor built once more in a folder of its own, copies the record with the other files.
- **Only before the AI labels the gaps and spaces.** Its words ("open between rooms", "void", "stair") stand on the gaps and spaces of the build they were given for, by id and place. So once there are words, every later build in the same folder, and in its glass copy, leaves out the same, also when our code was mended since, and nothing new is looked for: a fault that first comes then loses the floor, as it did before W1.558, with its cause told. To have the wall back, the floor is read anew. The [second look](reader-walls.md#two-looks) starts a folder of its own with no words yet: everything is tried again there, on that round's walls. It is not asked about a wall left out, as an answer "drop" would take it away with no word said. How often a fault first comes after the words, on real jobs: not known; the [log of faults](faults.md) counts it from now on (P1476). Taking the words along to other gaps and spaces was built and left out: each review found one more fault in it, the last a stair or a void that would count as floor.
- **The status file** has the ids, the tries and the kind and line of the fault, beside "done". No word of the sheet.
- **A limit on time**: none of its own but the 12 tries. A step that is ended from outside (#577) has its first fault in the log already.

## In the draft

"Our code could not finish the walls here, so it is read without this one, 3.20 m long as read." An outside wall is an outside wall not held, an inside one an inside one ([doubts](quantities.md#doubts)), at its place, with each room that stands within 0.4 m of any part of it. A boxed piece is an outside one where it stands in a wall read as outside. On the second stop's picture it is drawn along its middle in orange, the colour of a thing in doubt, with the words "wall not held". Where an outside wall is left out and the ring closes without it, the house may have closed on less than there is, a bay gone: so that floor's whole area is in doubt too.

"Not measured" names each: "An inside wall our code could not finish: 1.20 m as read, by the Kitchen", or its place in metres where no room held is near (`needs.left_out`).

## Proof

- Floors drawn at random, on the code before W1.553: 149 of 2,473 tripped. In all but 2 the search found what to leave out, one piece in nearly all; 12 of those are not measured all the same, as too much would go: 135 of 149 are read, 91%. The brief's mark was 168 of 173, on another sample from the same code; that one was not played again, and its count had no "too much". Every floor that did not trip gives the same answers, byte for byte.
- On today's code, where no random floor trips by itself: 400 floors are the same with and without the search. With one wall at random that trips, 179 of the 193 floors where it is no wall of the outside ring are read without just that wall, in 6 tries on average and 10 at most; where it is one of the ring, 12 of 207, as the ring stays open. None of these floors had words of the AI.
- `tests/test_left_out.py`: a fault planted in each part of the step in turn; two causes; two walls that trip only together; what holds once the AI gave its words; each stop by plan; each "too much". `tests/test_fewest.py`: the search. `tests/test_left_out_run.py`: a drawn house through the whole run, with a wall that trips the step in its own process.

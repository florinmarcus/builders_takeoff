# Model calls: small, stateless, parallel

> Where am I: [map](../README.md) → [method](method.md) → **this page**. Decision: [ADR 0063](../../decisions/0063-model-calls-small-stateless-parallel.md). Tasks as typed functions:
> [ADR 0064](../../decisions/0064-model-calls-are-typed-functions.md).

## One task (`extract/tasks.py`, `extract/llm.py`; ADR 0064)

```mermaid
flowchart LR
    in["typed inputs"] --> f["task function<br/>keyset_calls / house_calls"] --> r["render prompt vN"]
    r --> c{"--cache DIR or record:<br/>final answer stored?"}
    c -- yes --> out["typed answer"]
    c -- no --> ask["new session: claude -p<br/>(slot: BT_CALL_SLOTS, slots.py)"] --> k{"parse, check"}
    k -- ok --> out
    k -- "errors: fix 1, 2" --> fix["same session: --resume<br/>'your answer is wrong: ...'"] --> k
    k -- "still wrong, or no answer" --> err["ModelAnswerError:<br/>this job's stage fails (exit 3)"]
```

Stateless between tasks; a session never serves a second task. The store keeps the final answer only.

## Inventory (`extract/keyset.py`, `keyset.v2.md`)

```mermaid
flowchart LR
    inp["scan: pages, rows, specs"] --> b["buildings call"]
    inp --> s["sheets x 4 by NRM group<br/>0-1 | 2.1-2.6 | 2.7-4 | rest"]
    inp --> r["rows calls | specs calls"]
    b -- "one building: B1 guess stands<br/>more: calls again, told them" --> m["merge_split"]
    s --> m
    r --> m
    m --> sp["seen_pages"] --> ty["typewords"] --> tw["drop_general_twins"] --> ck["check, patch_key_set, freeze"]
```

All calls start together. Pages over 250,000 characters go in shares, 4 calls a share.

`keyset.v3.md` (W1.47) runs the same calls and the same typed answer (`KeySetAnswer`); only the prompt's rules change. Opt-in: `--prompt extract/prompts/keyset.v3.md`. `keyset.v4.md` (W1.49) likewise: same calls and answer, rules 11 (finishes by type and layer) and 12 (services by type) added.

### The inventory fix turn (W1.75, `extract/keyset_fix.py`, `keyset_fix.v1.md`)

One task after the freeze, opt-in (`route.py --fix-turn`): `keyset_fix.ask(model, misses, inp, ks, dic, job)` ->
the list of answers, one per test 1 miss. `run_task` with `max_fixes=0`: ONE call, its shape only checked (an
`answers` list); each answer is then judged by plain code (`apply_answers`: page evidence printed on the cited page and
naming the item, node in the miss's list, buildings and storeys named or the job's one choice (W1.75 part 2), no quantity), so a bad answer is refused, never fixed by a second turn. No
JSON: `ModelAnswerError`, the stage fails (exit 3) and the route goes on to test 1 as before. Its input is only the
misses, their nodes and the cited pages' transcripts.

## House (`extract/house8.py`, `house.v15.md`)

```mermaid
flowchart LR
    ks[("keyset.json")] --> p["frame: plan"] & f["frame: faces"] & r["frame: roof"]
    p & f & r --> j["join_frames<br/>FR ids, assumptions, refs"]
    j --> sub["sub 0-1"] & env["env 2.1-2.6"] & int["int 2.7-4"] & svc["svc 5-8,<br/>9 and 13 items"]
    sub & env & int & svc --> st["whole_storey, settle"] --> v{"validate_house"}
    v -- "passes" --> h[("house.json")]
    v -- "fails" --> hf[("house.failed.json")]
```

Each entry call's answer is checked in its task (`house_calls.measure_entries`): the house's rules on that call's
results (`extract/measurement` `validate_results`, given the inventory's questions, so an entry kept as a question for
its type only is one of the call's entries, W1.59 C6), grounding and blind sheets; a failed answer is fixed in its own
session, at most 2 (ADR 0064). Before the check, a bare WR-<ref> whose wall runs are keyed by storey becomes the quantity's storey key (`house8.storey_wall_refs`, W1.101, K36); a ref still naming no key is sent back with every valid key. The whole house then passes `validate_house` or is refused (W1.36, ADR 0068 step 1). Soft doubts (`run_task(soft=...)`, W1.55, ADR 0077): the services counts against the scan ride the svc call's fix turns beside the errors, but never fail the task; an answer with doubts only is returned after the last fix (or from the store) and the house asks a count question. W1.93 (`extract/measurement/walls.py`): an entries call whose internal walls (area / storey height) fall under 0.8 x the wall runs of every thickness class, or whose external wall area cites a WR- run, gets those doubts once, naming each class left out; what is still there after the fixes is a house problem (`validate_house`), not a question. W1.107 (K44, `extract/measurement/finishes.py`): the entries call also gets, once, the finishes doubts on its own entries: wall finishes under 0.8 x the code lining faces x height per coat layer (W1.123; was 0.6 per family), a printed wet room left out of the moisture-resistant ceiling (W1.123 G), ceilings outside 0.9 to 1.15 x the printed room areas (x the roof's slope on the top storey) or paint off board by over 5%, a room code sized measured on an assumed size; still there after the fixes, a code question (`house8.settle`), never a problem. One exception (W1.92, ADR 0087): a legend item an entry holds that no SYM- count or question names rides the same fix turns, and still left it is a `validate_house` problem: the house is refused. W1.100 (K35): the svc call's doubts see every entry of the key set, so a legend item of another listed entry's node (a USB socket item in the twin socket entry) is never asked for there, and a count there naming it rides the fix turns, then is a `validate_house` problem. W1.108 (K45, `extract/measurement/coverage.py`): an entries call whose downpipes cite fewer RWP tags than the fullest sheet shows, whose lintel entries leave a masonry door schedule row uncited, or whose lowest floor dig rests on an assumed depth while the sheets print the floor build-up gets those doubts once, naming the tags, rows or printed layers; still there after the fixes, a code question (`house8.coverage_questions`), never a refusal. W1.114 (K49, `extract/measurement/carry.py`): an entries call that asks an entry as an overlap or double count with a measured layer of its own build-up (one element, one faces mark: board, finish, skim, paint) gets that doubt once (`layer_doubts`); still asked, code gives it the sibling layer's area after the calls (`carry`), never a question or a problem. The svc call likewise gets, once, a companion count (tray, screen, cold or waste point) short of its counted parents on a storey (`implied_doubts`), naming the parents and rooms; still short, a code question (`house8.implied_questions`), never a count. W1.121 (K53, `extract/measurement/roof.py`): an entries call whose roof layer entries (insulation, VCL, underlay, battens, coverings) come outside 0.9 to 1.1 x the slope (pitched) or plan (flat) of the frame roof parts they cite, or whose VCL leaves out a part its roof insulation cites, gets those doubts once; still there after the fixes, a code question (`house8.settle`, kind `roof_layer`), never a number. W1.122 (K54): the roof frame call (part roof, or the whole frame) gets soft doubts too, once: roof parts over a wall-line roof plan (RP- outline wall_line) adding no overhang, or a flat part among them on a guessed figure; still there, a code question (kind `roof_frame`); the entries call likewise gets the gutter, fascia and eaves runs short of that wall line (kind `roof_edge`). W1.116 (K50, check F): an external works run or area (fence, boundary wall, paving, tarmac, kerb) asked or assumed while a proposed site plan prints dimensions naming it rides the same once-only send-back, quoting the transcript's Dimensions lines and chains with their ids; still there, a code question kind `dimension`. W1.134 (K61, check G): valleys and abutments a roof plan specifies, measured by no flashing quantity, ride the same send-back; still there, a code question kind `roof_edge`.

`house.v16.md` (W1.62, opt-in with `--prompt`, not yet the default): the entries part says `{FRn}` of a roof part is
its plan area, and a quantity on the slope writes the row's `slope` as a number. Better on the prompt bench
(`prompt-bench.md`); the real jobs' rung is next. A task's reply with no JSON object is now a fix turn, not a crash
(`tasks.run_task`, W1.62).

Three frame calls together, then four entry calls together. Every NRM group has one named call (`house8.route_of`); 9 (preliminaries) and 13 (risks) hold only `other`
items and go with svc. A group no call names raises, never a silent default.

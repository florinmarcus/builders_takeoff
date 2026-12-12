# Data dictionary and job key set: the contract (W1.34, ADR 0057)

Status: **design, agreed by Florin on 12 Dec 2026 (through the coordinator). No code yet.** Every worker session
that builds a stage of the house route follows this page. A stage that needs to break a rule here stops and asks;
it does not build around it. Open questions at the end are not decided: do not guess them.

Why: most quantity errors come from merged element types (door types, facings) and from whole-plan elements built
from room areas, not from misreading drawings (house-depth note, 12 Dec). The node judge beat the old route
(E42: lost 19, won 113, p < 0.0001), but most firm lines fell on "other" (F-011: 208 of 553 on a node): the
dictionary was about 30 nodes against hundreds of real items. And stages kept being built without one shared
contract. So: build the dictionary from real take-offs, decide WHAT a job has before anything is measured, and
make every stage read that one list.

## Decisions (Florin, 12 Dec 2026) and where each lives

1. Key levels, in this order: NRM group > element > type > building > storey > room > layer. Part 1, "Key levels".
2. Type comes from the drawing's schedules and codes, never free words. Part 1 (key levels table, `KeyEntry.type_source`); part 6, stage 2 rows on types.
3. Room sits under storey; the storey total is the sum of its rooms, shown on top. Part 1 (key levels table); part 5 (query sums rooms); part 6, stage 3.
4. A building level; single-building jobs have one. Part 1 (key levels table, `JobKeySet.buildings`).
5. Layer only for finishes and build-ups. Part 1 (key levels table, `Node.layer`).
6. Stage order: scan, job key set, house, draft, judge, score. Part 2 (diagram and table).
7. The key set is written by Claude from the scan texts only, and checked by code (every entry a node, every schedule row used, counts match the schedule; unknown is a question). Part 2; part 6, stage 2.
8. Freeze, and a rebuild through a change log. "Freeze rule"; part 2 (dotted change-log path); part 6, stage 2 and 3.
9. The house measures only the key set's entries, with sources. Part 2; part 4; part 6, stage 3.
10. The draft: code writes one line per entry; Claude writes words and questions only. Part 2; part 6, stage 4.
11. The judge: the model places firm lines on a node or "other" (3 votes, memo); code compares; a wrong-job control and a noise check run beside it. Part 3; part 6, stage 5.
12. The dictionary is built bottom-up from the 8 work jobs (firm's and ours), then the second firm's 4 jobs, deduped by meaning (Claude proposes, code checks); our words, NRM section numbers only. Part 7.
13. Holdout coverage checked once, coverage only, no tuning; the second firm is the second check. Part 7, "Overfit guards".
14. Short circuit: below 90% of firm lines on the job's nodes, stop and fix the list; the firm's take-off only tests a list. "Short circuit before measuring"; part 2; part 6, stage 6; rules register row.
15. Later, not now: the key set as the review file's first sheet, for the estimator to tick. "Later, not now"; parking lot P136.

## 1. Data model

```mermaid
classDiagram
    direction LR
    class Dictionary {
        schema: dictionary.v2
        enums: Enums
        groups: NrmGroup[]
    }
    class NrmGroup {
        nrm: 2.8
        name
    }
    class Element {
        nrm: 2.8.1
        name
    }
    class Node {
        id: int_door.flat_entrance
        group, element
        type: from Element type list
        layer: Layer, finishes and build-ups only
        unit: Unit
        faces: Faces
        what: our own words
        nrm_ref: section number only
    }
    class OtherNode {
        id: GROUP.other
        never measured
        never forced onto
    }
    class JobKeySet {
        schema: keyset.v2
        job
        scan_sha, dictionary_sha
        frozen: true
        buildings: Building[]
        entries: KeyEntry[]
        schedules: ScheduleRow[]
        questions: Question[]
        change_log: Change[]
    }
    class KeyEntry {
        node: Node.id
        type_code: FC-01, D03
        type_source: page + schedule row
        buildings, storeys, rooms
        expect_count: from schedule, nr only
        outcome: Outcome
        reason
    }
    class ScheduleRow {
        page
        code: D03
        use: from the use column
        count
        used_by: KeyEntry
    }
    class Question {
        node or other
        page
        text: what is missing
    }
    class HouseQty {
        node: Node.id
        type_code
        building, storey, room
        layer
        value, unit
        sources: page, how measured
    }
    class DraftLine {
        node: Node.id
        key: group, element, type, building, storey, room, layer
        quantity: code adds HouseQty
        words: writer
    }
    class FirmLine {
        node: Node.id or GROUP.other
        votes: 3, memo
        laptop only
    }
    Dictionary "1" --> "*" NrmGroup
    NrmGroup "1" --> "*" Element
    Element "1" --> "*" Node
    NrmGroup "1" --> "1" OtherNode
    JobKeySet "1" --> "*" KeyEntry
    JobKeySet "1" --> "*" ScheduleRow
    JobKeySet "1" --> "*" Question
    KeyEntry --> Node : points to
    ScheduleRow --> KeyEntry : used by one
    HouseQty --> KeyEntry : measures
    DraftLine --> Node : points to
    FirmLine --> Node : placed on
    FirmLine ..> OtherNode : or
```

### Key levels, in this order

```mermaid
flowchart LR
    g["NRM group<br/>2.8"] --> e["element<br/>2.8.1"] --> t["type<br/>flat entrance<br/>(code D03)"] --> b["building<br/>B1"] --> s["storey<br/>gf"] --> r["room<br/>R0.04"] --> l["layer<br/>finishes and<br/>build-ups only"]
```

| Level | Where it lives | Rule |
|---|---|---|
| NRM group, element | dictionary | NRM 1 section numbers only, never NRM text (rule 2). |
| type | dictionary (the list of types per element) and key set (`type_code`) | Comes from the drawing's own schedules and codes: the door schedule's use column, build-up and finish codes such as FC-01 (codes on this page are made-up examples, not from any job). **Never from free words** in a note or a title. A code with no dictionary type is a question. |
| building | key set | Every job has at least one (`B1`). Multi-building jobs list each. |
| storey | key set | From the fixed storey list. |
| room | key set | Under its storey. **The storey total is always the sum of its rooms**; the total is shown on top, never stored apart. (See open question Q1 for whole-plan elements.) |
| layer | dictionary | Only for finishes (3.x) and build-ups (floor, wall, roof). Every other node has layer `whole`. |

### Fixed enums (in `dictionary.v2.json`, once; code reads them from there, no second copy)

| Enum | Values |
|---|---|
| storeys | lg, gf, ff, sf, tf, 4f, all (as v1) |
| layers | board, skim, plaster, paint, tile, screed, insulation, finish, whole, extra_over (as v1) |
| units | m, m2, m3, nr, kg, t, week (as v1) |
| faces | as v1 |
| outcomes | candidate, measured, question, not_on_job (candidate is new: see part 4) |
| types | one closed list per element, written into the element (for example 2.8.1 internal doors: by the schedule's use; 2.5.1: by facing material). Built bottom-up (part 7). |
| kinds of source | measure, house, element (as v1) |

Rules for pointing at a node:

- A key set entry, a house quantity, a draft line and a firm line each carry **one** node id (a joined draft
  line carries its nodes joined by `+`, as draft v12 does).
- Work that fits no node sits on `<group>.other`. A line there has no measured quantity from the key set. A firm
  line there is never forced onto a node.
- A question record names the node (or `<group>.other`), the page and what is missing. A question is never a number.

## 2. Stage flow

```mermaid
flowchart TD
    pdf[("drawings, PDF")] --> scan
    scan["1 scan = transcribe (unchanged)<br/>Claude reads each page,<br/>one text per page"] --> st[("transcripts/&lt;ref&gt;.md")]
    st --> ks["2 job key set<br/>Claude reads the scan texts ONLY<br/>lists WHAT the job has, node by node<br/>types from schedules and codes"]
    dic[("dictionary.v2.json")] --> ks
    ks --> kc{"code checks<br/>every entry is a node<br/>every schedule row used<br/>counts = schedule"}
    kc -- fail --> ks
    kc -- unknown --> q[("questions")]
    kc -- pass --> frz[("keyset.json<br/>FROZEN")]
    frz --> sc{"short circuit (evals only)<br/>firm lines on the job's nodes<br/>at least 90%?"}
    sc -- no --> fix["stop: fix the list<br/>no house, draft or judge"]
    sc -- "yes, or no firm take-off" --> house
    frz --> house["3 house<br/>measures ONLY the key set's entries<br/>with sources"]
    house --> draft["4 draft<br/>code: one line per entry<br/>Claude: words and questions only"]
    draft --> judge["5 judge<br/>(part 3)"] --> score[("6 score<br/>ledger")]
    house -. "a node not in the list" .-> cl[("change log")]
    draft -. "a node not in the list" .-> cl
    cl -. "rebuild key set, logged" .-> ks
```

What each stage reads from the key set and writes:

| Stage | Reads from the key set | Writes |
|---|---|---|
| 1 scan | nothing (it comes first) | one text per page, as transcribe does today |
| 2 job key set | the dictionary; the scan texts | `keyset.json`: entries (node, type code, buildings, storeys, rooms, expected count), schedule rows, questions; then frozen |
| 3 house | every entry | one or more house quantities per entry (building, storey, room, layer), each with sources; an entry it cannot measure becomes a question; a thing it finds that no entry holds goes to the change log |
| 4 draft | every entry and its house quantities | one code line per entry (and per storey or room when the entry is split); Claude adds words and questions only |
| 5 judge | the job's entries (the nodes the firm lines can fall on) | node placements of firm lines (laptop), groups, verdicts |
| 6 score | nothing new | ledger rows |

## 3. Judge detail

```mermaid
flowchart TD
    firm["firm lines<br/>(ideal set, laptop)"] --> tag["tag by code: NRM group,<br/>storey, layer"]
    tag --> place["model places each line<br/>on a node of its group, or other<br/>3 votes, majority, memo"]
    dic[("dictionary nodes")] --> place
    ours["our lines<br/>(node column from the draft)"] --> grp
    place --> grp["code: groups of nodes<br/>(a joined line joins its nodes)"]
    grp --> cmp["code compares node with node<br/>quantity right, money right,<br/>count once"]
    cmp --> out[("judge-flow.json<br/>judge_mode: node")]
    place --> log[("node-tags.json<br/>every placement, laptop")]
    ctl["wrong-job control<br/>(another job's draft)"] --> cmp
    noise["judge noise<br/>(same draft judged twice,<br/>no memo)"] --> place
```

- The model **only places** a line on a node or on `other`. It never pairs our lines with the firm's (ADR 0056).
- Code does every comparison: quantity right, money right, count once, with the same rules as judge v3.
- The wrong-job control and the judge-noise check run beside every scoring that is reported. A control that rises
  stops the result from counting.

## 4. Node life (one key set entry)

```mermaid
stateDiagram-v2
    [*] --> candidate: key set stage lists it
    candidate --> question: key set check (unknown type or code)
    candidate --> not_on_job: key set stage, with a reason
    candidate --> measured: house, with sources
    candidate --> question: house cannot measure it
    question --> measured: estimator answers (step 2, later)
    measured --> [*]
    question --> [*]
    not_on_job --> [*]
```

| Move | Stage | Check that fails if a node is left `candidate` |
|---|---|---|
| candidate to question or not on job | 2 key set | `check_keyset` (to build): every entry has a dictionary node, every schedule row is used once, counts equal the schedule, `not_on_job` has a reason |
| candidate to measured or question | 3 house | `check_house` (to build): every entry ends `measured` (each quantity with sources) or `question`; an entry still `candidate` after the house fails the house |
| none (reads only) | 4 draft | `keyed.check_ks` (exists) and `check_draft` (to build): every measured entry is in exactly one code line; every line is on a node or `<group>.other` |

A node of the dictionary that the key set does not list is simply not on this job; it is not an entry.

## 5. Query path

```mermaid
sequenceDiagram
    participant W as any stage or scorer
    participant Q as query(job, node)
    participant K as keyset.json (frozen)
    participant H as house quantities
    participant D as draft lines
    W->>Q: query(job, node, [building, storey, room, layer])
    Q->>K: the entry for node
    K-->>Q: outcome, type code, rooms
    alt outcome measured
        Q->>H: quantities of that entry
        H-->>Q: values + sources (page, how measured)
        Q-->>W: total (sum of rooms per storey, storeys per building), sources
    else question or not_on_job
        Q-->>W: no quantity, the question or the reason
    end
    opt after the draft
        Q->>D: lines on node
        D-->>Q: line ids, quantities
        Q-->>W: same total, line ids (must equal the house total)
    end
```

`query` is plain code, no model. It reads only frozen files, so the same call gives the same answer at every stage.

## 6. Stage rules

One row per Must and per Never. **Check** names the code check or test that fails when the rule is broken.
**State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no
check yet is still binding.

### 1 scan (transcribe)

| | Rule | Check | State |
|---|---|---|---|
| Must | one text per drawing page, written as today | `extract/transcribe.py`: an empty answer is asked once more, then the page is written with `error: true` and logged | exists |
| Never | measure, choose nodes, or skip a schedule | `test_scan_prompt_has_no_dictionary_input` (the transcribe prompt gets no dictionary and no node list) | to build |

### 2 job key set

| | Rule | Check | State |
|---|---|---|---|
| Must | read the scan texts only | `keyset_inputs()` records its input files; `test_keyset_reads_only_scan_texts` fails on any other input | to build |
| Never | read the firm's take-off, past jobs or the house | same check: any input outside `transcripts/` fails | to build |
| Must | list every thing the job has as a dictionary node | `check_keyset`: an entry whose node is not in the dictionary fails | to build (today's `nodes.check_keyset` checks enums and outcomes only) |
| Never | invent a node or a type | `check_keyset`: node not in the dictionary, or type not in the element's type list, fails | to build |
| Must | take types from schedules and codes, citing page and row | `check_keyset`: an entry with a type and no `type_source`, or a `type_code` not found in the cited page text, fails | to build |
| Never | take a type from free words | same check | to build |
| Must | use every schedule row once | `check_keyset`: a schedule row with no `used_by` fails | to build |
| Never | use a schedule row twice | `check_keyset`: a schedule row used by two entries fails | to build |
| Must | match counts to the schedule (nr) | `check_keyset`: `expect_count` not equal to the sum of its schedule rows' counts fails | to build |
| Never | change a schedule count | same check | to build |
| Must | write an unknown thing as a question | `check_keyset`: an entry with outcome `question` has a question record | to build |
| Never | force an unknown thing onto a near node | none in code (Claude's judgement); seen by the short circuit and the review | to build: review rubric line |
| Must | freeze after the checks pass | `freeze` writes `keyset.json` only when `check_keyset` is empty | to build (today's `nodes.freeze` writes without the check) |
| Never | change the key set after freeze | `freeze` refuses a second write with other scan or dictionary hashes | exists for house and dictionary hashes (`nodes.freeze`, `test_freeze_writes_once_and_refuses_another_house`); to build for the scan hash |

### 3 house

| | Rule | Check | State |
|---|---|---|---|
| Must | measure only the key set's entries | `check_house`: a quantity whose node and type are on no entry fails | to build |
| Never | measure a node the key set does not hold | same check | to build |
| Must | give every quantity its sources (page, how measured) | `check_house`: a quantity with no sources fails | to build |
| Must | split by building, storey, room, and layer where the node has one | `check_house`: a key level missing or not from the enums fails (`keys.problems` for enums) | enums exist (`extract/keys.py`); levels to build |
| Never | store a storey total apart from its rooms | `check_house`: a storey quantity on an entry that has rooms fails (the total is computed, never stored) | to build (see open question 1) |
| Must | end every entry `measured` or `question` | `check_house`: an entry still `candidate` fails | to build |
| Never | add a node itself | `freeze` refuses the changed key set; `check_house` fails a quantity off the list | to build |
| Must | send a thing found outside the list to the change log | `check_change_log`: each row has stage, page, what, proposed node | to build |

### 4 draft

| | Rule | Check | State |
|---|---|---|---|
| Must | code writes one line per measured entry and split, with its full key | `check_ks`: a measured instance no line holds fails | exists (`keyed.check_ks`, `test_code_writes_one_line_per_instance_and_the_checks_pass`); key levels type, building, room to build |
| Never | let Claude write a number | `keyed.house_line` (called by `merge_ks`): a writer `qty` with a number, `*` or `/` gets no quantity, and why | exists (draft v11, v12) |
| Must | the line quantity is the sum of its house quantities | `check_draft`: line quantity not equal to the sum of its cells fails | to build (today `keyed.ks_lines` sets it; no separate check) |
| Must | Claude writes words, joins of one element and unit, and questions only | `join_lines`: a join across elements or units is refused | exists (`keyed.join_lines`) |
| Never | put a line off a node | `check_ks`: a line not on a node or `<group>.other` fails | exists (`keyed.check_ks`, `test_merge_joins_words_others_and_fails_a_line_off_node`) |
| Must | every measured entry in exactly one line | `check_ks`: unused instance fails | exists (`keyed.check_ks`) |
| Never | use an entry twice | `check_ks`: an instance in two lines fails | exists (`keyed.check_ks`) |

### 5 judge

| | Rule | Check | State |
|---|---|---|---|
| Must | the model places each firm line on a node or `other`, 3 votes, memo | `judge_node.vote` (tie is other), `test_vote_majority_tie_is_other`, `test_no_memo_asks_again_and_keeps_the_saved_answers` | exists |
| Must | candidates are the job's key set entries in the line's group | `test_candidates_are_the_job_key_set` | to build (today: every node of the group) |
| Never | let the model pair lines or judge quantities | `judge_flow.load_flow(judge=)` refuses another judge; `test_readers_refuse_mixing_judges` | exists |
| Must | code compares node with node: quantity right, money right, count once | `test_joined_line_joins_its_nodes_into_one_group`, `test_made_up_job_end_to_end` | exists |
| Must | run the wrong-job control beside each reported score | `test_wrong_job_control_scores_low` (made-up job); the real control on each reported scoring | test exists; a gate that refuses a ledger row without a control is to build |
| Must | run the judge-noise check beside each reported score | none in code | to build: a ledger column for the noise run |
| Never | report a score without the control and noise check | none in code; the manager review checks it | to build (with the two rows above) |

### 6 score

| | Rule | Check | State |
|---|---|---|---|
| Must | one change at a time, two runs a side, McNemar (AGENTS "Measuring and scoring") | `evals.compare` (ADR 0033, ADR 0036) | exists |
| Never | mix node and pair judges in one comparison | McNemar refuses a mixed side; `test_readers_refuse_mixing_judges` | exists |
| Never | run house, draft or judge on a job below the short-circuit bar | `short_circuit(job)` writes `short-circuit.json`; the house refuses to start without a pass | to build |

## Freeze rule

- The key set freezes after its checks pass and **before any measuring**.
- A later stage never adds a node. It writes the thing it found to the key set's change log (stage, page, what,
  which node it thinks). The key set is then rebuilt from the scan texts, checked, frozen again, and the rebuild is
  logged with the reason. Stages after it run again.
- `keyset.json` records the scan and dictionary hashes; a write with other hashes is refused.

## 7. How the dictionary is built, bottom-up

```mermaid
flowchart LR
    w8[("8 work jobs<br/>firm take-offs + ours<br/>every line")] --> u["union of lines<br/>(laptop)"]
    b4[("second firm<br/>4 jobs")] --> u2["second pass"]
    u --> p["Claude proposes merges<br/>by meaning: NRM code ><br/>element > type > layer"]
    p --> c{"code checks each merge<br/>same NRM element and unit<br/>no two types of one schedule merged"}
    c --> d[("dictionary.v2.json<br/>our own words<br/>NRM section numbers only")]
    d --> u2 --> p
    d --> h{"holdout coverage<br/>once, no tuning"}
```

1. Take the union of every line of the 8 work jobs (F-002, F-005, F-007, F-008, F-009, F-011, F-012, F-013): the
   firm's take-offs and ours. Then the second firm's 4 jobs (B-001 to B-004, ADR 0051).
2. Dedupe by meaning into nodes, in this order: NRM code > element > type > layer. Claude proposes merges; code
   checks them (same element and unit; never two types that one schedule keeps apart).
3. Write each node in our own words with NRM section numbers only. No firm text and no firm names in git
   (AGENTS rule 1, ADR 0034, ADR 0051). NRM is copyright, so section numbers only (rule 2). The union, the
   proposals and the merge log stay on the laptop.

### Overfit guards

- Check dictionary coverage **once** on the holdout (F-003, F-006, F-010): coverage only (share of firm lines on a
  node), no tuning on it, no change made because of it.
- The second firm is the second check.

## Short circuit before measuring (evals only)

Per job, compare the frozen key set with the firm's take-off: the share of firm lines that fall on a node of the
job's list. Below the bar (start at **90%**, a [rules register](rules-register.md) row), stop and fix the list:
run no house, draft or judge for that job. The firm's take-off is used only to **test** a list, never to build a
job's list. On a firm's own job (no take-off to compare) there is no short circuit.

## Later, not now

- The key set as the first sheet of the review file, for the estimator to tick (parking lot P136).

## Migration

| Today | Stays | Changes | Goes |
|---|---|---|---|
| `method/dictionary.v1.json` | the file, as released (v12 runs keep using it); enums | a new `dictionary.v2.json`: built bottom-up (part 7), adds type lists per element, building and room levels, outcome `candidate` | the house-id regex `source` patterns, in v2 (the house writes node ids itself) |
| `extract/nodes.py` | `nodes()`, `other_node()`, `freeze()` idea (hashes), `query()` idea, `check_keyset()` idea | `keyset()` becomes the check of a key set Claude writes from the scan texts (not a scan of the house); `freeze()` keys on scan + dictionary hashes and keeps a change log; `query(job, node)` reads key set + house + draft, sums rooms to storeys | building the key set from the house (`keyset(house)`); `tag_firm()` by word overlap (diagnosis only; the judge places firm lines) |
| `extract/keys.py` | fixed enums read from the dictionary; `problems(line)` | reads v2; the key gains type, building, room | the `{t}`, `{f}`, `{e}` free templates as the type (type now comes from the schedule code) |
| `extract/keyed.py` | `join_lines`, `house_line` refusals, `check_ks` (line off a node, instance unused or twice) | `ks_lines` writes one line per key set entry and split (type, building, storey, room, layer); `check_ks` reads key set v2 | `code_lines` per map measure (v11), once the house fills entries |
| `evals/judge_node.py` | place-only model step, 3 votes, memo, code compares, `judge_mode` | candidates = the job's key set entries (not all nodes of the group) | - |
| `extract/measures.py`, house vocab v3 | until the new house stage is built | the house fills key set entries, not vocabulary ids | (later) the fixed vocabulary, once the house writes entries |
| `method/qty-map.v5.json` | as released (v11, v12 runs use it) | its measures become the "how to add" of nodes with a measure source in dictionary v2 (faces, split, layer kept) | (later) as a separate source of node ids |
| `qty-map` v6 | - | **not built** on this branch: proposed in the house-depth note (wall board = dry + wet gross less openings, tiling an extra layer). If built, it is a dictionary v2 layer rule (board and tile two layers of one wall node), not a new map | - |
| house prompt (`extract/prompts/house.v7.md`) | as released | a new version (`house.v8.md`) gets the frozen key set entries as its only list of what to measure, and writes building, storey, room per quantity; whole-plan elements per open question 1 | the vocabulary list `{VOCAB:v3}` as the list of what to measure |

Gaps today, named:

1. **The key set is built after the house** (`keyset(house)`), from house ids by regex. It must come first, from
   the scan texts.
2. **Types come from free words and fixed templates** (`int_wall_{t}` list, door kinds by regex), not from the
   drawing's schedules: door types merged (F-008 rows 1, 3, 5), facings split by girth.
3. **No building or room level.** Whole-plan elements were built from room areas (F-008 2.2.1, F-011 attic floor).
4. **The dictionary is about 30 nodes**; firm lines mostly land on "other" (F-011 208 of 553 on a node).
5. **No schedule check**: nothing ties door and window counts to the schedule rows.
6. **No change log**: a frozen key set can only be removed by hand.
7. **No short circuit**: house, draft and judge run on a list nobody tested.

## Open questions (not decided: ask Florin or the coordinator)

1. **Whole-plan elements vs "storey = sum of rooms".** The house-depth note says slab, screed, structural floor
   and roof must come from the plan outline per storey, never the sum of room areas (14.9 money points). The rule
   here says the storey total is always the sum of its rooms. Do whole-plan nodes have no room level (the storey
   is measured from the outline), or must the rooms include corridors, walls and voids so they add up to the
   outline?
2. **Which nodes have rooms at all?** External walls, roofs, foundations and drainage have no room. Is room a level
   only for finishes and internal items?
3. **Two meanings of type.** The dictionary must hold a generic type list per element (door by use: flat entrance,
   communal, cupboard, double); a job's types are its own codes (D03, FC-01). This page maps each job code to a
   dictionary type (`type_code` on the entry). Confirm, or should a job code be its own node?
4. **Layer position.** The key order puts layer last (after room), but merges dedupe by "NRM code > element > type
   > layer", so a layer is a separate dictionary node. This page keeps layer on the node and last in the key. Confirm.
5. **Counts against the schedule.** The key set checks its counts against the schedule. Must the house count
   also equal the schedule (a fail), or may it differ with a question?
6. **How code checks "every schedule entry is used".** Code cannot read schedules from free text reliably. This page
   has Claude list the schedule rows in the key set and code check each row's code appears in the cited page text.
   Is that check enough?
7. **Short circuit denominator.** Do firm lines not on the drawings (prelims, provisional and PC sums, groups 0 and
   9 to 14; 3.4 money points in house-gaps) count in the 90% share? And are firm lines placed by the model (judge
   step, 3 votes) before the house? Today F-011 would be about 38%.
8. **Second firm, B-004** carries totals only (ADR 0051). Is it in the union for the dictionary?
9. **Plugin route.** This contract is for the house route (`extract/`). Does the plugin's draft-takeoff skill take
   the same key set stage now, or later?
10. **Statuses of ADR 0055 and 0056.** Both are proposed. ADR 0057 changes 0055's key set (before the house,
    from the scan) and keeps 0056's judge with job-key-set candidates. Should 0056 stay on hold until the v2
    dictionary exists?

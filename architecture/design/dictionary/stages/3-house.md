# Stage 3: house

> Where am I: [map](../../../README.md) → [method](../../method.md) → [dictionary contract](../README.md) → [stage flow](README.md) → **this stage**.

Part of the [data dictionary contract](../README.md) (W1.34, ADR 0057). Design, agreed by Florin on 12 Dec 2026.
Built 13 Dec as house v8 ([ADR 0058](../../../../decisions/0058-house-measures-the-key-set-from-a-frame.md)): `extract/house8.py`,
prompt `extract/prompts/house.v8.md`, `extract/query.py`, tests `tests/test_house8.py`.
Depends on: [model.md](../model.md), [levels.md](../levels.md) (measured_at, room ids, storeys), [life.md](../life.md),
[freeze.md](../freeze.md), [2-keyset.md](2-keyset.md). Next: [4-draft.md](4-draft.md).

```mermaid
flowchart LR
    frz[("keyset.json<br/>FROZEN, hash checked")] --> frame["frame, 3 calls at once (v15)<br/>plan: outlines, girth, height<br/>faces: by facing<br/>roof: roof parts<br/>code joins (join_frames)"]
    frame --> house["3 house: 4 entry calls at once (v15:<br/>sub, env, int, svc)<br/>measures ONLY the listed entries<br/>at each node's measured_at"] --> chk{"each call checked<br/>at most 2 fixes"} --> settle["code questions"] --> v{"validate_house<br/>(extract/measurement)"} -- "passes" --> res[("house8/…/house.json<br/>results measured / question<br/>quantities with sources")]
    v -- "fails" --> bad[("house.failed.json<br/>no house.json")]
    res --> draft["4 draft"]
    house -. "a node not in the list" .-> cl[("house8/…/changelog.json")]
```

How whole-plan elements are measured (open question 1, closed 13 Dec, ADR 0058): slab, screed, structural floor
and roof are measured at the storey per building from the frame's outline inside the external walls (roof: the
frame's roof parts, flat on plan, pitched on the slope), less named voids, never a sum of rooms. Facings come from
the frame's wall faces, each read from the elevations with its facing entry. Wall board covers dry and wet walls;
tiles are a layer on top. Code questions: a count unlike the schedule; a whole-plan entry under 0.9 x the outline it cites
(a part's, where the parts of a building have different build-ups; else the storey's); a facing outside 0.6 to 1.05 of its faces; a roof covering under its parts; tiles above the board; faces not
adding up to the girth (bars: [rules register](../../rules-register.md)).

Frame and entry calls: [model calls](../../model-calls.md) ([ADR 0063](../../../../decisions/0063-model-calls-small-stateless-parallel.md)). `join_frames` keeps each call's own kinds and numbers FR and assumption ids on; `whole_storey` writes storey `all` on a building-level entry's one figure.

## Inputs and outputs

| Reads from the inventory | Writes (its own files; never the inventory) |
|---|---|
| every listed entry (not `other`), type `confirmed` or `to_confirm`; schedule rows and plan tags | a result per listed entry, `measured` or `question`, stamped by code with the node's `measured_at` and its `building_total` {building: {layer: total}} (`stamp_results`, W1.34, for the public API, ADR 0062; measuring unchanged); house quantities per entry (building, storey, room, layer) at the node's `measured_at`, each with sources; counts of plan tags with no schedule row; anything outside the list to the change log |

Counts: a house count that differs from the schedule is a **question**, not a fail (changed 12 Dec after the deep
dive, M3; was open question 5). Plan-tag counts come from the image, not the transcript (transcripts miss tags), and
tags match rows within their storey ([2-schedules.md](2-schedules.md), N8).

An entry with type `to_confirm` is measured like any other, from the drawing, with sources; only its type stays a
question (N1, AGENTS rule 4).

## Must, Never, check

**Check** names the code check or test that fails when the rule is broken. **State**: `exists` (on this branch today, name given) or `to build` (the name the worker must use). A rule with no check yet is still binding.

| | Rule | Check | State |
|---|---|---|---|
| Must | measure only the inventory's listed entries, `to_confirm` ones included | `measurement.validate_house`: a quantity on no entry fails; a listed entry with type `to_confirm` and no result fails | exists (`test_house_measures_every_listed_entry_and_nothing_else`) |
| Never | measure a node the inventory does not hold, or an `other` entry | same check | exists (`test_validate_house_fails_off_list_levels_sources_and_missing`) |
| Must | give every quantity its sources (page, how measured) | `measurement.validate_house`: a quantity with no refs or basis fails | exists (same test) |
| Must | measure each node at its `measured_at` (room, storey, building or job), with building, storey, room and layer where they apply | `measurement.validate_house` (`level_problem`): a quantity at another level, a storey not from the enums, a building not the entry's, or a layer not the node's fails | exists (same test; `test_a_bad_answer_gets_one_retry_with_the_problems`) |
| Never | store a storey total apart from its rooms, for a node measured at room | `measurement.validate_house`: a quantity with no room on a room-level entry fails; `query` adds rooms to the storey | exists (same test; `test_query_joins_key_set_and_house`) |
| Never | measure a length, area or volume off a sheet with no scale and no figure (rule 4) | `measurement.validate` `blind_sheets`: a quantity in m, m2 or m3 whose every ref is such a sheet fails (one retry), so the call asks a question or cites an assumption | exists (`test_l2_house_refuses_a_number_off_a_sheet_with_no_scale`, P138) |
| Must | count plan tags with no schedule row | `measurement.validate_house`: a plan tag with no count and no question fails (counts from the transcripts; the image count is a gap, ADR 0058) | exists (same test) |
| Must | every wet room on the room list named by a 5.1 or 5.6 count or a question; a legend entry counts no more than its own kinds' symbols on the cited `SYM-` sheets and merges no other kind (W1.55, ADR 0077); a node counts no fewer than the symbols of every legend kind mapped to it; a room with a WC pan or shower count and no basin count (W1.60) | `measurement.services`: a doubt sent back in the call's fix turns; still there after 2 fixes, a count question by code (`house8.services_questions`); never a refusal, never a count added | exists (`tests/test_tech_golden_l3s.py`, `tests/test_tech_golden_l3s2.py`, `tests/test_measurement_services.py`) |
| Must | size every room a room entry lists (W1.73: the inventory's `rooms`, from the transcript, not from code outlines); a room with no quantity is a question naming it and its sheet, never a guess | `house8.settle`, kind `room_size` | exists (`tests/test_tech_golden_w173.py`, no-CAD case) |
| Must | a count different from the schedule becomes a question | `measurement.validate_house`; `house8.settle` raises the count question | exists (`test_code_questions_count_whole_plan_board_under_tiles`) |
| Must | the internal door sets per storey equal the door schedule's internal rows within 0 (all, each fire rating, pairs); per SYM- sheet a legend kind's counts equal its symbols there; a legend row (me_legend) is a kind, never an expected count (W1.113, K48) | `measurement.coverage.door_rows_differ`, `measurement.services.node_symbols_by_sheet`: sent back once, then a code question; `measurement.validate.schedule_count` | exists (`tests/test_tech_golden_w1113.py`) |
| Must | give every listed entry a result, `measured` or `question` | `measurement.validate_house`: a listed entry with no result fails | exists (same test as the first row) |
| Never | write into the frozen inventory, or add a node itself | `house8.load_keyset` refuses an inventory whose output hash differs, and the run checks it again at the end; the house writes only its own folder | exists (`test_refuses_an_edited_key_set`) |
| Never | lose a whole NRM group: 3 or more measured entries with no answer at all (no quantity, no question) | `measurement.groups` `lost_groups`, run by `validate_house`: the house is refused, `house.failed.json`, no `house.json` (W1.36; it was the draft's check) | exists (`tests/test_measurement.py`, `test_l3b_a_house_that_lost_the_sketch_group_is_refused_at_the_house`) |
| Must | a house with any problem is refused, never written as `house.json` | `house8.save`: `house.failed.json` (problems in `_meta.problems`), an older `house.json` removed, `HouseRefused`, exit 2 (ADR 0068, Florin's answer 3). `--resettle` reruns every rule, the sheet rules with the scan folder (`house8.house_facts`); `resettle()` with no facts keeps the earlier problems (fails closed) | exists (`test_a_house_with_a_lost_group_is_refused_kept_as_house_failed_and_no_house_json`, `test_resettle_never_promotes_a_house_refused_by_a_sheet_rule`, `test_resettle_of_a_valid_house_writes_it_back_byte_equal`) |
| Must | send a thing found outside the list to the change log | `measurement.validate` `change_log_rows_complete`: each row has stage, page, what, proposed node | exists (same test as row 2) |

## Definition of done

- Every row above passes its check; each `to build` check is built with its test in the same change.
- Every listed entry has a result: `measured` (every quantity with sources) or `question` ([life.md](../life.md)).
- [Open question 1](../open-questions.md) (outline elements): closed 13 Dec, ADR 0058.

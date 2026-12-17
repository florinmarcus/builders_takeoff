# Technical golden set: invented cases with known answers

> Where am I: [map](../README.md) → [evals](evals.md) → **this page**. Decision:
> [ADR 0066](../../decisions/0066-every-golden-bug-gets-a-tech-golden-case.md): every bug a golden-set run finds is
> reproduced here first.

The business golden set (the firm's jobs, on the laptop) tells us whether our take-off is **good**. It cannot tell
us whether our code is **right**: its answers are a person's take-off. This set is the opposite: small cases we
invent, where every answer is known exactly, so a wrong number can only be a bug. Nothing of a firm's is in it:
generic words, cases numbered `T-xxx` (never `F-0xx`).

Today it covers the scorer (L1) and the expected set. The old route's levels (L2 inventory and house, L3 box house)
were removed with that route ([ADR 0095](../../decisions/0095-clean-slate-for-the-bim-model-route.md)); the BIM
route gets its own cases as it is built ([bim-reader](bim-reader.md): generated drawings with known answers).

```mermaid
flowchart LR
    case[("invented case<br/>known answer")] --> code["the real code<br/>(scorer, expected set)"] --> got["result"]
    got --> eq{"equal to<br/>the planted answer?"}
    eq -- no --> bug["a bug: fix the code,<br/>never the answer"]
    eq -- yes --> ok["passes, every pytest<br/>and the push gate"]
```

## L1: judge and score, plain code

Each case is a JSON job under `tests/tech_golden/l1/`: firm lines (with NRM code, unit, quantity, area tags, money
share), our lines, and the matches a pair judge would give. `tests/tech_golden/l1.py` writes them where the scorer
reads them (ideal set, `nrm-tags.json`, `kind-tags.json`, `area-tags.json`, weights, our `takeoff.csv`) and saves the
matches as the judge's own memo (`flow-memo.json`, keyed as `judge_flow.match` keys a piece), so
`judge_flow.judge_job` runs whole with a model call that fails the test if it is ever made. Then
`qty_compare.rescore` (plain, once, each with and without the storey join), `money_right.job_money`,
`ledger.qty_rows` and, for the McNemar case, `qty_compare.compare` and `evals.compare`. The planted score is the
headline mode (pair judge, count once); every other mode is asserted beside it.

```mermaid
flowchart LR
    case[("T-L1-xx.json<br/>firm lines, our lines,<br/>given verdicts")] --> sc["the real scorer<br/>judge_flow, count_once,<br/>qty_compare, compare"]
    sc --> got["score"]
    exp[("planted score<br/>and trap")] --> eq{"equal?"}
    got --> eq
    eq -- no --> bug["scorer bug:<br/>the trap names it"]
```

The item tolerance is the code's (`judge_flow.qty_right`): an item group is right when our total is within 25% of
the firm's, bound included. The 5% m2 tolerance (`score.TOLERANCE`) is the pair check beside it (`qty_ok`).

| Case | Planted score (once) | Trap | A scorer bug it catches | Other modes asserted |
|---|---|---|---|---|
| T-L1-01 | 100% | tolerance edge: items exactly 25% over and 25% under (right); the twin 25.1% over (75%). Pair check: 4.9% off ok, 5.1% not | the bound read as < not <=, per line not per item; pair tolerance the wrong way | all modes 100%; money 1.0, twin 0.6 |
| T-L1-02 | 75% | unit mismatch: windows m2 (firm) against ours in nr with a sourced `also` m2; door linings m (firm) against our nr; one firm `item` line | `also` ignored (then 50%), a unit gap as our loss, an item line in the base | money 0.7895, different unit 0.2105 |
| T-L1-03 | 50% | storey split: firm ceilings per storey; our GF, FF and "all" lines in one item. Firm skirting for the whole house paired with our GF line only | the "all" line counted on top of the storeys; the storey join (ADR 0059) joining wrong | plain 0%, plain+join 25%, once+join 75% |
| T-L1-04 | 25% | double count: the firm writes one wall twice, inner and outer leaf, against our one cavity wall | count once not applied (plain gives 0%) | plain 0% |
| T-L1-05 | 0% | wrong job: another, smaller house's draft; the judge finds every kind of work | found (100%) taken for right | every mode 0% |
| T-L1-06 | 50% | generic node (node judge): half the items sit only on `ext_wall.general_m2`, `int_wall.unspecified` | the generic-node rule (E49, E79) not applied | plain 50%; ledger mode `node-once` |
| T-L1-09 | 100% with `--pull`, 50% without | split sockets: firm 8 nr (5.8.2); the judge pairs our 2 nr line, our 6 nr line of 5.8.2 is in no group; our cable (5.8.2, m) too. Control: a smaller house's 1 nr paired, 7 nr unmatched | the item compared on a part of our count (over 50%); a line of another unit pulled; the wrong-job control rising unseen (0% to 50% with the pull; `control_rises` flags it) | mode `once+pull`, money 1.0; a node-judge file refused |
| T-L1-10 | 100% with `--pull`, 0% without (ADR 0076's rule: 33%) | same sub-code, other item: firm towel rails 3 (5.6.1), shower 3 (5.1.2), floor build-up 20 m2 (1.1.3). Ours: towel rail 2 (paired) + towel warmer 1 (5.6.2), radiators 6 (5.6.1); shower tray 2 (paired) + level shower 1, screen 1 (5.1.2); build-up 18.5 m2 unpaired, the firm group has none of ours. Control: another box house, towel rail 1, tray 1 paired; radiators 9, screens 2, build-up 42 m2 unmatched | a pull by sub-code (radiators into the towel rails: 8 against 3; the screen as the shower); a family member left out; one clear candidate left not found; the wrong-job control lifted (ADR 0076's rule: 0% to 33%; this rule: 0%) | mode `once+pull`, `code_pulls` 2, `code_pairs` 1, money 1.0; control 0% plain and with `--pull` |
| T-L1-11 | with `--pull`: within 25% 2/3, 1 not found (old code: within 50% 3/3) | one candidate, other item: firm strip foundation 77.45 m (1.1.1), ground floor build-up 37.0 m2 (1.1.3), upper floor insulation 60 m2 (2.2.1), the judge pairs none. Ours, each the one candidate of its sub-code and unit: a DPC 104.45 m on `ext_wall.dpc_m` (2.5) written under 1.1.1; build-up 32.4 m2 (`low_floor.build_up_m2`); insulation 48 m2 (`upper_floor.mineral_wool_insulation`) | a one-candidate pair on code and unit alone (the DPC as the strip foundation, 34.9% off); a rule so tight that same-item pairs are lost | `code_pairs` 2 (B1, INS), never the DPC |
| T-L1-12 | with `--pull`: within 25% 2/3, 1 not found (W1.63 code: within 50% 3/3) | T-L1-11 in the real F-007 v3 shape: our DPC 104.45 m on `fnd.dpc_m`, which the dictionary places in 1.1.1, the firm strip foundation's own sub-code and element; build-up 32.4 vs 37.0 m2 (1.1.3), floor insulation 48 vs 60 m2 (2.2.1) | a one-candidate pair on the same element and sub-code but another item; a word check so tight that same-item pairs are lost | `code_pairs` 2 (B1, INS), never the DPC |
| T-L1-13 | with `--pull`: within 10% 1/3, within 25% 2/3, 1 not found (W1.65 code: 0 pairs, 3 not found) | a composite node named by its parts: firm 1.1.3 m2 "slab on hardcore and blinding, DPM, insulation, screed" 37.0 (no "build"); firm 2.1.5 m2 timber frame wall panels 120 (no "kit"); firm strip foundation 77.45 m. Ours: build-up 32.4 (`low_floor.build_up_m2`), kit 115 (`timber_frame.kit_m2`), DPC 104.45 m (`fnd.dpc_m`, 1.1.1) | a word check that knows only a composite node's stem word (F-002 build-up lost); an alias so wide the DPC pairs the strip; a word table that joins two "system" nodes | `code_pairs` 2 (B1, TF), never the DPC |
| T-L1-08 | p 0.0391 | McNemar: 10 firm lines, two drafts a side; B wins 8, loses 1; one line flips between A's own drafts | a wrong exact p (2 x 10 / 512), a flip counted as a change, noise not from A's two drafts | `qty_compare.compare` by cluster and by line, `evals.compare` (judge v2), ledger rows |

## Golden bug register (ADR 0066)

| Bug | Found on (job, rung) | Stage | Case | Test |
|---|---|---|---|---|
| W1.79: the stage score's ruler wrong: inventory coverage on NRM code and unit only (a DPC covered a strip foundation, a floor finish covered skirting, ridge and hip covered an abutment flashing); house layers summed with the whole (stud partition plus insulation 210.83 vs 87.96; floor plus board); routing by text missed compounds ("brickwork"), sent a whole ceiling line to a 12 m2 board layer, a basin line to the bath on a room word | first real stage score, F-007 and F-002, 15 Dec | ruler (stage score) | invented lines and houses on dictionary nodes: S1 four wrong covers and two controls, a 3.3.2 vs 3.3.1 ceiling; S2 stud 90 + insulation 90 + block 31, joists 50 + board 50; S3 brick, block, cavity insulation 100 each, a ceiling 226.94 + board 12, WHB 3 and bath 1; S4 the draft's pull flag | `tests/test_tech_golden_w179.py` (11 cases, all fail on W1.72; an unknown dictionary layer is refused) |
| W1.82: the stage score's ruler, four more from the W1.79 rerun: an unspecified floor finish read carpet and vinyl lines missing; "WC" below the minimum word length; a strip light not a batten luminaire; a flashing line read another unit through the glazed roof it abuts (place words named the item) | W1.79 rerun on saved runs, 15 Dec | ruler (stage score) | invented lines on dictionary nodes: T1 carpet 40 and vinyl 12 m2 on floor_finish.unspecified_finish, a roof structure not a covering, house grouping; T2 WC, W.C., toilets; T3 strip light, fluorescent; T4 flashing to glazed roof, a ceiling control; T5 underfloor heating, coats, architrave, iron fencing, water points, fire-rated door; T6 trenching, turfing, gullies, sandstone, and words that stay whole | `tests/test_tech_golden_w182.py` (23 cases; every bug case fails on W1.79, the controls pass on both) |
| W1.87: the expected set's first real build: supply + install lines of one item summed (2 + 2 = 4; gate 1 + 1); two options for one drive summed; one item's fire doors on a general and a specific node, agreed and unchecked; a wall below DPC and internal blockwork on one node, agreed and unchecked; an m3 line with width x depth printed left unit_differs | the second work job's expected set, first build, 15 Dec (shapes only) | ruler (expected set) | invented T-EX02 (`evals/bench_expected.py` LINES2): Juliet balcony supply / install, gate supply / fit, option A / B drive, FD30 single, FD30 pair, flush doors, cavity wall below DPC, internal blockwork, wall board, moisture board to walls and ceiling, a 600 x 225mm strip in m3 | `tests/test_tech_golden_w187.py` (18 cases; 17 fail on W1.86, the one-dimension guard passes on both) |
| W1.87 rule 7: a line in another unit than its node with no dimension printed left unscored (a foundation wall in m2 on an m node) | Florin, 15 Dec, from the same build | ruler (expected set) | invented T-EX03 (`evals/bench_expected.py` LINES3, PAGES3): foundation cavity wall m2 (height 750 on the section only), slab m3 (150mm on the section), hardcore m3 (no depth on any page) | `tests/test_tech_golden_w187.py` (the 5 rule 7 cases; all fail on the first W1.87 commit) |
| W1.99: a firm line priced per point (lighting points, power points) put on the point node while our inventory lists the kinds; one item on two twin nodes (distribution board vs consumer unit, lift nr vs item) | F-012 inventory deep dive W1.96, causes B and D (shapes only) | ruler (expected set) | invented T-EX04 (`evals/bench_expected.py` LINES4, PAGES4): lighting points 10, power points 9, a consumer unit, a distribution board | `tests/test_tech_golden_w199.py` (12 cases; all fail on main before W1.99) |
| E78/E79: an unspecified node group scored right, the wrong-job control rose to 14% | F-011 vs F-007 control (E79) | judge | T-L1-06 | `tests/test_tech_golden_l1.py::test_l1_06_generic_node_never_proves_a_match` |
| W1.63 A: the one-candidate pair joined different items: our DPC (104.45 m, node `ext_wall.dpc_m`, 2.5, written under 1.1.1) paired to the firm strip foundation (77.45 m, 1.1.1) | F-007 rescore with `--pull` (W1.61), 15 Dec | judge (code mend) | T-L1-11 (old code: 3 pairs, the strip foundation 34.9% off; new: 2 pairs, the strip not found; build-up and floor insulation still pair) | `tests/test_tech_golden_l1.py::test_l1_11_one_candidate_pair_needs_the_item_not_only_code_and_unit`, `tests/test_code_pull.py::test_w163_one_candidate_needs_a_node_of_the_firm_element` |
| W1.65: the one-candidate pair still joined different items when the node sits in the firm element: our DPC (104.45 m, node `fnd.dpc_m`, 1.1.1) paired to the firm strip foundation (77.45 m, 1.1.1) | F-007 v3 run, rescore with `--pull` (W1.63 rule), 15 Dec | judge (code mend) | T-L1-12 (W1.63 code: 3 pairs, the strip foundation 34.9% off; new: 2 pairs, the strip not found; build-up and floor insulation still pair) | `tests/test_tech_golden_l1.py::test_l1_12_one_candidate_pair_needs_the_item_named_not_only_its_element`, `tests/test_code_pull.py::test_w165_one_candidate_needs_its_item_named_in_the_firm_text` |
| W1.66: W1.65 lost a right pair: our floor build-up (32.4 m2, `low_floor.build_up_m2`) against the firm 1.1.3 m2 line (37.0), whose text lists the floor's layers, never "build" | F-002, rescore with `--pull` (W1.65 rule), 15 Dec | judge (code mend) | T-L1-13 (W1.65 code: 0 pairs, 3 not found; new: build-up and timber frame kit pair, the strip not found) | `tests/test_tech_golden_l1.py::test_l1_13_a_composite_node_is_named_by_its_layers` |
| W1.61: the code pull by sub-code (ADR 0076) pulled other items into a group: radiators 6, thermostats 6, a programmer 1 into the towel rails (17 against 5); flue into boiler; duct terminals into fans; a screen into the shower | F-007 free rescore with `--pull` (15 Dec): within 10% 20 -> 19 of 46, within 25% 29 -> 26 | judge (code mend) | T-L1-10 (old code: 33%, the towel rail item over 50%, control 33%; new: 100%, control 0%); T-L1-09 kept under the family rule (node ids added) | `tests/test_tech_golden_l1.py::test_l1_10_pull_by_item_family_and_one_candidate_and_the_control_stays_down`, `tests/test_code_pull.py` |
| W1.54: our unmatched line of the group's sub-code and unit left out, so the item compared 2 against 8 | F-007, inventory v3 deep dive (15 Dec): 5.8.2 nr, R52 / R53 6 against 2, R49 10 against 1 | judge | T-L1-09 (old code: 50%, the socket item over 50%; `--pull`: 100%) | `tests/test_tech_golden_l1.py::test_l1_09_split_sockets_pulled_by_sub_code_and_the_control_catches_a_rise`, `tests/test_code_pull.py` |

## How it gates a change

- Every case runs in every `pytest` and in the push gate: a change that breaks a planted answer cannot be pushed.
- A failed case is a bug to fix. A planted answer changes only with an ADR that says why it was wrong.
- Markers: `techgolden`, `tech_l1` (default run).

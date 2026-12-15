# 0081. Code pull by item family, and one candidate for a firm group with none of ours

Date: 2026-12-15. Status: **proposed** (manager's brief W1.61, Florin approved the item on 15 Dec: every loss found
on the golden jobs becomes a synthetic test, then the fix; Florin accepts or changes the rule). **Supersedes the rule
of ADR 0076** (pull by NRM 1 sub-code and unit); its flag, log and gates stay. Builds on ADR 0053 (count mode
recorded), ADR 0066 (tech golden case), ADR 0074 (bands), ADR 0075 (target 85% within 10%), ADR 0080 (prompts tuned
on the bench first). NRM 1 sections it scores: 5.1, 5.6, 5.8, 1.1.

## Context

- ADR 0076 pulled a line of ours the judge left in no group into the one group holding a firm line of its sub-code
  (`x.y.z`) and unit, and a line of ours.
- Free rescore of F-007 (numbers only): with that rule, within 10% went **20 -> 19 of 46**, within 25% **29 -> 26**.
  It pulled different items that share the sub-code: radiators 6, thermostats 6 and a programmer 1 into the towel
  rail group (17 against the firm's 5, over 50%); the flue into the boiler group; duct terminals into the fans group;
  a shower screen (not the level shower) into the shower group (right total, by accident).
- Same sub-code is not same item. The dictionary node is: `heating.towel_rail_nr` and `local_heat.towel_warmer_nr`
  are one item on two nodes; `heating.radiator_nr` is another item.
- The judge also leaves pairs: a firm group with no line of ours while one line of ours of its sub-code and unit sits
  in no group (a floor build-up to one room).

## Decision

```mermaid
flowchart LR
    m["judge's groups<br/>(after storey join)"] --> u{"our line in<br/>no group?"}
    u -- yes --> f{"groups holding a line of ours<br/>of its item family and element,<br/>and a firm line in its unit"}
    f -- "exactly 1" --> p["pulled<br/>(logged)"]
    f -- "2 or more" --> l["left out (logged)"]
    m --> e{"firm group with<br/>no line of ours?"}
    e -- yes --> c{"lines of ours in no group,<br/>its sub-code and unit (and room)"}
    c -- "exactly 1, its node<br/>in the firm element" --> q["paired<br/>(logged)"]
    c -- "2 or more" --> l
    p --> s["qty_right, count once"]
    q --> s
```

1. **Family pull** (`judge_flow.code_pull`, step 1). A line of ours in no group joins a group when all hold: it has a
   quantity, a unit, a code of two levels or more and a node of an item family; the group holds a line of ours of
   the same family and the same NRM 1 element (`x.y`); the group holds a firm line in its unit. Exactly one group.
2. **Item family** (`judge_flow.family`): the node's stem (the id after the last dot, without its unit tail:
   `heating.towel_rail_nr` -> `towel_rail`), or the small alias table `FAMILY_ALIAS` for one item drawn on two
   nodes: `towel_warmer ~ towel_rail`, `level_shower ~ shower_tray`. An `other` or `general` node has no family
   (it cannot prove an item, E79). A line with no node is never pulled. The table never joins items that only share
   a sub-code; a new alias needs a golden case.
3. **One candidate** (step 2, after the pulls). A firm group with no line of ours, whose firm lines are of one
   sub-code and unit, takes the one line of ours still in no group of that sub-code and unit (and of its room when
   both sides name one; today neither side carries a room, so the rule rests on sub-code, unit and one candidate).
   **The candidate must be the item** (W1.63, `judge_flow.pairs_item`): its node is of an item family and the data
   dictionary places that node in the firm lines' NRM 1 element (`x.y`, `judge_flow.node_element`; a merged id
   follows its merge). The line's own code is the section it was written under, not the item. No node, an `other`
   or `general` node, or a node the dictionary does not hold: no pair. Two candidates, or one line wanted by two
   such groups: nothing moves, logged.
4. Grouped lines and firm lines never move. Count once still applies. Logged in `judge-flow.json` `code_pulls`:
   `pulled`, `paired`, `left_out` (each with ref, group(s), why); the score holds `code_pulls` and `code_pairs`.
5. Kept from ADR 0076: behind `--pull` (count mode `+pull`), pair judge only, rescores saved matches with no model
   call, **off the headline** until the wrong-job control run with `--pull` stays under its bar and McNemar on within
   10% says better on the work jobs; then Florin turns it on.
6. A pair only the judge can see (firm "remote switched socket" against our single sockets whose basis says
   "controlled by the remote panel") is not code's: it goes to the prompt bench (ADR 0080; parking lot P190).

## Evidence (synthetic; tech golden T-L1-10, `tests/test_code_pull.py`)

| | right job, within 10% | wrong-job control, within 10% |
|---|---|---|
| no pull | 0/3 = 0% | 0/3 = 0% |
| ADR 0076 rule | 1/3 = 33% (towel rails 2 + radiators 6 = 8 against 3) | 1/3 = 33% (rises, bar 10%) |
| this rule | 3/3 = 100% | 0/3 = 0% |

T-L1-09 (split sockets, one node) holds under the family rule: 50% -> 100%, and its control still rises (0% -> 50%;
`control_rises` flags it): a wrong job's sockets split over two lines of one node are one family.

### W1.63: one candidate needs the item (15 Dec, F-007 rescore with `--pull`)

The rescore paired our DPC line (node `ext_wall.dpc_m`, element 2.5; written under 1.1.1, m, 104.45) to the firm
strip foundation (1.1.1, m, 77.45): the one candidate of the sub-code and unit in an empty firm group. Code and unit
are not the item. The brief asked for "same item family or same element"; a firm line has no node, so the family
cannot be compared on its side, and "some node of the family sits in the element" would let the DPC back in
(`fnd.dpc_m` is in 1.1). The rule kept: the candidate's node is in the firm element. Same-item pairs keep working:
a floor build-up (`low_floor.build_up_m2`, 1.1) against the firm's 1.1.3 build-up (F-002 R15: ours 32.4, firm 37.0),
an upper floor insulation (2.2) against the firm's 2.2.1 (F-007 R5). A DPC on `fnd.dpc_m` (1.1) still pairs with
a lone 1.1.1 m firm group: the dictionary itself puts it there; the judge, not code, tells it from a strip.
Tech golden T-L1-11: old code 3 pairs (within 50% 3/3, the strip foundation 34.9% off on our DPC); new 2 pairs,
the strip foundation not found, within 25% 2/3.

### W1.65: the item, not only its element (15 Dec, F-007 v3 run)

On the real F-007 v3 run our DPC sits on `fnd.dpc_m`, which the dictionary places in 1.1.1: the strip foundation's
own sub-code and element. The W1.63 rule (node in the firm element) let it pair again: our DPC 104.45 m against the
firm strip foundation 77.45 m (25-50%, wrong item). The brief's options:

- (a) the node's dictionary sub-code equals the firm line's x.y.z: does not hold, `fnd.dpc_m` and `fnd.strip_m` are
  both 1.1.1.
- (b) the firm line's text names the node's item, by plain word match: chosen.

**Rule kept** (`judge_flow.names_item`, called by `pairs_item`): on top of the W1.63 rule, one firm line of the group
must name the item. The item words are the node's stem and its family (`FAMILY_ALIAS`), split on `_`, three letters
or more (`build_up` -> `build`; "up" proves nothing); a small `WORD_ALIAS` gives another word for one (`dpc` ~
`damp`; a new row needs a case). A word matches a word of the text, a plural `s` aside. No model. When in doubt it
refuses: the firm group stays not found, never a wrong pair. "Concrete strip foundation" names no DPC; "Ground floor
build-up" names `low_floor.build_up_m2`; "Upper floor insulation between joists" names
`upper_floor.mineral_wool_insulation`. Tech golden T-L1-12 (`fnd.dpc_m`): W1.63 code 3 pairs, within 50% 3/3 (the
strip 34.9% off on our DPC); new 2 pairs, the strip not found, within 25% 2/3. T-L1-11 unchanged. Known limits: a
firm text naming our item in passing ("brickwork up to DPC" on a strip line) can still pair; a firm text that names
the item in other words loses the pair (not found, as before the pull). The sentence above "A DPC on `fnd.dpc_m`
(1.1) still pairs ... the judge, not code, tells it from a strip" no longer holds.

### W1.66: a composite node is named by its parts (15 Dec, F-002)

On the real F-002, W1.65 lost a pair that was right: our floor build-up (`low_floor.build_up_m2`, 32.4 m2) against
the firm 1.1.3 m2 line (37.0 m2, within 25%) is now not found. The only item word of that node is "build"; the firm
text lists the floor's layers and never says "build". This is the known limit named above: the item in other words.

**Rule kept** (`judge_flow.COMPOSITE_WORDS`, read by `names_item`): a node whose stem names a set of layers or parts
is also named by the parts its dictionary row (`what`) lists, in the plain words a UK estimator uses. Keyed by node,
not by word: "system" means gutters on `rwg.system_item` and drains on `drain.system_item`, so a word table would join
them. Our own words, from the dictionary; no firm text. Everything else in the pair stays: the node's element, the
firm sub-code and unit, one candidate. Rows (the audit of every node whose stem is a set: `build_up`, `kit`,
`package`, `system`, `room_set`):

| Node | Words |
|---|---|
| `low_floor.build_up_m2` | slab, screed, hardcore, blinding, membrane, dpm, insulation, concrete, floor, levelling |
| `timber_frame.kit_m2` | frame, panel |
| `roof_struct.package_item` | roof, framing, covering |
| `rwg.system_item` | gutter, guttering, rainwater, downpipe |
| `drain.system_item` | drain, drainage |
| `heating.wet_radiator_system_m2` | heating, pipework |
| `comms.av_system_item` | audio, visual |
| `control.system_item` | control, bms |
| `sanitary.room_set_item` | suite, sanitaryware, appliance |

Audited and left out, their stem already names the item: `roof_struct.composite_deck_m2` (deck),
`soffit.composite_board_m2` (board), `paving.stone_setts_m2` (setts). Item-unit rows make no quantity group today
(T-L1-13 tried the drainage sum: no group), so only the m2 rows can move a score now. No row reaches `fnd.dpc_m`
or a 1.1.1 m line: the DPC stays out of the strip foundation (T-L1-12, T-L1-13). Tech golden T-L1-13: W1.65 code 0
pairs, all three not found; new 2 pairs (build-up within 25%, timber frame kit within 10%), the strip not found.
Known limit: a wide word ("floor", "concrete", "roof") can name a different item of the same sub-code and unit; the
one-candidate rule is the guard (two candidates: nothing moves).

## Consequences

- The F-007 losses named above cannot come back by this rule. The F-007 gain ADR 0076 was built for (sockets on
  three nodes) is kept only where the unmatched line shares a node family with a grouped one; sockets on another
  socket node are not pulled. A rescore of F-007 with `--pull` on the laptop shows which (to do, before any switch-on).
- The one-candidate pair can lift a control by chance (a wrong house's one build-up line within 10%). The control
  stays the gate; T-L1-10 asserts it stays down on its case.
- Rule in the [rules register](../architecture/design/rules-register.md); cases T-L1-09 and T-L1-10 in the
  [golden bug register](../architecture/design/tech-golden.md).

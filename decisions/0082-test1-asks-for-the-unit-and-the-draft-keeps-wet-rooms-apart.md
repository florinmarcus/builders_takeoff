# 0082. Test 1 asks for the unit an item is measured in; the draft keeps wet rooms apart

Date: 2026-12-15. Status: **proposed** (manager's brief W1.64, the F-002 deep dive on the drawings-only set; Florin
accepts or changes the rules). Builds on ADR 0066 (every golden bug gets a tech golden case first), ADR 0067 (fail
early), ADR 0079 (drawn, implied, not shown), ADR 0080 (prompts on the bench first). NRM 1 sections: 2.3.2, 2.5.1,
3.1.1, 3.2.1, 7.1.1 (by number only).

## Context

F-002 deep dive (drawings-only set, 14 measured lines, 8 not found; ids, codes and units only):

- R6 7.1.1 m and R20 2.5.1 m: the inventory held 7.1 in nr, item, m2 and 2.5.1 in m2, nr, nr. An entry of the right
  element in the wrong unit passes every test 1 check, so the length items were lost silently.
- R32 2.3.2 m: a glazed roof and the walls listed, no abutment flashing. W1.59 C7 asks for it only where "lean-to"
  is printed.
- R41, R42 3.2.1 m2: one unnamed floor finish for all storeys, no layer. W1.59 C13 (`floorsplit`) splits it per
  storey into wet rooms and the rest; a printed screed had no check.
- R46 3.2.1: no skirting on any storey, no skirting decoration.
- R50 3.1.1 m2: the house measured the wall finish room by room; the draft summed wet rooms and the rest in one line.

## Decision

```mermaid
flowchart LR
    ks[("inventory")] --> t1{"test 1"}
    t1 --> p["printed by unit:<br/>dpc, tray, closer, coping (2.5.1 m)<br/>flashing, apron (2.3.2 m)<br/>toothing, chase, tie into existing (7.1.1 m)<br/>screed (3.2.1 m2)"]
    t1 --> i["implied:<br/>glazed roof + walls -> flashing (2.3.2 m)<br/>new walls + altered house -> junction (7.1.1 / 2.5.1 m)<br/>storey with rooms -> skirting (3.2.1 m)<br/>painted skirting -> decoration (3.2.1 m2)"]
    p & i --> m["miss: an entry or a question<br/>(never a quantity)"]
    h[("house: wall finish<br/>room by room")] --> d["draft: unnamed finish node,<br/>wet and dry rooms both named<br/>-> two lines + total row"]
```

1. **Test 1, printed by unit.** A word printed on a proposed drawing (title, label, note, schedule row; never the
   transcriber's prose; a line saying no, not, by others, retained, and for walls and screed existing, is skipped)
   needs an entry or question on a node of that element and unit. An entry of the element in another unit does not
   hold it. Flashing and screed name their nodes (a ridge is no flashing; the unnamed finish is no screed).
2. **Test 1, implied** (ADR 0079 IMPLIED: a drawn thing plainly needs it). A glazed roof with walls listed meets a
   wall: an abutment flashing (one miss with the lean-to rule, not two). New external walls on a job that alters an
   existing building meet the old walls: a junction entry (toothing, starters, tie-in, or a junction count). A storey
   drawn with rooms has skirtings; a timber or unnamed skirting needs its decoration.
3. **Draft, plain code.** An entry on an unnamed finish node (wall, floor, ceiling), not already split by a mark,
   whose house quantities name rooms of both kinds, is written as two lines (wet rooms, other rooms) and a total row.
   Quantities are not changed; the cells regroup. Room kinds by the floor split's words (bath, en-suite, shower, WC,
   cloak, toilet).
4. No prompt changes. The inventory prompt asking for these items is a bench item (P194), opt-in until better.

## Consequences

- Each new miss stops the house until the inventory lists an entry or a question (rule 4: never a guess). False
  misses cost a question, not a quantity.
- The box houses (T-L3, T-L3B) and T-L2 draw rooms and no skirting: their test 1 now names it. The L3 and L3B accept
  files add the skirting misses with a reason (as W1.46 did); T-L2's expected misses add them. No planted quantity
  changes.
- Not yet run on the 6 work jobs: the gain on F-002 is shown by construction (tech golden W1.64), not measured.

## W1.67: two false-miss sources (15 Dec 2026, manager's brief)

Test 1 on the 9 saved inventories (latest per job): 15 item misses, 3 false. Two sources, both fixed in plain code
(`extract/fillcheck.py`; cases in `tests/test_tech_golden_w167.py`):

1. **Junction only on evidence.** The joint of new walls to an existing building (7.1.1 or 2.5.1 m) fired on a listed
   2.5 entry and a listed 7.1 entry alone (F-008: alterations inside, no joint). Now it also needs a proposed sheet
   (not an existing, survey or planning sheet) to print the joint: toothing, wall starters, starter kit, tied, bonded,
   keyed, joined, abutting or built into or against existing, junction with existing, or new walls and an existing
   wall, house or building on one line (`junction_shown`). A line saying no, not, by others or retained is skipped.
   No evidence: no miss. An existing outline drawn touching a new wall is not read (no geometry in test 1): P-row.
2. **A document page is no unread sheet.** A page the scan classed as no drawing (`pages.py` `is_drawing`: under A3
   and under 300 vector lines) that has a text layer is a specification, scope or appendix page: reported as
   `skipped: document page, text only (not a drawing)`, no miss (F-012: 47). A drawing sheet, a page with no text
   layer (a scanned drawing) or a page from an older scan with no `drawing` flag still misses when not read.

Risk: a spec page that holds work and is neither read nor digested is no longer named by test 1; the spec digest
(W1.45, E58) is where such a page is read.


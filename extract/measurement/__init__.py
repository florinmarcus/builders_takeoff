"""Measurement (ADR 0068): the house, one measurement of one frozen key set. Its one validator and its rules.

Glossary and rules: architecture/design/domain-model.md (Measurement: `House`). Contract:
architecture/design/dictionary/stages/3-house.md. The house is built in extract/house8.py (stage and entry point);
other repos read it through `takeoff.quantities` (ADR 0062).

    validate.py     validate_house: every house rule, one named function each; validate_results per call
    groups.py       lost groups (a rule) and groups asked (a record) by NRM group
    services.py     services_findings: wet rooms and symbol counts against the scan (W1.55): doubts, then questions;
                    legend_items_uncounted (W1.92): every legend item counted or asked, else refused; per SYM- sheet
                    within 0 (W1.113)
    coverage.py     coverage_findings: RWP tags, lintel rows, printed build-up (W1.108), door sets against the door
                    schedule per storey and kind (W1.113): doubts, then code questions
    walls.py        wall_problems: internal walls against the code wall runs, every thickness class (W1.93)
    finishes.py     finish_findings: wall finishes vs lining faces, ceilings vs printed room areas, room perimeters
                    from code rooms (W1.107): doubts in the int call, then code questions
    roof.py         roof_findings: roof layers against the slope or plan of the frame's roof parts they cite, a VCL
                    on every part the roof insulation lies on (W1.121): doubts, then code questions
    carry.py        carry (W1.114): a layer asked as an overlap takes its build-up sibling's area; implied counts
                    one per counted parent (tray, screen, cold and waste points): ask or measure alike in every run
    assumptions.py  house_assumed: which quantities rest on an assumption (the chain), for the draft's flags
"""
from extract.measurement.assumptions import house_assumed
from extract.measurement.groups import LOST_GROUP_MIN, groups_asked, lost_groups
from extract.measurement.validate import SheetFacts, validate_house, validate_results

__all__ = ["LOST_GROUP_MIN", "SheetFacts", "groups_asked", "house_assumed", "lost_groups", "validate_house",
           "validate_results"]

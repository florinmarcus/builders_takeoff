"""The add of a build-up: its checks, in the contract's order (design: architecture/design/build-ups.md, "Rules")."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields

from bim.bimmodel import build_up_rules, rules
from bim.bimmodel.elements import Basis, BuildUp, BuildUpIn, Question, Refused, StoreyIn


def refusal(b: BuildUpIn, storeys: Mapping[str, StoreyIn], questions: Mapping[str, Question], held: Mapping[str, BuildUp]) -> Refused | None:
    """Why it is not taken, or None. It moves no wall, so a closed storey takes it."""
    refused = rules.source_missing(b.source) or build_up_rules.bad_build_up(b)
    for s in b.storeys:
        refused = refused or rules.storey_unknown(s, storeys)
    if b.question is not None:
        refused = refused or rules.basis_unanswered([("build-up", Basis.ASSUMED, b.question)], questions)
    return (refused or build_up_rules.layer_printed(b) or build_up_rules.part_unplaced(b, questions)
            or build_up_rules.build_up_twice(b, list(held.values())))


def taken(b: BuildUpIn, bid: str) -> BuildUp:
    return BuildUp(**{f.name: getattr(b, f.name) for f in fields(b)}, id=bid)

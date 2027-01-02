"""A change of the BIM model that the viewer's contract does not know of turns this red (W1.570, issue 549; design: architecture/design/viewer.md, "What turns red")."""
from __future__ import annotations

from dataclasses import field, fields, make_dataclass

import pytest

from bim.bimmodel import elements
from bim.viewer.fields import FIELDS, OUT

ASK = ("Does the viewer need this? Put it in the contract (bim/viewer/house.schema.json) and in the writer, or write why not in bim/viewer/fields.py. "
       "Tell the product owner, who tells the designer: issue 549.")
DRAWN = ("StoreyIn", "Room", "Wall", "Opening", "LoneDoor", "Hole", "Under", "CeilingHole")


def unknown(record, listed):
    """What the record has and the list does not, and the other way round, in words."""
    has = {f.name for f in fields(record)}
    return [*(f"{record.__name__}.{n} is new. {ASK}" for n in sorted(has - set(listed))), *(f"{record.__name__}.{n} is gone, and the viewer's file was made from it. {ASK}" for n in sorted(set(listed) - has))]


def test_every_field_of_the_bim_model_is_in_the_viewers_file_or_says_why_not():
    assert {c.__name__ for c in FIELDS} == set(DRAWN)
    assert not [x for record, listed in FIELDS.items() for x in unknown(record, listed)]
    assert all(x.strip() and not (x.startswith("left out") and len(x) < len(OUT) + 10) for listed in FIELDS.values() for x in listed.values())


def test_a_new_kind_of_thing_in_the_bim_model_is_seen_too():
    """What is added to the BIM model has an offer that ends in "In": each is on the list, or named here with why it is no thing the viewer draws."""
    not_drawn = {"WallTypeIn": "a row of a legend", "StoreyIn": "on the list by this name", "WallIn": "Wall", "OpeningIn": "Opening", "LoneDoorIn": "LoneDoor", "RoomIn": "Room", "HoleIn": "Hole", "CeilingHoleIn": "CeilingHole"}
    offers = {n for n, x in vars(elements).items() if isinstance(x, type) and n.endswith("In")}
    assert offers == set(not_drawn), f"A new kind of thing: {sorted(offers ^ set(not_drawn))}. {ASK}"


@pytest.mark.parametrize("record", list(FIELDS), ids=lambda c: c.__name__)
def test_a_field_added_or_taken_away_is_red_and_says_whom_to_tell(record):
    """The try: each record of the BIM model with one field more, and with one less."""
    more = make_dataclass(record.__name__, [("made_up", int, field(default=0, kw_only=True))], bases=(record,), frozen=True)
    said, = unknown(more, FIELDS[record])
    assert said.startswith(f"{record.__name__}.made_up is new.") and "Tell the product owner" in said
    name = next(iter(FIELDS[record]))
    less = make_dataclass(record.__name__, [f.name for f in fields(record) if f.name != name])
    said, = unknown(less, FIELDS[record])
    assert said.startswith(f"{record.__name__}.{name} is gone") and "Tell the product owner" in said


def test_nothing_of_the_bim_model_knows_of_the_viewer():
    from pathlib import Path
    for part in ("bimmodel", "joblist", "draft"):
        assert not [p.name for p in (Path(elements.__file__).parents[1] / part).rglob("*.py") if "bim.viewer" in p.read_text(encoding="utf-8")]

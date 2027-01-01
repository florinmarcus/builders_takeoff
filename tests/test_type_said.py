"""W1.546: the type of an inside wall as a person says it, a record beside the wall (bim/bimmodel/type_said.py). Every size and name is invented."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, Source, StoreyIn, TypeSaidIn, Value, WallIn

G, FIRST = "Ground floor", "First floor"
PLAN, ANSWER = Source("P-101", 1, "scaled"), Source("P-101", 1, "the type of the wall: by your answer")


def house() -> BimModel:
    """W1, W2: inside walls of the ground floor; W3: an outside wall of it; W4: an inside wall of the first floor."""
    m = BimModel()
    for name, level in ((G, 0.0), (FIRST, 2.7)):
        assert m.add_storey(StoreyIn(name, Value(level, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), PLAN)).accepted
    for st, x, thick, external in ((G, 4.0, 0.1, False), (G, 7.0, 0.1, False), (G, 10.0, 0.3, True), (FIRST, 4.0, 0.1, False)):
        assert m.add_wall(WallIn(st, ((x, 0.0), (x, 8.0)), ((x + thick, 0.0), (x + thick, 8.0)), external, PLAN, Basis.SCALED,
                                 height=None if external else Value(2.4, Basis.DIMENSIONED), status=None if external else "existing")).accepted
    return m


def said(wall="W1", name="S1", made="", source=ANSWER):
    return TypeSaidIn(wall, name, made, source)


def test_the_type_of_a_wall_is_held_and_the_wall_stays_as_it_is():
    m = house()
    before, walls = m.snapshot(), m.walls
    assert m.say_type(said(name="  Twin  stud ", made="framed")).accepted
    assert m.types_said == {"W1": said(name="Twin stud", made="framed")} and m.walls == walls and m.walls["W1"].type is None and m.snapshot() != before


@pytest.mark.parametrize(("bad", "why"), [
    ({"wall": "W9"}, "No wall W9"), ({"wall": "W3"}, "outside wall"), ({"name": "  "}, "no name"), ({"made": "glass"}, "'glass'"),
    ({"name": "Not Given"}, "stands for the walls with no type"), ({"source": Source("", 1, "")}, "")])
def test_what_cannot_be_is_refused_and_nothing_is_held(bad, why):
    m = house()
    before = m.snapshot()
    got = m.say_type(replace(said(), **bad))
    assert not got.accepted and why in got.message and m.snapshot() == before


def test_a_wall_has_one_type():
    m = house()
    assert m.say_type(said()).accepted
    got = m.say_type(said(name="S2"))
    assert not got.accepted and "already" in got.message and m.types_said["W1"].name == "S1"


@pytest.mark.parametrize(("name", "made", "why"), [
    ("s1", "", "'S1' and 's1'"), ("S 1", "", "'S1' and 'S 1'"), ("S1", "brick or block", "made of")])
def test_on_one_floor_a_name_is_one_wall_written_one_way(name, made, why):
    m = house()
    assert m.say_type(said(made="framed" if made else "")).accepted
    got = m.say_type(said("W2", name, made))
    assert not got.accepted and why in got.message and list(m.types_said) == ["W1"]


def test_on_another_floor_the_same_name_may_be_another_wall():
    """One known refurbishment has one tag for two build-ups, each on its own floor."""
    m = house()
    assert m.say_type(said(made="framed")).accepted and m.say_type(said("W4", "s1", "brick or block")).accepted


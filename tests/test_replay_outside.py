"""W1.515: a replay names what moved round the house and among its doors, by floor. Every size is invented."""
from __future__ import annotations

import pytest

from evals import replay as rp
from evals import replay_outside as ro

G = "Ground floor"
BOX = [[[[0, 0], [10, 0]], [[0.3, 0.3], [9.7, 0.3]]], [[[10, 0], [10, 8]], [[9.7, 0.3], [9.7, 7.7]]]]


def line(item, quantity, asked=(), unit="m", storey=G, **more):
    return {"storey": storey, "item": item, "what": "all", "quantity": quantity, "unit": unit, "asked": list(asked), "elements": [], **more}


def of(held=36.0, round_=37.2, doors=3, outer=0, asked=(), walls=BOX, **more):
    lines = [*([line(ro.HELD, held, asked)] if held is not None else []), *([line(ro.ROUND, round_, asked)] if round_ is not None else []),
             *([line("Inside door", doors - 1, unit="nr"), line("Inside door", 1, unit="nr")] if doors else []), *([line("Outside door", outer, unit="nr")] if outer else [])]
    return {"lines": lines, "walls": {f"W{n}": {"storey": G, "external": True, "faces": f} for n, f in enumerate(walls, 1)},
            "doors": {"O1": {"storey": G, "kind": "door", "at": [5.0, 4.0]}}, **more}


def found(a, b, whole="", unsure=()):
    return {x.of: x for x in ro.compare("P-901", G, ro.read(a, G), ro.read(b, G), whole, unsure)}


@pytest.mark.parametrize("now, what, says", [
    (of(), "outside walls", ""),
    (of(round_=37.24, held=36.04), "outside walls", ""),
    (of(round_=37.26), "outside walls", "round the outside 37.20 to 37.26 m"),
    (of(held=35.0), "outside walls", "held 36.00 to 35.00 m"),
    (of(round_=None), "outside walls", "open now"),
    (of(held=None, round_=None, walls=()), "outside walls", "gone"),
    (of(asked=["no_ring"]), "outside walls", "a warning more: no_ring"),
    (of(doors=2), "inside doors", "1 less"),
    (of(outer=2), "outside doors", "2 more")])
def test_each_move_is_called_what_it_is_and_a_hair_is_none(now, what, says):
    x = found(of(), now)[what]
    assert (x.result, x.what) == ("moved" if says else "same", says)
    if says:
        assert found(now, of())[what].result == "moved"       # the other way round too


def test_a_closed_ring_that_was_open_and_the_words_for_both():
    x = found(of(round_=None), of())["outside walls"]
    assert (x.what, x.before, x.after) == ("closed now", "36.00 m, open", "36.00 m, closed, 37.20 m round")


def test_a_warning_gone_shows_though_no_metre_moves():
    assert found(of(asked=["wall_two"]), of())["outside walls"].what == "a warning less: wall_two"


@pytest.mark.parametrize("a, b, unsure, walls, doors", [
    (of(), of(), [("gap_words", [5.0, 0.2])], "not comparable", "same"),              # beside an outside wall, whatever it is
    (of(), of(), [("trace", [5.0, 6.0])], "same", "same"),                            # inside a ring that closes in both: no part of it
    (of(), of(round_=None), [("trace", [5.0, 6.0])], "not comparable", "same"),       # open in one: it may be what is missing
    (of(), of(), [("gap_words", [5.1, 4.1])], "same", "not comparable"),              # beside a door
    (of(), of(), [("near", [2.0, 6.0])], "same", "not comparable")])                  # asked whether it is a door
def test_what_the_ai_was_never_shown_is_never_green(a, b, unsure, walls, doors):
    for x in (found(a, b, unsure=unsure), found(b, a, unsure=unsure)):
        assert (x["outside walls"].result, x["inside doors"].result) == (walls, doors)


def test_where_nothing_of_the_floor_can_be_compared_nor_can_these():
    assert {x.result for x in found(of(), of(), "the AI was called").values()} == {"not comparable"}


def test_a_list_that_names_its_lines_otherwise_is_not_passed_as_the_same():
    other = of()
    for x in other["lines"]:
        x["item"] = {"Inside door": "Door inside", ro.HELD: "Outer wall", ro.ROUND: "Girth"}[x["item"]]
    assert {x.of: x.result for x in found(other, other).values()} == {"outside walls": "not comparable"}          # the first that is found
    other["walls"] = {}
    assert {x.result for x in found(other, other).values()} == {"not comparable"} and "inside doors" in found(other, other)


def test_a_house_of_two_blocks_has_a_list_each_and_both_count():
    x = ro.read(of(doors=2), G, ro.read(of(), G))
    assert (x.held, x.round, x.doors["inside doors"]) == (72.0, 74.4, 5)


def test_one_block_that_opens_is_told_though_the_other_closes():
    both, one = ro.read(of(), G, ro.read(of(), G)), ro.read(of(round_=None), G, ro.read(of(), G))
    for now in (one, ro.read(of(), G, ro.read(of(round_=None), G))):
        x = next(iter(ro.compare("P-901", G, both, now, "", [])))
        assert (x.result, x.what, x.after) == ("moved", "open now", "72.00 m, open")
    far = [("trace", [5.0, 6.0])]                             # open in one block: what is missing may be anywhere
    assert next(iter(ro.compare("P-901", G, one, one, "", far))).result == "not comparable"


def test_the_floors_go_apart_and_a_floor_with_neither_is_not_told():
    more = of()
    more["lines"].append(line(ro.HELD, 99.0, storey="First floor"))
    assert ro.read(more, G).held == 36.0 and ro.read(more, "First floor").held == 99.0
    assert not found(of(held=None, round_=None, doors=0, walls=()), of(held=None, round_=None, doors=0, walls=()))


def test_a_floor_that_stops_now_has_lost_its_walls_and_what_is_said_holds_no_place():
    a, b = rp.Replay("P-901", "a", "", 1, {"g": rp.Floor(G, outside=ro.read(of(), G))}), rp.Replay("P-901", "b", "", 1, {"g": rp.Floor(G, stop="04 build")})
    got = rp.beside("P-901", a, b)
    assert [(x.of, x.result, x.what) for x in got] == [("outside walls", "moved", "gone"), ("inside doors", "moved", "3 less")]
    said = "\n".join(rp.report(21, "t", [("P-901", a, b, [])]))
    assert "| P-901 | Ground floor | outside walls | 36.00 m, closed, 37.20 m round | - | moved: gone |" in said
    assert "[" not in said and "| outside walls | 0 | 1 | 0 |" in said

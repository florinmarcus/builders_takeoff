"""W1.515: a replay names what moved round the house and among its doors, by floor. Every size is invented."""
from __future__ import annotations

import json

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
    assert {x.of: x.result for x in found(other, other).values()} == dict.fromkeys(("outside walls", "inside doors", "outside doors"), "not comparable")
    other["walls"] = {}
    assert found(other, other)["inside doors"].result == "not comparable"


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


def test_the_floors_go_apart_and_a_floor_of_which_no_list_speaks_is_not_told():
    more = of()
    more["lines"].append(line(ro.HELD, 99.0, storey="First floor"))
    assert ro.read(more, G).held == 36.0 and ro.read(more, "First floor").held == 99.0
    assert not list(ro.compare("P-901", G, ro.Outside(), ro.Outside(), "", []))


def test_a_floor_that_stops_now_has_lost_its_walls_and_what_is_said_holds_no_place():
    a, b = rp.Replay("P-901", "a", "", 1, {"g": rp.Floor(G, outside=ro.read(of(), G))}), rp.Replay("P-901", "b", "", 1, {"g": rp.Floor(G, stop="04 build")})
    got = rp.beside("P-901", a, b)
    assert [(x.of, x.result, x.what) for x in got] == [("outside walls", "moved", "gone"), ("inside doors", "moved", "3 less")]
    said = "\n".join(rp.report(21, "t", [("P-901", a, b, [])]))
    assert "| P-901 | Ground floor | outside walls | 36.00 m, closed, 37.20 m round | - | moved: gone |" in said
    assert "[" not in said and "| outside walls | 1 | 0 | 1 | 0 |" in said


# ---- step 1d: the doubts on the totals, and what is not measured (W1.525) ------------------------------------------------------------------------------

def told(doubts=("ceiling",), missing=("Floor: Kitchen", "Not counted: a space with no name read, 1.20 m2"), storey=G, item="Ceiling area"):
    return {"lines": [line(item, 20.0, doubts, "m2", storey, what="All rooms listed"), line(item, 9.0, ["one_room"], "m2", storey, what="Kitchen")],
            "not_measured": [{"name": n, "storey": storey, "why": "x", "where": "y"} for n in missing]}


def both(a, b, whole=""):
    return {x.of: x for x in ro.compare_told("P-901", G, ro.read_told(a, G), ro.read_told(b, G), whole)}


@pytest.mark.parametrize("now, of_, says", [
    (told(), "doubts on totals", ""),
    (told(("ceiling", "no_stair")), "doubts on totals", "Ceiling area: a doubt more: no_stair"),
    (told(()), "doubts on totals", "Ceiling area: a doubt less: ceiling"),
    (told(item="Floor area"), "doubts on totals", "Ceiling area: no total now; Floor area: a total now"),
    (told(missing=["Floor: Kitchen"]), "not measured", "1 less: Not counted"),
    (told(missing=["Floor: Kitchen", "Floor: Study", "Not counted: a space with no name read, 1.20 m2"]), "not measured", "1 more: Floor"),
    (told(missing=["Floor: Study", "Not counted: a space with no name read, 1.20 m2"]), "not measured", "another one: Floor"),
    (told(missing=["Floor: Kitchen", "Not counted: a space with no name read, 1.23 m2"]), "not measured", "")])
def test_doubts_on_totals_and_what_is_not_measured_are_named_by_kind(now, of_, says):
    x = both(told(), now)[of_]
    assert (x.result, x.what) == ("moved" if says else "same", says)
    if says:
        assert both(now, told())[of_].result == "moved"


def test_new_wording_alone_is_no_move_and_a_count_that_changes_is():
    other = told()
    other["not_measured"][0] |= {"why": "other words", "where": "elsewhere"}
    assert both(told(), other)["not measured"].result == "same"
    assert both(told(missing=["Roof lights, by their tags: 2"]), told(missing=["Roof lights, by their tags: 3"]))["not measured"].what == "another one: Roof lights, by their tags"


@pytest.mark.parametrize("was, now, moved", [
    ("Not counted: 3 scraps under 0.5 m2", "Not counted: 2 scraps under 0.5 m2", True), ("Floor: Bedroom 2", "Floor: Bedroom 3", True),
    ("Not counted: Store, 3.10 m2", "Not counted: Store, 3.14 m2", False), ("Not counted: 1,20 m2 and 2.00 m2", "Not counted: 1,25 m2 and 2.01 m2", False)])
def test_only_a_size_is_let_be_in_a_name_never_a_count_nor_a_rooms_number(was, now, moved):
    assert (both(told(missing=[was]), told(missing=[now]))["not measured"].result == "moved") is moved


def test_a_total_that_no_longer_waits_for_an_answer_has_moved_though_its_size_is_the_same():
    """Of the whole house too, where a line of any floor waits."""
    was = told()
    was["lines"][1]["waits"] = [3]
    was["lines"].append(line("Ceiling area", 20.0, ["ceiling"], "m2", "Whole house", what="All rooms listed"))
    now = told()
    now["lines"].append(was["lines"][-1])
    assert both(was, now)["doubts on totals"].what == "Ceiling area: a doubt less: waits for an answer"
    assert ro.read_told(was, None).doubts == {"Ceiling area": ["ceiling", "waits for an answer"]} != ro.read_told(now, None).doubts
    other = told()
    other["lines"][1] |= {"waits": [1], "item": "Floor area"}
    assert both(told(), other)["doubts on totals"].result == "same"          # a line of another item says nothing of this total


@pytest.mark.parametrize("storey", [G, None])
@pytest.mark.parametrize("second, says", [
    (["ceiling"], "block 2, Ceiling area: a doubt less: no_stair"), (None, "block 2, Ceiling area: no total now"), (["ceiling", "no_stair"], "")])
def test_what_one_block_loses_is_told_though_the_other_still_has_it(tmp_path, storey, second, says):
    """A house in blocks has a list each, in a folder of its own, and the replay reads them as they are kept."""
    def side(name, *blocks):
        home = tmp_path / name
        for n, doubts in enumerate(blocks, 1):
            (at := home / "list" / str(n)).mkdir(parents=True)
            lines = [] if doubts is None else [line("Ceiling area", 20.0, doubts, "m2", storey or "Whole house", what="All rooms listed")]
            (at / "list.json").write_text(json.dumps({"lines": [*lines, line("Floor area", 9.0, unit="m2", what="Kitchen")], "rooms": {}, "not_measured": []}))
        return rp.Replay("P-901", name, "", 1, {"g": rp._floor(G, home, "g", [], True)}, whole_house=rp.told_of_house(home))
    full = ["ceiling", "no_stair"]
    got = [x for x in rp.beside("P-901", side("was", full, full), side("new", full, second)) if x.of == "doubts on totals" and x.floor == (storey or "whole house")]
    assert [(x.result, x.what) for x in got] == [("moved" if says else "same", says)]


@pytest.mark.parametrize("state", ["read by eye", "said by the estimator", "question"])
def test_a_total_that_says_no_more_how_it_is_known_has_moved(state):
    """The size, the rooms and the causes of doubt are the same: only the draft looks surer."""
    was, now = told(), told()
    was["lines"][0]["status"], now["lines"][0]["status"] = state, "readings agree"
    assert both(was, now)["doubts on totals"].what == f"Ceiling area: a doubt less: {state}"
    assert both(now, now)["doubts on totals"].result == "same"


def test_what_makes_a_floor_not_comparable_counts_here_and_no_room_is_named():
    x = both(told(), told(missing=["Floor: Zanzibar"]), "the AI was called")
    assert {y.result for y in x.values()} == {"not comparable"}
    said = "\n".join(ro.report([(G, y) for y in x.values()]))
    assert "Zanzibar" not in said and "Kitchen" not in said and "Kitchen" not in str(ro.read_told(told(), G))


def test_the_whole_house_has_a_row_of_its_own():
    def side(missing):
        f = rp.Floor(G, told=ro.read_told(told(), G))
        return rp.Replay("P-901", "v", "", 1, {"g": f}, whole_house=ro.read_told(told(("no_stair",), missing, None) | {"lines": [line("Floor area", 40, ["no_stair"], "m2", "Whole house", what="All rooms listed")]}, None))
    got = [x for x in rp.beside("P-901", side(["Windows"]), side([])) if x.result != "same"]
    assert [(x.floor, x.of, x.what) for x in got] == [("whole house", "not measured", "1 less: Windows")]


def test_a_floor_with_no_outside_door_on_either_side_is_the_same_where_both_lists_speak_of_the_floor():
    x = found(of(), of())["outside doors"]
    assert (x.result, x.before, x.after) == ("same", "0", "0")
    said = "\n".join(ro.report([(G, y) for y in found(of(), of()).values()]))
    assert "| outside doors | 1 | 1 (1 with none on either side) | 0 | 0 |" in said and "| inside doors | 1 | 1 | 0 | 0 |" in said

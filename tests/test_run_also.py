"""W1.523: beside the question at the third stop stands every other one that is open, for the session to say which of them the same answer serves."""
import json

import pytest

from bim.joblist import questions as qs
from bim.joblist.answers import Spot
from bim.joblist.lines import TOTAL
from bim.run import also, money
from bim.run.gates import Refused
from bim.run.run import Stop
from tests import joblist_house as h
from tests.run_house import Job
from tests.test_run_parts import Fake, house
from tests.test_run_parts import Job as Made

CEILING, LOST = qs.ASKED["ceiling"][1], qs.ASKED["inside_wall_lost"][1]


def a_question(kind, size, *places, choices=CEILING, storey="Ground floor"):
    return money.Asked(kind, f"about {kind}", (), tuple((None, Spot(p, storey, f"says {p}", choices, ((), ()), (), (), ())) for p in places), size, 1.0)


def test_the_other_big_and_medium_places_are_listed_each_with_an_id_of_its_own():
    now = a_question("ceiling", money.MEDIUM, "c1", "c2")
    left = [a_question("outside_wall_lost", money.BIG, "w1", "w2", choices=LOST), now, a_question("inside_wall_lost", money.MEDIUM, "i1", choices=LOST), a_question("no_name", money.SMALL, "n1")]
    got = also.asked(also.still_open(left, now), {"Ground floor": "k1", "First floor": "k2"})["also_open"]
    assert [(x["id"], x["place"], x["floors"], x["says"], x["stands_on"]) for x in got] == [
        (f"a{n}", p, ["Ground floor"], [f"says {p}"], {"Ground floor": "k1"}) for n, p in enumerate(("w1", "w2", "i1"), 1)]
    assert also.asked(also.still_open([now], now), {}) == {}


def test_a_person_must_say_yes_to_what_changes_a_thing_and_to_every_big_one():
    def yes(size, *does):
        return [also.needs_yes(a_question("x", size, "p"), qs.Choice("k", "words", d)) for d in does]
    assert yes(money.MEDIUM, qs.SETTLES, qs.KEPT) == [False, False] and yes(money.BIG, qs.SETTLES, qs.KEPT) == [True, True]
    assert all(yes(money.MEDIUM, *(d for d in qs.THEN if d not in (qs.SETTLES, qs.KEPT))))
    assert not also.needs_yes(a_question("x", money.BIG, "p"), qs.DONT_KNOW)


def test_the_file_of_a_drawn_house_has_them_all_and_no_picture_where_none_has_a_place(tmp_path):
    pytest.importorskip("pymupdf")
    job = Job(tmp_path, ("Ground floor", "First floor"))
    job.sheets()
    job.go()
    job.yes()
    job.go()
    (folder,) = job.open(3).values()
    q = json.loads((folder / "question.json").read_text())
    beside = q["also_open"]
    assert [x["id"] for x in beside] == [f"a{n}" for n in range(1, len(beside) + 1)] and len({x["place"] for x in beside}) == len(beside)
    assert not {x["place"] for x in beside} & set(q["places"]) and {x["size"] for x in beside} <= {"big", "medium"}
    assert {x["question"] for x in beside} == {"no_stair", "open_above"} and not list(folder.glob("also-*.png"))           # each of a whole floor


def test_each_floor_has_a_picture_with_its_places_named(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.joblist.held import Reading
    from bim.run import listing, work
    from bim.run.gates import Floor, Page
    from proto.w1451 import pictures
    from tests import run_house as rh
    names = ("Ground floor", "First floor")
    rh.sheet(tmp_path / "a.pdf", names[0], rh.ROOMS["Ground floor"], "D1")
    of = [listing.Storey(n, Reading(n, h.upper(), h.doors(), 50, "P")) for n in names]
    floors = {s.name: (Floor(s.name, Page("a.pdf", 1), tuple(rh.BOX), "P"), s.reading) for s in of}
    left = money.doubts(listing.works(of, {}), work.kept(()))
    (tmp_path / "also-7.png").write_bytes(b"of an earlier start")
    beside = also.still_open(left, next(x for x in left if x.question != "ceiling"))

    def draw(places):
        also.draw(places, names, lambda name, on, to: pictures.still_open(tmp_path, name, on, *floors[name], to), tmp_path)
        return {p.name: pymupdf.Pixmap(p).samples for p in tmp_path.glob("also-*.png")}
    all_ = draw(beside)
    assert sorted(all_) == ["also-1.png", "also-2.png"]
    one = next(b for b in beside if b.of.question == "ceiling" and "First" in b.place)
    assert sorted(alone := draw([one])) == ["also-2.png"] and alone["also-2.png"] != all_["also-2.png"]


# ---- an answer carried to more places --------------------------------------------------------------------------------------------------------

def the(n, choices):
    """The same one of its answers at every question, whichever they are."""
    keys = [c["key"] for c in choices if c["key"] != qs.UNKNOWN]
    return keys[n % len(keys)]


def question(stop):
    return json.loads((stop.folders[0] / "question.json").read_text())


def made(home, n, carry):
    """The made-up house with every question answered; `carry`: what an answer carries of those beside it."""
    home.mkdir()
    job, asked = Made(home, Fake(house())), []
    job.look()
    while isinstance(stop := job.go(), Stop):
        asked.append(q := question(stop))
        job.say(stop.folders[0], choice=the(n, q["choices"]), also=carry(q))
    return stop, asked


def everything(n):
    """All that can take it: the same answer as `the` gives where the place is asked itself, if it is among those that can be carried."""
    def carry(q):
        of = [(x, the(n, [{"key": c.key} for c in qs.ASKED[x["question"]][1]])) for x in q.get("also_open", ())]
        return [{"id": x["id"], "choice": key, "why": "the same is true there.", "person_said_yes": True} for x, key in of if key in {c["key"] for c in x["choices"]}]
    return carry


def test_an_answer_that_asks_how_many_m2_next_is_not_carried_and_the_place_is_asked_itself(tmp_path):
    job, folder, q = at_the_third_stop(tmp_path)
    x = next(x for x in q["also_open"] if x["question"] == "stair_in")
    assert [c["key"] for c in x["choices"]] == ["none", "unknown"]
    job.say(folder, choice=the(0, q["choices"]), also=[{"id": x["id"], "choice": "some", "why": "the same"}])
    with pytest.raises(Refused, match="'some' is no answer that can be carried"):
        job.go()
    job.say(folder, choice=the(0, q["choices"]))
    asked = question(job.go())
    assert asked["question"] == "stair_in" and "some" in [c["key"] for c in asked["choices"]] and asked["m2"]


@pytest.mark.parametrize("n", [0, 1, 2])
def test_answers_carried_give_the_draft_that_the_same_answers_give_one_by_one(tmp_path, monkeypatch, n):
    monkeypatch.setattr(money, "MOST", 99)                    # one by one the house asks more than it may
    (one, asked), (more, fewer) = made(tmp_path / "one", n, lambda q: []), made(tmp_path / "more", n, everything(n))
    was, now = ([(x.line.key, x.line.quantity, x.state, x.description) for x in d.draft.lines] for d in (one, more))
    assert was == now and len(fewer) < len(asked)
    from_another = [r.said for r in more.draft.replies if 'as you answered "' in r.said]
    assert from_another and all(x.endswith("?\" (Ground floor, First floor, Second floor): the same is true there") or "(First floor): the same" in x for x in from_another)
    assert {r.said.partition(", as you answered")[0] for r in more.draft.replies} == {r.said for r in one.draft.replies}
    for a, b in zip(one.draft.lines, more.draft.lines, strict=True):          # each line says it too, in place of the same words
        carried = {d.found for d in (b.line.own if b.line.what == TOTAL else b.line.doubts) if d.found.startswith('by your answer to "')}
        assert (a.line.how == b.line.how) is (not carried) and all(f"; {x}" in b.line.how for x in carried)
    assert any("by your answer to" in x.line.how for x in more.draft.lines)
    left = {x for x in more.notes if "answered through another" in x}
    assert len(left) == 1 and set(more.notes) - left == set(one.notes)


def test_no_open_place_is_lost_each_is_asked_or_stands_beside_it(tmp_path):
    job = Made(tmp_path, Fake(house()))
    job.look()
    q, had = question(job.go()), None
    while True:
        now = {*q["places"], *(x["place"] for x in q.get("also_open", ()))}
        assert had is None or now >= had                      # what was open beside the last one is open still, or is asked now
        had = {x["place"] for x in q.get("also_open", ())}
        job.say(job.go().folders[0], choice="unknown")
        if not isinstance(stop := job.go(), Stop):
            break
        q = question(stop)
    assert had == set()


def at_the_third_stop(tmp_path, **changed):
    job = Made(tmp_path, Fake(house(**changed)))
    job.look()
    stop = job.go()
    return job, stop.folders[0], question(stop)


@pytest.mark.parametrize(("change", "why"), [
    ({"id": "a99"}, "'a99' is not one of the open questions"), ({"id": 1}, "1 is not one of the open questions"), ({"choice": "perhaps"}, "'perhaps' is no answer that can be carried to a1; they are "),
    ({"choice": "unknown"}, "'unknown' is no answer that can be carried"), ({"why": " "}, "a1 does not say why"), ({"m2": 3}, "it may not hold 'm2'")])
def test_what_cannot_be_carried_is_refused_and_nothing_of_the_answer_is_kept(tmp_path, change, why):
    job, folder, q = at_the_third_stop(tmp_path)
    one = {"id": "a1", "choice": the(0, q["also_open"][0]["choices"]), "why": "the same", "person_said_yes": True}
    job.say(folder, choice=the(0, q["choices"]), also=[one | change])
    with pytest.raises(Refused, match="the third stop, also: ") as e:
        job.go()
    assert why in str(e.value)
    (folder / "answer.json").unlink()
    assert question(job.go()) == q


@pytest.mark.parametrize("also_", ["a1", {"a1": "flat"}, [["a1", "flat"]]])
def test_a_list_of_places_it_must_be(tmp_path, also_):
    job, folder, q = at_the_third_stop(tmp_path)
    job.say(folder, choice=the(0, q["choices"]), also=also_)
    with pytest.raises(Refused, match="it must be a list"):
        job.go()


def test_a_person_who_does_not_know_has_answered_no_other_place(tmp_path):
    job, folder, q = at_the_third_stop(tmp_path)
    job.say(folder, choice="unknown", also=everything(0)(q))
    with pytest.raises(Refused, match="\"I don't know\" answers no other place"):
        job.go()
    job.say(folder, places={p: "unknown" if n else the(0, q["choices"]) for n, p in enumerate(q["places"])}, also=everything(0)(q))
    assert not isinstance(job.go(), Stop)


def test_the_drawing_takes_away_old_pictures_and_no_passing_file(tmp_path):
    passing = tmp_path / "also-1.png 77 99.new.png"
    for p in (passing, tmp_path / "also-12.png", tmp_path / "picture.png"):
        p.write_bytes(b"x")
    also.draw([], ["Ground floor"], lambda *_: None, tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == {passing.name, "picture.png"}


def test_a_place_twice_and_one_that_changes_the_list_with_no_yes_are_refused(tmp_path):
    ground = h.ground()
    ground["walls"].update({i: {**w, "id": i} for i, w in h.ring(east=0.8).items()})           # is so thick a one a wall? "No" takes it out
    job, folder, q = at_the_third_stop(tmp_path, **{"Ground floor": (ground, h.doors())})
    of, key = next((x, c["key"]) for x in q["also_open"] for c in x["choices"] if c["needs_yes"])
    one = {"id": of["id"], "choice": key, "why": "the same"}
    for said, why in (([one], "the person must say yes to it first"), ([one | {"person_said_yes": "yes"}], "the person must say yes to it first"),
                      ([one | {"person_said_yes": True}] * 2, "has an answer already")):
        job.say(folder, choice=the(0, q["choices"]), also=said)
        with pytest.raises(Refused, match=why):
            job.go()


def test_a_place_taken_out_is_asked_again_and_so_is_all_that_came_from_an_answer_taken_back(tmp_path):
    job, folder, q = at_the_third_stop(tmp_path)
    all_ = everything(0)(q)
    job.say(folder, choice=the(0, q["choices"]), also=all_)
    assert not isinstance(job.go(), Stop)
    job.say(folder, choice=the(0, q["choices"]), also=all_[1:])
    assert question(job.go())["places"] == [q["also_open"][0]["place"]]
    (folder / "answer.json").unlink()
    assert question(job.go()) == q


def test_a_place_answered_by_itself_and_through_another_is_refused(tmp_path):
    """The first answer is changed after the second was given: nobody knows which of the two stands."""
    job, folder, q = at_the_third_stop(tmp_path)
    job.say(folder, choice=the(0, q["choices"]))
    then = job.go().folders[0]
    job.say(then, choice=the(0, question_of(then)["choices"]))
    same = next(x for x in q["also_open"] if x["place"] in question_of(then)["places"])
    job.say(folder, choice=the(0, q["choices"]), also=[{"id": same["id"], "choice": the(1, same["choices"]), "why": "the same", "person_said_yes": True}])
    with pytest.raises(Refused, match="another answer carries to the same place"):
        job.go()


def question_of(folder):
    return json.loads((folder / "question.json").read_text())


def test_an_answer_that_holds_no_more_carries_nothing(tmp_path):
    """Its floor was read again: what it carried to the other floors is asked again with it."""
    job, folder, q = at_the_third_stop(tmp_path)
    q["stands_on"] = dict.fromkeys(q["stands_on"], "another reading")
    (folder / "question.json").write_text(json.dumps(q))
    job.say(folder, choice=the(0, q["choices"]), also=everything(0)(q))
    got = question(job.go())
    assert got["places"] == q["places"] and {x["place"] for x in got["also_open"]} == {x["place"] for x in q["also_open"]}


def test_a_line_keeps_the_words_of_another_doubt_that_was_answered_in_the_same_words():
    """Two doubts on one line, both "yes, flat": one by the person, one carried."""
    from types import SimpleNamespace

    from bim.bimmodel import Basis
    from bim.joblist.doubts import Doubt, told
    from bim.joblist.lines import CEILING as ITEM
    from bim.joblist.lines import Line
    mine, other, apart = (told(Doubt("ceiling", "G", f"about {p}", place=p), words, True) for p, words in (("p1", "Yes, flat"), ("p2", "Yes, flat"), ("p3", "Yes, flat, but low")))
    line = Line("G", ITEM, "Hall", 5.0, "m2", Basis.SCALED, (), (), "scaled; you said: yes, flat; you said: yes, flat, but low", doubts=(mine, other, apart))
    w = SimpleNamespace(both=(SimpleNamespace(doubts=[mine, other, apart]),), lines=[line])
    x = also.Carried({"place": "p2"}, "flat", "one ceiling", '"Is it flat?" (G)')
    assert also.told([w], [x]) == ["1 place was answered through another: see 'Your answers'."]
    new = 'by your answer to "Is it flat?" (G), as one ceiling: you said: yes, flat'
    assert w.lines[0].how == f"scaled; you said: yes, flat; you said: yes, flat, but low; {new}"
    w.lines, w.both[0].doubts[:] = [Line("G", ITEM, "Hall", 5.0, "m2", Basis.SCALED, (), (), line.how, doubts=(other, apart))], [other, apart]
    also.told([w], [x])
    assert w.lines[0].how == f"scaled; {new}; you said: yes, flat, but low" and w.lines[0].doubts[0] == w.both[0].doubts[0] != other


def test_a_place_answered_in_an_earlier_file_is_refused(tmp_path):
    _, _, q = at_the_third_stop(tmp_path)
    one, = [x for x in everything(0)(q) if x["id"] == "a1"]
    place, said = q["also_open"][0]["place"], dict.fromkeys(q["places"], the(0, q["choices"]))
    assert [x.place for x in also.taken([one], q, said, {"another": "flat"})] == [place]
    with pytest.raises(Refused, match="a1 has an answer already"):
        also.taken([one], q, said, {place: "flat"})


@pytest.mark.parametrize(("follows", "refused"), [("the same", False), ("another", True)])
def test_a_place_that_the_question_itself_settles_is_not_taken_twice(tmp_path, monkeypatch, follows, refused):
    """The same fact in other words: the code gives that place the answer of the question itself (`money.follow`)."""
    job, folder, q = at_the_third_stop(tmp_path)
    one, *_ = everything(0)(q)
    of = next(x for x in q["also_open"] if x["id"] == one["id"])
    other = next(c["key"] for c in of["choices"] if c["key"] != one["choice"])
    monkeypatch.setattr(money, "follow", lambda works, said: [{of["place"]: other if refused else one["choice"]} if of["place"] not in said else {} for _ in works])
    job.say(folder, choice=the(0, q["choices"]), also=[one])
    if refused:
        with pytest.raises(Refused, match="is the same fact as the question itself, and has another answer there"):
            job.go()
    else:
        stop = job.go()
        assert of["place"] not in question(stop)["places"] and of["place"] not in {x["place"] for x in question(stop)["also_open"]}

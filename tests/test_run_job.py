"""What the job is, said first of all (W1.479; design: architecture/design/run.md, "What the job is"). Every sentence here is made up."""
from __future__ import annotations

import json
from dataclasses import replace
from itertools import chain, combinations
from pathlib import Path

import pytest

from bim.run import gates, money, papers
from bim.run import job as jb
from bim.run.gates import Page, Refused
from bim.run.job import ALTERED, BUILT, CLEAR, DOWN, FACTS, HOUSE, LARGER, NO, OTHER_SCHEME, OUTLINE, PART, STAYS, UNSURE, Found, Said
from bim.run.papers import Line, Offer, Seen, Text
from bim.run.run import Done, Stop
from tests import test_run_parts as parts
from tests.run_house import TIMES, paper
from tests.run_house import Job as Drawn

LETTER, PLAN, OLD_PLAN = Page("letter.pdf", 1), Page("plans.pdf", 1), Page("plans.pdf", 2)
WHEN = "2026-03-02T09:01:00+00:00"


# ---- from facts to a kind ----------------------------------------------------------------------------------------------------------------------

def test_only_these_facts_together_make_a_kind():
    every = [frozenset(x) for x in chain.from_iterable(combinations(FACTS, n) for n in range(len(FACTS) + 1))]
    of = {x: k for x in every if (k := jb.kind_of(x))}
    stays = [frozenset(x) for x in ((), (PART,), (STAYS,), (PART, STAYS))]
    assert of == {frozenset((BUILT, CLEAR)): "new", frozenset((BUILT, DOWN)): "in place of old", frozenset((BUILT, DOWN, PART)): "in place of old", frozenset((BUILT, STAYS)): "beside one that stays", frozenset((BUILT, STAYS, PART)): "beside one that stays",
                  **{x | {LARGER}: "extension" for x in stays}, **{x | {ALTERED}: "refurbishment" for x in stays}, **{x | {LARGER, ALTERED}: "mix" for x in stays}}
    assert set(of.values()) == set(jb.KINDS) - {jb.SOME_NEW}


def offered(papers_: dict[str, list], drawn: dict[str, dict] | None = None) -> tuple[Offer, dict]:
    """Lines with what a look says of each."""
    lines = [Line(f"S{n}", w, ((LETTER, ((0, 0, 1, 1),)),)) for n, w in enumerate(papers_, 1)] + [Line(f"D{n}", w, ((OLD_PLAN, ()),)) for n, w in enumerate(drawn or {}, 1)]
    look = {"S": {f"S{n}": f for n, f in enumerate(papers_.values(), 1) if f}, "D": {f"D{n}": {"facts": [], "old": NO, **x} for n, x in enumerate((drawn or {}).values(), 1)}}
    return Offer(tuple(lines)), look


REPLACES = {"A new house will go up.": [BUILT], "The bungalow comes down first.": [DOWN]}


def test_the_sentences_that_say_it_are_shown_as_they_stand_and_no_other():
    o, look = offered({"We write for our client.": [], **REPLACES, "A house will be built here.": [BUILT]})
    got = jb.found(o, [look, look])
    assert (got.kind, [s.words for s in got.because], {s.page for s in got.because}) == ("in place of old", list(REPLACES), {LETTER})
    o, look = offered({**REPLACES, "One new house takes the place of the bungalow.": [BUILT, DOWN]})
    assert [s.words for s in jb.found(o, [look, look]).because] == ["The bungalow comes down first.", "One new house takes the place of the bungalow."]        # what is pulled down in plain words too
    o, look = offered({"A new house will go up.": [BUILT], "One new house takes the place of the bungalow.": [BUILT, DOWN]})
    assert [s.words for s in jb.found(o, [look, look]).because] == ["One new house takes the place of the bungalow."]           # else one that says it all is enough


def test_a_part_that_is_pulled_down_is_said_and_said_to_be_left_out():
    o, look = offered({"The house gets a larger kitchen.": [LARGER], "The lean-to is taken away.": [PART]})
    got = jb.found(o, [look, look])
    assert got.kind == "extension" and "By the papers a part or an outbuilding is pulled down, and that work is not in the draft." in jb.text(got) and "“The lean-to is taken away”" in jb.text(got)


@pytest.mark.parametrize(("said", "why"), [
    ({}, "No paper that we could read says what the job is."),
    ({"We write for our client.": []}, "No paper that we could read"),
    ({"The bungalow comes down.": [DOWN]}, "only a part of it"),
    ({"The land is empty.": [CLEAR], "The bungalow comes down first.": [DOWN]}, "do not go together"),
    ({**REPLACES, "The house gets a larger kitchen.": [LARGER]}, "do not go together"),
])
def test_papers_that_say_nothing_or_a_part_or_two_things_are_asked_and_no_kind_is_offered(said, why):
    o, look = offered(said)
    got = jb.found(o, [look, look] if said else [])
    words = jb.text(got)
    assert got.kind is None and why in got.why and jb.says(got) == ("put right",) and words.startswith("What is the job?") and "Is that the job?" not in words
    assert all(k.words in words for k in jb.KINDS.values()) and jb.SOME_NEW in jb.HOW
    assert [s.words for s in got.because] == [w for w, f in said.items() if f]                                                      # what was found is shown


@pytest.mark.parametrize(("said", "drawn", "maybe"), [
    ({"A new house will go up.": [BUILT]}, {}, ()),                                                                               # nobody says what stands there now
    ({"A new house will go up.": [BUILT], "The shed comes down.": [PART]}, {}, ()),
    ({"A new house will go up.": [BUILT], "The land is empty.": [CLEAR]}, {"Existing plan": {"old": UNSURE}}, (OLD_PLAN,)),
    ({"A new house will go up.": [BUILT], "The land is empty.": [CLEAR]}, {"House to be pulled down": {"facts": [DOWN]}}, ()),
])
def test_a_new_house_is_offered_as_one_where_nothing_says_which_and_the_draft_says_what_is_not_known(said, drawn, maybe):
    """W1.503: the three kinds of new house give the same numbers, so nobody is asked which."""
    o, look = offered(said, drawn)
    got = jb.found(o, [look, look])
    words = jb.text(got)
    assert (got.kind, got.maybe_old, jb.says(got)) == ("new house", maybe, ("yes", "put right"))
    assert words.startswith("The job is a new house. Not known: whether an old house stands on the plot") and "Is that the job?" in words
    job = jb.confirmed(got, gates.WhatJob("", None, WHEN))
    top = jb.notes(job, got, {})
    assert job.is_all_new and "Not known: whether an old house stands on the plot" in top[0] and "cleared" not in top[1]


@pytest.mark.parametrize(("more", "other", "says"), [
    ({"The land is empty.": [CLEAR]}, [], "that the plot is clear"), ({"The land is empty.": [CLEAR]}, [CLEAR], "that the plot is clear"),
    ({"The bungalow is kept.": [STAYS]}, [STAYS], "that the old house stays")])
def test_a_new_house_whose_old_one_is_pulled_down_is_never_said_not_to_be_known_to_stand_there(more, other, says):
    """One look alone, or both, read something that does not go with it: the question and the draft say that, and do not fight themselves."""
    o, look = offered({**REPLACES, **more})
    got = jb.found(o, [look, {**look, "S": {**look["S"], "S3": other}}])
    top = jb.notes(jb.confirmed(got, gates.WhatJob("", None, WHEN)), got, {})
    assert got.kind == "new house" and "No number" not in jb.text(replace(got, why=""))                # saved by an earlier form of this code
    for words in (jb.text(got), " ".join(top)):
        assert "whether an old house stands" not in words and f"The papers say that the old house is pulled down, and something else we read says {says}. No number here changes with it." in words
        assert "By the papers the old house is pulled down, and that work is not in the draft." in words
    o, look = offered(REPLACES)                               # nothing we read fights, and a person says "a new house" all the same
    got = jb.found(o, [look, look])
    top = " ".join(jb.notes(jb.confirmed(got, gates.WhatJob("new house", None, WHEN)), got, {}))
    assert "something else we read" not in top and "Not known" not in top and jb.read(json.loads(json.dumps(jb.saved(got)))).why == ""


@pytest.mark.parametrize("more", [{"The house gets a larger kitchen.": [LARGER]}, {"Its rooms are done up.": [ALTERED]}])
def test_a_new_house_is_never_offered_where_any_look_or_drawing_says_that_a_house_is_made_larger_or_altered(more):
    o, look = offered({"A new house will go up.": [BUILT], **more})
    one = {**look, "S": {"S1": [BUILT]}}
    for looks in ([look, look], [look, one], [one, look]):
        assert jb.found(o, looks).kind is None
    o, look = offered({"A new house will go up.": [BUILT]}, {w: {"facts": f} for w, f in more.items()})
    assert jb.found(o, [look, look]).kind is None


def test_a_sentence_about_another_scheme_on_the_land_counts_for_nothing():
    """W1.503, P-024: one made a new house "a mix"."""
    clear = {"A new house will go up.": [BUILT], "The land is empty.": [CLEAR]}
    for facts in ([OTHER_SCHEME], [OTHER_SCHEME, LARGER, ALTERED], [DOWN, OTHER_SCHEME]):
        o, look = offered({**clear, "In 2019 the barn was to be made larger and done up.": facts})
        got = jb.found(o, [look, look])
        assert got.kind == "new" and got.down == () and [x.words for x in got.because] == list(clear)
    o, look = offered({**clear, "In 2019 the barn was to be made larger and done up.": [LARGER]})
    other = {**look, "S": {**look["S"], "S3": [OTHER_SCHEME]}}
    assert jb.found(o, [look, other]).kind is None                              # only one look says it is of another scheme: asked
    o, look = offered({"A new house was permitted here in 2019.": [OTHER_SCHEME, BUILT]})
    assert jb.found(o, [look, look]).kind is None


def test_a_long_sentence_is_shown_short_cut_at_its_own_ends():
    long = "By the letter of the first of May" + ", with the notes on the trees and the lane" * 9 + ", the old bungalow is pulled down, and a new house is built" + "; the hedge is kept" * 20 + "."
    assert len(long.split()) > 100 and jb.short("The bungalow comes down.") == "The bungalow comes down"
    got = jb.short(long)
    assert got.startswith("... the old bungalow is pulled down, and a new house is built; the hedge is kept") and got.endswith("the hedge is kept ...") and len(got.split()) <= jb.MOST_WORDS + 2
    for says in ("bungalow", "pulled down"):
        no_ends = " ".join(["word"] * 200 + [says] + ["word"] * 200)
        assert says in jb.short(no_ends) and len(jb.short(no_ends).split()) == jb.MOST_WORDS + 2


def test_a_sentence_the_two_looks_differ_on_raises_the_question_where_it_would_change_the_kind():
    o, look = offered({**REPLACES, "The bungalow could be made larger.": []})
    other = {**look, "S": {**look["S"], "S3": [LARGER]}}
    for looks in ([look, other], [other, look]):
        got = jb.found(o, looks)
        assert got.kind is None and "not sure how to read it" in got.why and "The bungalow could be made larger." in [s.words for s in got.because]
    other = {**look, "S": {**look["S"], "S3": [DOWN]}}
    assert jb.found(o, [look, other]).kind == "in place of old"                                                                     # it would change nothing
    none = {"S": {}, "D": {}}
    assert "No paper says it for sure" in jb.found(o, [look, none]).why


def test_a_drawing_may_raise_the_question_and_never_answers_it():
    everything = {"Existing house to be pulled down, new house in its place": {"facts": [BUILT, DOWN], "old": HOUSE}}
    o, look = offered({}, everything)
    got = jb.found(o, [look, look])
    assert got.kind is None and "No paper says it for sure" in got.why and got.old == (OLD_PLAN,)
    o, look = offered({"A new house will go up.": [BUILT]}, everything)                                                            # nor the part that the papers leave out
    assert jb.found(o, [look, look]).kind == "new house"
    o, look = offered(REPLACES, {"Proposed extension": {"facts": [LARGER]}})
    assert jb.found(o, [look, look]).why == "A drawing says something else than the papers."
    clear = {"A new house will go up.": [BUILT], "The land is empty.": [CLEAR]}
    for old in (HOUSE, OUTLINE, UNSURE):                      # the plot may not be clear: a new house, and which is not known
        o, look = offered(clear, {"Existing plan": {"old": old}})
        assert jb.found(o, [look, look]).kind == "new house"
    o, look = offered(clear, {"Existing ground level": {}})
    assert jb.found(o, [look, look]).kind == "new"


@pytest.mark.parametrize(("kind", "old", "cleared"), [("new", "an old house", True), ("in place of old", "the old house", True), ("beside one that stays", "the house that stays", False), ("new house", "an old house", False), ("extension", "the house as it stands today", False),
                                                      ("refurbishment", "the house as it stands today", False), ("mix", "the house as it stands today", False), (None, "the old house", None)])
def test_each_kind_says_the_right_thing_of_the_old_house_of_the_site_and_of_what_is_pulled_down(kind, old, cleared):
    assert jb.as_it_was(kind) == old and f"shows {old}" in jb.text(Found(kind)) and f"By its title this page shows {old}, only to compare" in jb.text(Found(kind, old=(PLAN,)))
    said = jb.left_out(kind)
    assert ("Not in the draft: demolition. The site is taken as cleared." in said) is (cleared is True) and ("cleared" in said) is (cleared is not False) and said.startswith("Not in the draft: demolition")
    assert ("The house that stays is not measured." in said) is (kind == "beside one that stays")
    for of, words in (((PART,), "a part or an outbuilding is"), ((DOWN,), "the old house is"), ((DOWN, PART), "the old house and a part or an outbuilding are")):
        job = jb.Job(kind, (), (), jb.BY_PERSON, WHEN) if kind else None                        # also where a person chose another kind than the papers say
        assert f"By the papers {words} pulled down, and that work is not in the draft." in " ".join(jb.notes(job, Found(None, down=of), {}))


@pytest.mark.parametrize("kind", jb.KINDS)
def test_the_draft_says_how_far_its_kind_of_job_was_tried(kind, monkeypatch):
    def top():
        return jb.notes(jb.Job(kind, (Said(LETTER),), (), jb.BY_PAPERS, WHEN), Found(kind), {})[0]
    care = "No estimator has checked one yet. Look at it with more care."
    of = None if kind == "new house" else "New houses" if jb.KINDS[kind].is_all_new else "Work on an old building"
    papers = "tried on drawn papers only: please check"
    assert (papers in top()) is (kind == "new house")         # no real run was ever called that
    names = {"New houses": "NEW_HOUSES", "Work on an old building": "OLD_BUILDINGS"}
    assert "by the papers, confirmed" in top() and ("No estimator" in top()) is bool(of)
    for name in names.values():
        monkeypatch.setattr(jb, name, (7, 3))                 # one line of the code each, filled from the scorer's record
    assert (f"{of}: we have run this on 7 real jobs. On 3 of them, at least some amounts were checked against our own measure. {care}" in top()) is bool(of)
    for name in names.values():
        monkeypatch.setattr(jb, name, (7, 7))
    assert ("real jobs. On each, at least some amounts" in top()) is bool(of)
    for none in ((None, None), (0, 0), (5, 0)):               # no count behind it: no claim of real jobs
        for name in names.values():
            monkeypatch.setattr(jb, name, none)
        assert "real jobs" not in top() and "No estimator" not in top() and (papers in top()) is (bool(of) or kind == "new house")


def test_papers_that_leave_the_kind_open_still_say_what_is_pulled_down():
    o, look = offered({"A new house will go up.": [BUILT], "The shed comes down.": [PART]})
    got = jb.found(o, [look, look])
    assert got.kind == "new house" and got.down == (PART,)


def test_a_sheet_with_the_old_and_the_new_on_it_is_not_said_to_be_left_unmeasured():
    o, look = offered(REPLACES, {"Existing and proposed floor plans": {"old": HOUSE}})
    got = jb.found(replace(o, titled_new=frozenset([OLD_PLAN]), new_floor=frozenset([OLD_PLAN])), [look, look])
    assert (got.old, got.both) == ((), (OLD_PLAN,)) and "shows both the old house and the new work: plans.pdf, page 2. We measure only the plan that you box: see that it is the new one." in jb.text(got) and "do not measure" not in jb.text(got)
    job = jb.confirmed(got, gates.WhatJob("", None, WHEN))
    assert not jb.stands_on_old(job, {"Ground floor": OLD_PLAN}) and any(x.startswith("CHECK: plans.pdf, page 2 shows both") and x.endswith("It was used as the plan of Ground floor: see that what was read there is the new work.") for x in jb.notes(job, got, {"Ground floor": OLD_PLAN}))


@pytest.mark.parametrize(("words", "is_new"), [
    ("Proposed floor plan", True), ("Proposed ground floor plan 1:50", True), ("Existing and proposed elevations", True), ("Proposed & existing site plan", True), ("PROPOSED REAR ELEVATION", True), ("Notes\nProposed first floor plan", True),
    ("Proposed rear extension, Existing floor plan", False), ("Proposed new house\nExisting floor plan", False), ("See the proposed floor plan", False), ("Refer to proposed plans", False), ("Existing floor plan", False),
    ("Proposed floor plans on sheet 2", False), ("Proposed elevations: see drawing 05", False), ("For the walls look at the\nproposed floor plans.", False), ("For the walls look at the\nproposed floor plan", False),
    ("Proposed first floor plan, Scale 1:50 @ A3", True), ("Proposed section A-A", True), ("Proposed plans are to be read with the notes on the first sheet of all", False)])
def test_only_a_title_of_its_own_says_that_a_new_plan_is_on_the_sheet_too(words, is_new):
    """Not sure: the sheet stays an old one, and a floor on it stops the run."""
    assert bool(papers.offer([page("a.pdf", 1, "Existing floor plan", words, drawing=True)]).titled_new) is is_new


def test_a_question_saved_before_the_sixth_kind_can_still_be_read():
    old = {"kind": "in place of old", "because": [{"page": {"file": "letter.pdf", "page": 1}, "words": "The bungalow comes down.", "box": [1, 2, 3, 4]}], "old": [], "maybe_old": [], "outline": [], "why": "", "unread": 0, "blank": 0, "part_down": True}
    assert jb.read(old) == Found("in place of old", (Said(LETTER, ((1, 2, 3, 4),)),), down=(PART,))


@pytest.mark.parametrize(("title", "stops"), [("Proposed floor plan", False), ("Proposed ground floor plan", False), ("Existing and proposed first floor plans", False), ("Proposed loft layout", False),
                                              ("Proposed site plan", True), ("Proposed elevations", True), ("Proposed section", True), ("Proposed roof plan", True), ("Proposed plans", True), ("Proposed block plan", True)])
def test_only_the_title_of_a_new_floor_plan_lets_a_floor_be_read_off_a_sheet_that_shows_the_old_house(title, stops):
    offered_ = papers.offer([page("plans.pdf", 2, "Existing floor plan", title, drawing=True), page("letter.pdf", 1, *REPLACES)])
    look = {"S": {"S1": [BUILT], "S2": [DOWN]}, "D": {x.id: {"facts": [], "old": HOUSE} for x in offered_.lines if x.is_drawn}}
    got = jb.found(offered_, [look, look])
    job = jb.confirmed(got, gates.WhatJob("", None, WHEN))
    assert (got.kind, got.both) == ("in place of old", (OLD_PLAN,)) and bool(jb.stands_on_old(job, {"Ground floor": OLD_PLAN})) is stops
    assert not jb.stands_on_old(jb.confirmed(got, gates.WhatJob("in place of old", (), WHEN)), {"Ground floor": OLD_PLAN})          # a person may stay with it


def test_a_drawing_has_a_new_plan_on_it_by_a_title_and_not_by_the_name_of_the_job():
    got = papers.offer([page("a.pdf", 1, "Existing floor plan", "Proposed floor plan", drawing=True), page("b.pdf", 1, "Existing floor plan", "Proposed new house at Rook Field", drawing=True),
                        page("c.pdf", 1, "Existing and proposed elevations", drawing=True), page("d.pdf", 1, "Proposed floor plan of a house")])
    assert got.titled_new == {Page("a.pdf", 1), Page("c.pdf", 1)}


def test_a_new_plan_with_the_old_outline_on_it_is_not_said_to_be_an_old_plan():
    o, look = offered(REPLACES, {"Outline of the bungalow to be pulled down": {"old": OUTLINE}})
    got = jb.found(o, [look, look])
    assert (got.kind, got.old, got.maybe_old, got.outline) == ("in place of old", (), (), (OLD_PLAN,))
    assert "This drawing has the outline of the old house on it, only to compare: plans.pdf, page 2. That outline is no part of the work." in jb.text(got) and "not measure" not in jb.text(got)
    job = jb.confirmed(got, gates.WhatJob("", None, WHEN))
    check, = (x for x in jb.notes(job, got, {"Ground floor": OLD_PLAN, "First floor": PLAN}) if x.startswith("CHECK"))
    named = jb.confirmed(got, gates.WhatJob("in place of old", (LETTER,), WHEN))
    assert (named.old, named.outline) == ((LETTER,), (OLD_PLAN,)) and jb.confirmed(got, gates.WhatJob("in place of old", (OLD_PLAN,), WHEN)).outline == ()          # a person names the old plans; the outline still warns
    assert check.startswith("CHECK: plans.pdf, page 2 has the outline of the old house on it, only to compare. The sheet itself was used, as the plan of Ground floor: see that none of its lines was taken for a wall.")


@pytest.mark.parametrize(("looks", "stops"), [((UNSURE, UNSURE), True), ((HOUSE, NO), True), ((NO, NO), False), (None, False)])
def test_a_note_on_an_existing_wall_stops_a_new_plan_only_where_a_look_doubts_the_page(looks, stops):
    """W1.503: with no answer of the AI nobody has judged the page. A "Ground floor" with "Existing wall retained" on it is the new plan of many a job; told by a CHECK, it stops nothing."""
    o, look = offered({}, {"Existing wall retained": {}})
    got = jb.found(o, [{**look, "D": {"D1": {"facts": [], "old": x}}} for x in looks]) if looks else jb.no_answer(o)
    job = jb.confirmed(got, gates.WhatJob("mix", None, WHEN))
    assert bool(jb.stands_on_old(job, {"Ground floor": OLD_PLAN})) is stops and (got.maybe_old == (OLD_PLAN,)) is (looks != (NO, NO))
    assert any(x.startswith("CHECK: plans.pdf, page 2 may show") for x in jb.notes(job, got, {"Ground floor": OLD_PLAN})) is (looks != (NO, NO))
    assert not jb.stands_on_old(jb.confirmed(got, gates.WhatJob("mix", (), WHEN)), {"Ground floor": OLD_PLAN})          # a person stays with it


def test_a_page_shows_the_old_house_for_sure_only_where_both_looks_say_so():
    o, look = offered(REPLACES, {"Existing plan": {"old": HOUSE}})
    other = {**look, "D": {"D1": {"facts": [], "old": NO}}}
    sure, differ = jb.found(o, [look, look]), jb.found(o, [look, other])
    assert (sure.old, sure.maybe_old, differ.old, differ.maybe_old) == ((OLD_PLAN,), (), (), (OLD_PLAN,))
    assert "By its title this page shows the old house, only to compare: plans.pdf, page 2. We measure the new house. We do not measure the old one." in jb.text(sure) and "may show the old house: plans.pdf, page 2" in jb.text(differ)


@pytest.mark.parametrize(("change", "why"), [
    ({"S": {"S9": [BUILT]}}, "ids unknown: S9"), ({"S": {"D1": [BUILT]}}, "ids unknown: D1"), ({"S": {"S1": ["it is a new house"]}}, "not on the list: it is a new house"),
    ({"S": {"S1": BUILT}}, "not in a list: S1"), ({"D": {"D1": {"facts": DOWN, "old": NO}}}, "not in a list: D1"), ({"D": {}}, "ids missing: D1"), ({"D": {"D1": {"facts": [], "old": "yes"}}}, "words for old that are not on the list: yes"),
])
def test_a_look_that_says_anything_but_ids_and_words_of_the_list_is_refused(change, why):
    o, look = offered(REPLACES, {"Existing plan": {"old": HOUSE}})
    assert jb.refused(look, o.lines) is None and why in jb.refused({**look, **change}, o.lines)


def test_the_prompt_has_every_word_the_answer_may_hold():
    words = (Path(__file__).resolve().parents[1] / "bim" / "run" / "prompts" / "what_is_the_job.v3.md").read_text()
    assert "NOT a new outbuilding" in words                     # tried with the AI: a new garden office beside a house that stays was offered as a new house
    assert all(f'"{w}"' in words for w in (*FACTS, *jb.OLD))


# ---- which words the AI is given ---------------------------------------------------------------------------------------------------------------

def page(file, n, *words, drawing=False):
    return Seen(Page(file, n), tuple(Text(" ".join(w.split()), tuple((k, (10 * n, 10 * k, 10 * n + 9, 10 * k + 9)) for k, line in enumerate(w.split("\n")) for n, _ in enumerate(line.split()))) for w in words), drawing)


def test_a_paper_that_speaks_of_the_job_is_given_whole_and_a_drawing_only_its_words_on_it():
    got = papers.offer([page("a.pdf", 1, "To the council.\nThe bungalow at No. 3 comes\ndown. A new house goes up!"), page("a.pdf", 2, "Bin day is Monday."), page("b.pdf", 1, "Existing floor plan", "Kitchen", drawing=True),
                        page("c.pdf", 4, "Existing floor plan", drawing=True), page("Existing_elevations.pdf", 1, drawing=True)])
    assert [(x.id, x.words) for x in got.lines] == [("S1", "To the council."), ("S2", "The bungalow at No. 3 comes down."), ("S3", "A new house goes up!"), ("D1", "Existing floor plan"), ("D2", "(its file is called) Existing elevations")]
    assert [p for p, _ in got.lines[3].at] == [Page("b.pdf", 1), Page("c.pdf", 4)] and (got.unread, got.blank) == (0, 1)
    assert [x.at[0][1] for x in got.lines[:3]] == [((0, 0, 29, 9),), ((0, 10, 59, 19), (0, 20, 9, 29)), ((10, 20, 59, 29),)]             # a box for each line, round its own words alone
    assert papers.listed(got.lines).splitlines() == ["== PAPER: a.pdf, page 1", *(f"{x.id} {x.words}" for x in got.lines[:3]), "", "== WORDS ON THE DRAWINGS", *(f"{x.id} {x.words}" for x in got.lines[3:])]


def test_papers_too_long_for_one_look_give_the_front_of_each_file_and_say_how_much_is_left(monkeypatch):
    monkeypatch.setattr(papers, "MOST_LETTERS", 60)
    got = papers.offer([page(f, n, f"The house, part {n} of {f}.") for f in ("a.pdf", "b.pdf") for n in (1, 2, 3)])
    assert [x.at[0][0] for x in got.lines] == [Page("a.pdf", 1), Page("b.pdf", 1)] and got.unread == 4
    assert "4 more pages may speak of it, and we did not read them" in jb.text(jb.found(got, [{"S": {}, "D": {}}] * 2))


# ---- the question, its answer and the draft ----------------------------------------------------------------------------------------------------

FOUND = Found("in place of old", (Said(LETTER, ((1.0, 2.0, 3.0, 4.0),), "The bungalow comes down and a house goes up."),), old=(Page("Site.pdf", 1),))


class Steps(parts.Fake):
    def __init__(self, seems=FOUND):
        super().__init__({parts.G: parts.house()[parts.G]})
        self.seems, self.looked = seems, 0

    def what_job(self, at):
        self.looked += 1
        return self.seems


class Job(parts.Job):
    """The job of `test_run_parts.py`, but nobody has said yet what it is."""

    def __init__(self, home, steps=None):
        super().__init__(home, steps or Steps())
        self.at = home / "job" / "all"
        (self.at / "answer.json").unlink()

    @property
    def asked(self):
        return json.loads((self.at / "question.json").read_text())

    def end(self, **more):
        while isinstance(got := self.go(**more), Stop):
            self.say(got.folders[0], **({"says": "yes"} if got.gate == 2 else {"choice": "unknown"}))
        return got


def test_it_is_asked_before_any_floor_and_nothing_goes_on_before_the_answer(tmp_path):
    job = Job(tmp_path)
    got = job.go()
    assert (got.gate, got.folders) == (1, (job.at,)) and not (tmp_path / "gate1" / "question.json").exists() and job.steps.log == []
    assert got.shown == ("The job is a new house in place of an old one. The old house on the plot is pulled down first. The papers say so: “The bungalow comes down and a house goes up” (letter.pdf, page 1). "
                                 "By its title this page shows the old house, only to compare: Site.pdf, page 1. We measure the new house. We do not measure the old one. Not in the draft: demolition. The site is taken as cleared. "
                         "Is that the job? Yes is to the kind of job. The pages are named by their titles, and a title can be wrong: say so if one is.\nIts picture: drawn")
    assert "bungalow" not in job.asked["text"] and "The papers say so: letter.pdf, page 1." in job.asked["text"] and "picture" not in job.asked
    assert job.go().folders == (job.at,)
    job.say(job.at, says="yes")
    assert job.go().gate == 2


def test_a_yes_stands_first_on_the_first_sheet_with_its_source_and_the_papers_are_not_read_again(tmp_path):
    job = Job(tmp_path)
    job.go()
    job.say(job.at, says="yes")
    n, job.steps.seems = job.steps.looked, Found("extension")
    got = job.end()
    assert isinstance(got, Done) and job.steps.looked == n                      # what was shown is what was answered
    assert got.notes[:3] == (f"The job: a new house in place of an old one, by the papers, confirmed ({WHEN[:16]}+00:00). The papers: letter.pdf, page 1."
                             f"{jb._tried(jb.KINDS['in place of old'])}",
                             "Not in the draft: demolition. The site is taken as cleared.", "Pages that by their titles show the old house, only to compare, not measured: Site.pdf, page 1.")
    rows = json.loads((tmp_path / "clock.json").read_text())["answers"]
    assert [x["gate"] for x in rows if x["at"] == "job/all"] == ["gate 1, sheets and scope"]


def test_what_a_person_puts_right_is_by_their_answer_and_changes_when_they_change_it(tmp_path):
    job = Job(tmp_path)
    job.go()
    job.say(job.at, says="put right", kind="extension", old=[{"file": "Site.pdf", "page": 1}])
    got = job.end()
    assert got.notes[0].startswith("The job: an extension to a house that stays, by your answer (") and "bungalow" not in "".join(got.notes)
    assert "Pages that by your answer show the house as it stands today, only to compare, not measured: Site.pdf, page 1." in got.notes
    read = list(job.steps.log)
    job.say(job.at, says="put right", kind="in place of old", old=[])             # the kind the papers gave: it still stands on them
    got = job.end()
    assert "by the papers, confirmed" in got.notes[0] and not any("Pages that" in x or "CHECK" in x for x in got.notes) and job.steps.log == read


def test_a_floor_on_a_page_that_shows_the_old_house_stops_at_the_sheets_question_and_nothing_is_read(tmp_path):
    job = Job(tmp_path, Steps(Found("in place of old", FOUND.because, old=(Page(f"{parts.G}.pdf", 1),))))
    job.go()
    job.say(job.at, says="yes")
    got = job.go(no_answer=True)
    assert isinstance(got, Stop) and (got.gate, got.folders) == (1, (tmp_path / "gate1",)) and job.steps.log == []
    assert got.shown.startswith(f"{parts.G}.pdf, page 1 shows the old house, as was confirmed when the job was asked about. Which page is the new {parts.G}?") and "put the job right" in got.shown
    job.say(job.at, says="put right", kind="in place of old", old=[])            # the title was wrong, and a person says so
    assert job.go().gate == 2


def test_a_floor_on_a_page_that_may_show_the_old_house_with_no_title_of_a_new_plan_stops_too(tmp_path):
    here = (Page(f"{parts.G}.pdf", 1),)
    job = Job(tmp_path, Steps(Found("new house", FOUND.because, maybe_old=here, no_new_floor=here)))
    job.go()
    job.say(job.at, says="yes")
    got = job.go()
    assert (got.gate, got.folders) == (1, (tmp_path / "gate1",)) and job.steps.log == []
    assert got.shown.startswith(f"{parts.G}.pdf, page 1 may show an old house, and we find no title of a new floor plan on it. Which page is the new {parts.G}?")
    job.say(job.at, says="put right", kind="new house", old=[])
    assert job.go().gate == 2
    o, look = offered(REPLACES, {"Existing plan": {"old": UNSURE}})
    assert jb.found(o, [look, look]).no_new_floor == (OLD_PLAN,) and jb.found(replace(o, new_floor=frozenset([OLD_PLAN])), [look, look]).no_new_floor == ()


@pytest.mark.parametrize(("what", "said"), [("ceilings", "ceiling plan"), ("schedules", "schedule"), ("plans", "other plan")])
def test_a_ceiling_plan_a_schedule_or_another_plan_of_the_old_house_stops_it_too(tmp_path, what, said):
    job = Job(tmp_path)                                       # Site.pdf shows the old house
    job.go()
    job.say(job.at, says="yes")
    at = tmp_path / "gate1" / "answer.json"
    got = json.loads(at.read_text())
    got["floors"][0][what] = {"file": "Site.pdf", "page": 1} if what == "ceilings" else [{"file": "Site.pdf", "page": 1}]
    at.write_text(json.dumps(got))
    stop = job.go()
    assert (stop.gate, stop.folders) == (1, (tmp_path / "gate1",)) and stop.shown.startswith(f"Site.pdf, page 1 shows the old house, as was confirmed when the job was asked about. Which page is the new {said} of {parts.G}?") and job.steps.log == []


def test_the_picture_of_the_question_goes_once_it_is_answered(tmp_path):
    job = drawn(tmp_path, SAYS["new"])
    first(job)
    picture = Path(job.said.split("Its picture: ")[1].splitlines()[0])
    paper(tmp_path / "in" / "more.pdf", ("The house next door has a hedge.",))
    other = Path(job.go().split("Its picture: ")[1].splitlines()[0])                 # another paper: another question
    assert picture.exists() and other.exists()
    job.what_job(says="yes")
    job.go()
    assert not picture.parent.exists() and not other.parent.exists()


def test_each_page_is_told_once_with_all_it_was_used_for_and_a_side_sheet_without_a_check_too():
    g, f = "Ground floor", "First floor"
    plan, doors, old = Page("ground.pdf", 1), Page("doors.pdf", 3), Page("old.pdf", 1)
    beside = [("schedule", g, doors), ("other plan", g, Page("first.pdf", 1)), ("schedule", f, doors), ("other plan", f, plan), ("schedule", f, old)]
    got = jb.notes(None, Found(None, why="", old=(old,), maybe_old=(plan, Page("unused.pdf", 1))), {g: plan, f: Page("first.pdf", 1)}, beside)
    assert [x for x in got if "ground.pdf" in x] == ["CHECK: ground.pdf, page 1 may show the old house. It was used as the plan of Ground floor and the other plan of First floor."]
    assert [x for x in got if "old.pdf" in x] == ["CHECK: old.pdf, page 1 may show the old house. It was used as the schedule of First floor."]
    assert [x for x in got if "doors.pdf" in x] == ["Also read: doors.pdf, page 3, the schedule of Ground floor and First floor."]
    assert [x for x in got if "first.pdf" in x] == []             # the plan of a floor: told where the floor is
    assert [x for x in got if "unused.pdf" in x] == ["Pages that may show the old house, and that no floor was read with: unused.pdf, page 1."]


def test_the_passing_files_are_the_owners_alone_and_go_once_it_is_answered_or_the_run_is_over(tmp_path):
    pytest.importorskip("pymupdf")
    job = drawn(tmp_path, SAYS["new"])

    def picture():
        job.go()
        return Path(job.said.split("Its picture: ")[1].splitlines()[0])
    one, two = picture(), picture()
    assert one.exists() and two.exists() and one.parent != two.parent             # another start may still show the first
    assert tmp_path in one.parents and (one.stat().st_mode & 0o077, one.parent.stat().st_mode & 0o077) == (0, 0)               # nothing in the machine's own folder
    job.what_job(says="yes")
    job.go()
    assert list(one.parent.parent.iterdir()) == []
    (job.run / "job").rename(tmp_path / "away")
    three = picture()
    job.answer(job.run / "gate1", floors=[{"name": "Ground floor", "file": "ground.pdf", "page": 1, "box_mm": [50, 45, 270, 235], "number": "P-101", "schedules": []}], not_yours=[])
    job.go("--no-answer")
    assert job.code == 0 and "The draft take-off" in job.said and not three.parent.exists()


def test_a_list_of_folders_that_cannot_be_read_stops_no_run_and_the_others_still_go(tmp_path, monkeypatch):
    """Two starts of an answered job in one instant: the other took the list away after we saw it."""
    pytest.importorskip("pymupdf")
    from bim.run import ask_job
    from proto.w1451 import steps
    monkeypatch.setattr(ask_job.tempfile, "tempdir", str(tmp_path))
    (folder := tmp_path / "job").mkdir()
    ours = ask_job.own_folder(folder)
    for name in ("a", "b", "c", "d"):
        (tmp_path / "asked" / name).mkdir(parents=True)
    gone, no_text, a_folder, good = (tmp_path / "asked" / x / steps.SHOWN for x in ("a", "b", "c", "d"))
    gone.write_text("x")
    no_text.write_bytes(b"\xff\xfe\x81")
    a_folder.mkdir()
    good.write_text(f"{ours}\n", encoding="utf-8")
    real = Path.read_text

    def read_text(p, *a, **k):
        if p == gone:
            p.unlink()
        return real(p, *a, **k)
    monkeypatch.setattr(Path, "read_text", read_text)
    steps.Scripts(folder).drop_job(tmp_path / "asked" / "d")
    assert not ours.exists() and not good.exists() and not gone.exists()


def test_a_killed_runs_folder_goes_after_a_day_and_nothing_else_does(tmp_path, monkeypatch):
    pytest.importorskip("pymupdf")
    import os
    import shutil
    from bim.run import ask_job
    monkeypatch.setattr(ask_job.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(ask_job.tempfile, "tempdir", str(tmp_path))
    (job := tmp_path / "job").mkdir()
    (other := tmp_path / "other").mkdir()
    killed, live, others = ask_job.own_folder(job), ask_job.own_folder(job), ask_job.own_folder(other)
    (a_file := tmp_path / f"{killed.name[:-8]}file").write_text("not a folder")
    theirs = ask_job.own_folder(job)
    for p in (killed, others, a_file, theirs):
        (p / "lines.txt").write_text("Mrs Quillfeather") if p.is_dir() else None
        os.utime(p, (0, 0))
    real = shutil.rmtree

    def not_theirs(p, *a, **k):                               # a folder of somebody else: the machine refuses, whoever runs the test
        if Path(p) == theirs:
            if not k.get("ignore_errors"):
                raise PermissionError(p)
            return
        real(p, *a, **k)
    monkeypatch.setattr(ask_job.shutil, "rmtree", not_theirs)
    ask_job.clear_old(job)
    assert not killed.exists() and all(p.exists() for p in (live, others, a_file, theirs)) and len({killed, live, theirs}) == 3
    monkeypatch.setattr(ask_job.tempfile, "gettempdir", lambda: str(tmp_path / "gone"))
    ask_job.clear_old(job)                                    # it stops no run and makes no folder
    assert not (tmp_path / "gone").exists()


def test_two_starts_at_once_with_a_slow_ai_both_get_to_the_question(tmp_path):
    job = drawn(tmp_path, SAYS["in place of old"])
    fake = job.ai / "claude"
    fake.write_text(fake.read_text().replace("import json, os, re, sys\n", "import json, os, re, sys, time\ntime.sleep(1.5)\n", 1))
    import subprocess
    import sys
    cmd = [sys.executable, str(Path(__file__).resolve().parents[1] / "proto" / "w1451" / "run.py"), str(job.home / "in"), str(job.run)]
    runs = [subprocess.Popen(cmd, env=job.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    said = [r.communicate(timeout=60) for r in runs]
    assert [r.returncode for r in runs] == [0, 0], "\n\n".join(err for _, err in said)            # whole: a list of both is cut short in the log of CI
    assert all("The job is a new house in place of an old one." in out and Path(out.split("Its picture: ")[1].splitlines()[0]).exists() for out, _ in said)


@pytest.mark.parametrize("said", [{"says": "yes"}, {"says": "put right", "kind": "extension"}])
def test_a_page_that_may_show_the_old_house_still_warns_after_the_answer_till_a_person_names_the_pages(tmp_path, said):
    job = Job(tmp_path, Steps(Found("in place of old", FOUND.because, maybe_old=(Page(f"{parts.G}.pdf", 1),))))
    job.go()
    job.say(job.at, **said)
    got = job.end()
    assert f"CHECK: {parts.G}.pdf, page 1 may show {'the old house' if said['says'] == 'yes' else 'the house as it stands today'}. It was used as the plan of {parts.G}." in got.notes
    assert not any("not measured:" in x for x in got.notes)                     # it was used: never "not measured" too
    job.say(job.at, says="put right", kind="in place of old", old=[])
    assert not any("CHECK" in x or "Pages that" in x for x in job.end().notes)


@pytest.mark.parametrize(("seems", "told"), [(FOUND, "The papers seem to say: a new house in place of an old one. letter.pdf, page 1."), (Found(None, why="The papers say only a part of it.", unread=2, blank=1), "The papers say only a part of it.")])
def test_with_no_answer_the_draft_says_first_that_nobody_confirmed_it(tmp_path, seems, told):
    job = Job(tmp_path, Steps(seems))
    job.go(no_answer=True)
    got = job.end(no_answer=True)
    assert got.notes[0].startswith("WHAT THE JOB IS WAS NOT CONFIRMED") and told in got.notes[0] and "demolition" in got.notes[1]
    assert any("2 more pages may speak of it" in x for x in got.notes) is any("1 page has no words" in x for x in got.notes) is (seems.unread > 0)


@pytest.mark.parametrize(("kind", "is_new"), [("new", True), ("in place of old", True), ("beside one that stays", True), ("new house", True), ("extension", False), ("refurbishment", False), ("mix", False)])
def test_what_the_job_is_answers_whether_all_is_new_and_nobody_is_asked_that_again(tmp_path, kind, is_new):
    job = Job(tmp_path)
    job.go()
    job.say(job.at, says="put right", kind=kind)
    got = job.end()
    asked = [json.loads(p.read_text()) for p in sorted((tmp_path / "gate3").glob("*/question.json"))]
    assert asked and not any(q["question"] == "status" or "new work" in q["text"] or "existing" in q["text"].lower() for q in asked)
    assert (jb.NOT_APART in got.notes) is not is_new and money.MAY_STAY not in got.notes


def states(d):
    return [(x.line.storey, x.description, x.line.quantity, x.state) for x in d.lines]


@pytest.mark.parametrize("kind", ["extension", "refurbishment", "mix"])
def test_where_some_of_it_stays_no_line_says_that_no_doubt_was_found_and_nobody_is_asked_again(tmp_path, kind):
    """Nothing tells old and new apart, so every line and total says so. "Some of it is there already" as an answer would take a doubt off."""
    job = Job(tmp_path)
    job.go(no_answer=True)
    for p in (tmp_path / "gate2").glob("*/question.json"):
        job.say(p.parent, says="yes")
    nobody = job.end(no_answer=True)                          # as before there was this question
    job.say(job.at, says="put right", kind=kind)
    got = job.end(no_answer=True)
    assert {"nr", "m", "m2"} <= {x.line.unit for x in got.draft.lines} and "No doubt found" in {x.state for x in nobody.draft.lines}
    assert "No doubt found" not in {x.state for x in got.draft.lines} and all("some of this may be there already, and all of it is counted as new" in x.line.how for x in got.draft.lines if not x.is_total)
    assert [(x.line.storey, x.description, x.line.quantity) for x in got.draft.lines] == [(x.line.storey, x.description, x.line.quantity) for x in nobody.draft.lines] and jb.NOT_APART in got.notes
    assert [c.short for c in got.draft.causes].count("all new work or not") == 1 and len(got.draft.causes) == len(nobody.draft.causes)

    def told(x):
        return next((int(n.split()[0]) for n in x.notes if "not put to a person" in n), 0)
    assert told(got) == told(nobody) - 1                      # not counted as a question that waits for a person


@pytest.mark.parametrize("kind", ["new", "in place of old", "beside one that stays"])
def test_a_new_house_has_the_lines_and_the_states_of_a_job_nobody_confirmed(tmp_path, kind):
    job = Job(tmp_path)
    job.go(no_answer=True)
    for p in (tmp_path / "gate2").glob("*/question.json"):
        job.say(p.parent, says="yes")
    nobody = job.end(no_answer=True)
    job.say(job.at, says="put right", kind=kind)
    got = job.end(no_answer=True)
    assert [(x.ref, x.line, x.state, x.how) for x in got.draft.lines] == [(x.ref, x.line, x.state, x.how) for x in nobody.draft.lines] and "No doubt found" in {x.state for x in got.draft.lines}
    assert {c.short for c in nobody.draft.causes} - {c.short for c in got.draft.causes} == {"all new work or not"}


def test_an_older_some_of_it_is_there_already_takes_no_doubt_off(tmp_path):
    job = Job(tmp_path)
    job.go(no_answer=True)
    for p in (tmp_path / "gate2").glob("*/question.json"):
        job.say(p.parent, says="yes")
    job.say(job.at, says="put right", kind="extension")
    before = states(job.end(no_answer=True).draft)
    old = tmp_path / "gate3" / "01"
    old.mkdir(parents=True)
    (old / "question.json").write_text(json.dumps({"question": "status", "text": "Is all of this new work?", "places": ["status||"], "choices": [{"key": "new"}, {"key": "mixed"}, {"key": "unknown"}], "stands_on": {}}))
    job.say(old, choice="mixed")
    got = job.end(no_answer=True)
    assert states(got.draft) == before and any("is not used" in x for x in got.notes)


@pytest.mark.parametrize(("field", "words"), [("old", "may show the old house. It was"), ("maybe_old", "may show the old house. It was"), ("both", "shows both the old house and the new work. It was"), ("outline", "has the outline of the old house on it, only to compare. The sheet itself was")])
@pytest.mark.parametrize(("what", "said"), [("ceilings", "ceiling plan"), ("schedules", "schedule"), ("plans", "other plan")])
def test_every_page_a_floor_was_read_with_is_told_as_used_and_never_as_not_measured(tmp_path, what, said, field, words):
    job = Job(tmp_path, Steps(replace(FOUND, **{"old": (), field: (Page("Site.pdf", 1),)})))
    at = tmp_path / "gate1" / "answer.json"
    got = json.loads(at.read_text())
    got["floors"][0][what] = {"file": "Site.pdf", "page": 1} if what == "ceilings" else [{"file": "Site.pdf", "page": 1}]
    at.write_text(json.dumps(got))
    job.go(no_answer=True)
    for p in (tmp_path / "gate2").glob("*/question.json"):
        job.say(p.parent, says="yes")
    asked = [job.end(no_answer=True)]
    if field != "old":                                        # sure, and confirmed: it stops at the sheets question
        job.say(job.at, says="yes")
        asked.append(job.end(no_answer=True))
    for x in asked:
        (check,) = (n for n in x.notes if n.startswith("CHECK"))
        assert check.startswith(f"CHECK: Site.pdf, page 1 {words} used") and f"as the {said} of {parts.G}" in check
        assert not any("Site.pdf" in n for n in x.notes if n != check and "not used" not in n)


def test_a_yes_all_new_of_an_older_run_gives_way_to_what_the_job_is(tmp_path):
    job = Job(tmp_path)
    job.go()
    job.say(job.at, says="put right", kind="extension")
    old = tmp_path / "gate3" / "01"
    old.mkdir(parents=True)
    (old / "question.json").write_text(json.dumps({"question": "status", "text": "Is all of this new work?", "places": ["status||"], "choices": [{"key": "new"}, {"key": "mixed"}, {"key": "unknown"}], "stands_on": {}}))
    job.say(old, choice="new")
    got = job.end()
    assert any("Is all of this new work?" in x and "is not used" in x for x in got.notes) and jb.NOT_APART in got.notes


ALL, OFFERED = [LETTER, PLAN], ("yes", "put right")


@pytest.mark.parametrize(("got", "says", "why"), [
    ({"says": "yes"}, ("put right",), "says 'yes'"), ({}, OFFERED, "says None"), ({"says": "put right"}, OFFERED, "kind None"), ({"says": "put right", "kind": "a barn"}, OFFERED, "kind 'a barn'"),
    ({"says": "yes", "kind": "new"}, OFFERED, "may not hold 'kind'"), ({"says": "yes", "name": "x"}, OFFERED, "may not hold 'name'"),
    ({"says": "put right", "kind": "new", "old": [{"file": "other.pdf", "page": 1}]}, OFFERED, "is no page of the folder"), ({"says": "put right", "kind": "new", "old": "letter.pdf"}, OFFERED, "must be a list"),
    ({"says": "yes", "answered": "2026-03-02"}, OFFERED, "say when it was answered"),
])
def test_an_answer_it_cannot_use_is_refused(got, says, why):
    with pytest.raises(Refused, match=why):
        gates.what_job({**TIMES, **got}, says, tuple(jb.KINDS), ALL)


def test_what_was_found_comes_back_out_of_its_file_as_it_was():
    x = Found("new", (Said(LETTER), Said(PLAN, ((1.0, 2.0, 3.0, 4.0),))), (PLAN,), (OLD_PLAN,), (PLAN,), (LETTER,), "", 2, 3, 1, (DOWN, PART), (PLAN,))
    assert jb.read(json.loads(json.dumps(jb.saved(x)))) == x


# ---- from drawn PDFs ---------------------------------------------------------------------------------------------------------------------------

NOISE, PAST = "This letter goes with our plans for the house at Example Lane.", "Next door, an extension to the house was turned down in 2019."
SAYS = {
    "new": {"One family house is to be built on this land.": [BUILT], "The land is a bare field and no building stands on it.": [CLEAR]},
    "in place of old": {"The tired bungalow will be pulled down, and a house with four bedrooms built where it stood.": [BUILT, DOWN]},
    "beside one that stays": {"One new house is to be built in the garden.": [BUILT], "The house that stands there now is kept as it is.": [STAYS], "Its garage is taken away.": [PART]},
    "extension": {"A kitchen will be added at the back of the house, which stays.": [LARGER]},
    "refurbishment": {"The house stays, and all its rooms are done up.": [ALTERED]},
    "mix": {"The house gets a wider kitchen at the back.": [LARGER], "Its rooms upstairs are altered.": [ALTERED]},
}


def drawn(tmp_path, says: dict, job: bool = True, words: dict | None = None) -> Drawn:
    pytest.importorskip("pymupdf")
    out = Drawn(tmp_path, **{"Ground floor": {}})
    paper(tmp_path / "in" / "letter.pdf", ("Dear planning team.", NOISE), (*says, PAST))
    said = json.loads((out.ai / "said.json").read_text())
    (out.ai / "said.json").write_text(json.dumps({**said, **({"job": {**says, **(words or {})}} if job else {})}))
    return out


def first(job: Drawn) -> dict:
    job.go()
    (at,) = (job.run / "job").glob("*/question.json")
    assert job.code == 0 and not (job.run / "gate1").exists() and Path(job.said.split("Its picture: ")[1].splitlines()[0]).stat().st_size > 1000
    return json.loads(at.read_text())


@pytest.mark.parametrize("kind", SAYS)
def test_a_drawn_job_of_each_kind_says_what_it_is_with_the_sentence_the_file_and_the_page(tmp_path, kind):
    job = drawn(tmp_path, SAYS[kind])
    got = first(job)
    assert got["found"]["kind"] == kind and got["says"] == ["yes", "put right"]
    assert [(x["words"], x["page"]) for x in got["found"]["because"]] == [("", {"file": "letter.pdf", "page": 2})] * len(SAYS[kind])
    assert all(f"“{w.rstrip('.')}” (letter.pdf, page 2)" in job.said for w in SAYS[kind]) and PAST not in job.said
    assert sorted(job.asked) == [("look_1", "job"), ("look_2", "job")] and first(job) == got and len(job.asked) == 2                    # started again, nothing is asked twice


def test_the_ais_raw_answers_are_kept_without_a_word_that_is_not_ours(tmp_path):
    """W1.503: also one that was refused; a paper names people, and the AI may copy from it."""
    job = drawn(tmp_path, SAYS["new"])
    fake, both = job.ai / "claude", 'print(json.dumps({"result": json.dumps(got), "modelUsage": {said.get("version") or sys.argv[sys.argv.index("--model") + 1]: {}}}))\n    sys.exit()'
    text = fake.read_text()
    assert text.count(both) == 1
    fake.write_text(text.replace(both, """if "An earlier answer" not in prompt:
        got = {**got, "S": {**got["S"], "Mrs Quillfeather": ["she lives there", 71]}}
    print(json.dumps({"result": "Mrs Quillfeather writes: " + json.dumps(got), "modelUsage": {sys.argv[sys.argv.index("--model") + 1]: {}}}))
    sys.exit()"""))
    assert first(job)["found"]["kind"] == "new"
    for look in ("look_1", "look_2"):
        raw, = (json.loads(p.read_text()) for p in (job.run / "job").glob(f"*/{look}_raw.json"))
        bad, good = raw["answers"]
        assert bad["answer"]["S"]["[a name of 16 letters left out, 3]"] == ["[15 letters left out]", "[2 letters left out]"]
        assert sorted(good["answer"]["S"].values()) == sorted([[BUILT], [CLEAR]]) and good["letters"] > 25
    assert b"Quillfeather" not in everything(job.run) and b"she lives" not in everything(job.run)


@pytest.mark.parametrize("facts", [["Mrs Quillfeather"], [["Mrs Quillfeather"]], "Mrs Quillfeather"])
def test_a_name_that_the_ai_copies_twice_into_its_answer_is_in_no_file_of_the_run_and_a_person_says_what_the_job_is(tmp_path, facts):
    """W1.574: why it was refused quotes the answer, so the run's log has the kind and the line alone."""
    job = drawn(tmp_path, SAYS["new"])
    fake, both = job.ai / "claude", 'print(json.dumps({"result": json.dumps(got), "modelUsage": {said.get("version") or sys.argv[sys.argv.index("--model") + 1]: {}}}))\n    sys.exit()'
    text = fake.read_text()
    assert text.count(both) == 1
    fake.write_text(text.replace(both, f"got = {{**got, 'S': {{i: {facts!r} for i in got['S']}}}}\n    " + both))
    assert first(job)["found"]["kind"] is None
    (one,) = [json.loads(x) for x in (job.run / "faults.jsonl").read_text().splitlines()]
    assert (one["kind"], one["recovered"]) == ("refused", "a person says what the job is") and one["line"].startswith("bim/reader/floor/ask.py:")
    assert b"Quillfeather" not in everything(job.run)


def test_a_hard_space_inside_a_printed_word_stops_nothing():
    pymupdf = pytest.importorskip("pymupdf")
    from bim.run import ask_job
    got = ask_job._seen(pymupdf.open().new_page(), LETTER, [("Proposed\u00a0floor", (0, 0, 9, 9), 0, 0), ("plan\u00a0", (10, 0, 19, 9), 0, 0), ("\u00a0", (20, 0, 29, 9), 0, 0)])
    assert got.texts[0].words == "Proposed floor plan" and len(got.texts[0].each) == 3 and papers.offer([replace(got, is_drawing=True)]).titled_new == {LETTER}


def test_letters_that_the_machine_does_not_write_by_itself_stop_nothing(tmp_path, monkeypatch):
    """Windows writes a file in its own code page, which lacks many letters, unless it is told."""
    pytest.importorskip("pymupdf")
    from bim.run import ask_job
    real, how = Path.write_text, {}
    monkeypatch.setattr(Path, "write_text", lambda self, words, encoding=None, **k: (how.update({self.name: encoding}), real(self, words, encoding=encoding, **k))[1])
    monkeypatch.setattr(ask_job, "ask", lambda at, *a, **k: {"S": {"S1": [BUILT, DOWN]}, "D": {}} if "ł" in (at / "lines.txt").read_text(encoding="utf-8") else None)
    ask_job._look(tmp_path / "look_1.json", Offer((Line("S1", "The old młyn gives way to a new house.", ((LETTER, ()),)),)), "any", tmp_path / "passing")
    assert how["lines.txt"] == "utf-8"


def test_an_answer_of_another_model_or_prompt_is_not_taken_for_this_one(tmp_path):
    job = drawn(tmp_path, SAYS["new"])
    first(job)
    job.go("--model", "claude-made-0")
    assert len(job.asked) == 4 and job.go("--model", "claude-made-0") and len(job.asked) == 4
    assert "no full version" in job.go("--model", "another") and job.code


def test_a_drawn_job_whose_ai_gives_no_answer_is_asked_with_nothing_offered(tmp_path):
    from tests.run_house import sheet
    job = drawn(tmp_path, SAYS["new"], job=False)
    sheet(tmp_path / "in" / "old.pdf", "Existing ground floor", ("Parlour", "Scullery"), "D9", number="P-001")
    got = first(job)
    assert got["found"]["maybe_old"] == [{"file": "old.pdf", "page": 1}] and "may show the old house: old.pdf, page 1" in got["text"]
    assert got["found"]["kind"] is None and got["says"] == ["put right"] and "gave no answer that we can use" in got["text"]


def test_a_drawn_job_with_no_paper_is_asked_and_costs_no_call(tmp_path):
    pytest.importorskip("pymupdf")
    job = Drawn(tmp_path)
    got = first(job)
    assert got["found"]["kind"] is None and job.asked == [] and "No paper that we could read says what the job is." in got["text"]


def test_a_drawn_house_in_place_of_an_old_one_from_its_papers_to_the_first_sheet_of_the_draft(tmp_path):
    from tests.run_house import sheet
    job = drawn(tmp_path, SAYS["in place of old"], words={"Existing ground floor plan": {"facts": [], "old": HOUSE}})
    sheet(tmp_path / "in" / "old.pdf", "Existing ground floor", ("Parlour", "Scullery"), "D9", number="P-001")
    got = first(job)
    assert got["found"]["old"] == [{"file": "old.pdf", "page": 1}] and "only to compare: old.pdf, page 1. We measure the new house. We do not measure the old one." in got["text"]
    job.what_job(says="yes")
    job.sheets()
    job.go()
    job.yes()
    job.doubts()
    lines = job.draft()["first"].splitlines()
    top = lines[lines.index("Read this before you use a number") + 1:]
    assert top[0].startswith("The job: a new house in place of an old one, by the papers, confirmed (2026-03-02T09:02+00:00). The papers: letter.pdf, page 2.")
    assert top[1] == "By the papers the old house is pulled down, and that work is not in the draft. Not in the draft: demolition. The site is taken as cleared." and "old.pdf, page 1" in top[2]


def everything(folder) -> bytes:
    """All that a run keeps, its folder's names too."""
    return b"\n".join(p.relative_to(folder).as_posix().encode() + b"\n" + (p.read_bytes() if p.is_file() else b"") for p in sorted(folder.rglob("*")))


def test_no_file_of_the_run_or_the_draft_holds_a_word_of_the_papers_and_the_question_as_shown_does(tmp_path):
    says = {"The bungalow of Mrs Quillfeather is pulled down, and a new house built in its place.": [BUILT, DOWN]}
    job = drawn(tmp_path, says)
    first(job)
    assert "“The bungalow of Mrs Quillfeather is pulled down, and a new house built in its place” (letter.pdf, page 2)" in job.said and len(job.asked) == 2
    first(job)
    assert "Quillfeather" in job.said and len(job.asked) == 2                   # read off the PDF again, and no AI asked
    job.what_job(says="yes")
    job.sheets()
    job.go()
    job.yes()
    job.doubts()
    assert "The papers: letter.pdf, page 2." in job.draft()["first"] and "Quillfeather" not in str(job.draft())
    kept = everything(job.run)
    assert not any(w in kept for w in (b"Quillfeather", b"pulled down, and", b"Dear planning"))


def test_the_red_box_is_round_the_sentence_and_not_what_stands_beside_it(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.run import ask_job
    paper(tmp_path / "letter.pdf", ("From Mrs Quillfeather, Example Lane. A new house is to be built on this land, and it has two floors and a wide porch at its front. Yours truly, Mrs Quillfeather.",))
    line = next(x for x in papers.offer(ask_job.seen(tmp_path, [LETTER])).lines if x.words.startswith("A new house"))
    with pymupdf.open(tmp_path / "letter.pdf") as pdf:
        under = " ".join(" ".join(w[4] for w in pdf[0].get_text("words") if any(pymupdf.Rect(b).contains(pymupdf.Rect(w[:4]).tl + (1, 1)) and pymupdf.Rect(b).contains(pymupdf.Rect(w[:4]).br - (1, 1)) for b in line.at[0][1])).split())
    assert len(line.at[0][1]) == 2 and under == line.words


def test_a_file_nobody_may_open_is_not_opened_drawn_offered_or_read_and_the_draft_says_how_many(tmp_path):
    job = drawn(tmp_path, SAYS["new"])
    (tmp_path / "in" / "shut.pdf").write_text("no PDF at all: to open it would fail. An extension by Quillfeather.")
    (tmp_path / "in" / "never_open.txt").write_text("\ufeffShut.PDF\n", encoding="utf-8")
    got = first(job)
    assert got["found"]["kind"] == "new"
    mark = [p.name for p in (job.run / "job").iterdir()]
    (tmp_path / "in" / "shut.pdf").write_text("other bytes")
    job.what_job(says="yes")
    job.sheets()
    job.go()
    assert [p.name for p in (job.run / "job").iterdir()] == mark and {p["file"] for p in json.loads((job.run / "gate1" / "question.json").read_text())["pages"]} == {"doors.pdf", "ground.pdf", "letter.pdf"}
    job.yes()
    job.doubts()
    assert "1 file of the folder was not opened, as never_open.txt says." in job.draft()["first"]
    kept = everything(job.run)
    assert b"Quillfeather" not in kept and b"shut.pdf" not in kept
    job.answer(job.run / "gate1", floors=[{"name": "Ground floor", "file": "shut.pdf", "page": 1, "box_mm": [0, 0, 9, 9], "number": "P"}], not_yours=[])
    assert "is no page of the folder" in job.go() and job.code == 1


def test_a_page_with_a_pound_sign_is_left_out_and_counted_and_a_quotation_by_its_word_is_not(tmp_path):
    job = drawn(tmp_path, SAYS["new"])
    paper(tmp_path / "in" / "offer.pdf", ("Quotation", "An extension by Quillfeather to the house."), ("The house is altered.",))
    paper(tmp_path / "in" / "sum.pdf", ("The extension to the house comes to £10.",))
    got = first(job)
    assert got["found"]["kind"] == "new" and got["found"]["priced"] == 1 and "We left out 1 page, as a price is printed there." in got["text"]
    assert b"Quillfeather" not in everything(job.run)


def test_another_paper_in_the_folder_asks_again(tmp_path):
    job = drawn(tmp_path, SAYS["new"])
    first(job)
    job.what_job(says="yes")
    assert "Which page is which floor" in job.go()
    paper(tmp_path / "in" / "more.pdf", ("The house next door has a hedge.",))
    assert "The job is a new house on a clear plot." in job.go()

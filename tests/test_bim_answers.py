"""What the estimator said and what was read by eye, in the BIM model (W1.272; architecture/design/bim-model.md, "Answers and what is read by eye")."""
from __future__ import annotations

from dataclasses import replace

import pytest

from bim.bimmodel import Accepted, Basis, Source, Told, Value
from bim.bimmodel import quantities as qty
from tests.test_bim_model import refuse
from tests.test_bim_rooms import PARTITION, new, room, shell, split

EYE = Source("S-1", 1, "read by eye: section A")


def west(**more):
    return replace(room(), **more)


def test_an_answer_stays_on_its_question_when_more_ids_come():
    m = split()
    q = m.ask("Flat?", "00", ("a",)).id
    assert isinstance(m.answer(q, "Flat"), Accepted)
    assert m.ask("Flat?", "00", ("b",)).id == q
    assert (m.questions[q].answer, m.questions[q].elements) == ("Flat", ("a", "b"))
    assert m.answer(q, "Flat").accepted
    refuse(m, lambda x: x.answer(q, "Sloped"), "bad-answer")


@pytest.mark.parametrize(("question", "said"), [("Q99", "Flat"), ("Q1", " ")])
def test_an_answer_needs_a_question_held_and_words(question, said):
    m = split()
    m.ask("Flat?", "00", ("a",))
    refuse(m, lambda x: x.answer(question, said), "bad-answer")


def test_said_is_refused_until_its_question_is_answered():
    m = split()
    q = m.ask("Where does it stop?", "00", ("00",)).id
    refuse(m, lambda x: x.add_room(west(outline_basis=Basis.SAID, outline_question=q)), "basis-unanswered")
    refuse(m, lambda x: x.add_room(west(outline_basis=Basis.SAID)), "basis-unanswered")
    m.answer(q, "At the wall")
    r = m.add_room(west(outline_basis=Basis.SAID, outline_question=q))
    assert r.accepted
    assert qty.floor_area(m, r.id) == Value(pytest.approx(12.0), Basis.SAID, q)


def test_a_ceiling_carries_what_told_us():
    m = split()
    refuse(m, lambda x: x.add_room(west(ceiling="flat", ceiling_told=Told(Basis.BY_EYE, Source("", 1, "x")))), "source-missing")
    refuse(m, lambda x: x.add_room(west(ceiling="flat", ceiling_told=Told(Basis.ASSUMED, EYE))), "basis-unanswered")
    assert m.add_room(west(ceiling="flat", ceiling_told=Told(Basis.BY_EYE, EYE))).accepted


def test_an_area_that_rests_on_something_read_by_eye_says_so():
    m = new(*shell(), replace(PARTITION, basis=Basis.BY_EYE, source=EYE))
    r = m.add_room(room())
    assert qty.floor_area(m, r.id).basis is Basis.BY_EYE

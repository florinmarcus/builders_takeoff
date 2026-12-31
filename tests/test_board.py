"""The board follows the tickets (W1.483): tools/board.py against a made-up board, no network."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from tools import board

OPTIONS = {"Todo": "o1", "In Progress": "o2", "Done": "o3"}


class Fake:
    """GitHub's answers for a few made-up tickets, two a page; it keeps what was changed."""

    def __init__(self, issues, options=OPTIONS):
        self.issues, self.options, self.moved, self.added = issues, options, {}, []

    def __call__(self, query, v):
        if query == board.ISSUES:
            at = int(v["after"] or 0)
            return {"repository": {"issues": {"pageInfo": {"hasNextPage": at + 2 < len(self.issues), "endCursor": str(at + 2)},
                                              "nodes": self.issues[at:at + 2]}}}
        if query == board.STATUS:
            return {"node": {"field": {"id": "F", "options": [{"id": i, "name": n} for n, i in self.options.items()]}}}
        if query == board.ADD:
            self.added.append(v["c"])
            return {"addProjectV2ItemById": {"item": {"id": "card-" + v["c"]}}}
        assert query == board.MOVE and v["f"] == "F"
        self.moved[v["i"]] = v["o"]
        return {}


def issue(n, *labels, state="OPEN", parent=None, at="o1", who="OWNER", on=("P",), archived=False):
    cards = [{"id": f"card-{n}", "isArchived": archived, "project": {"id": p, "number": 3 if p == "P" else 4, "title": "x", "closed": False},
              "fieldValueByName": {"optionId": at} if at else None} for p in on]
    return {"id": str(n), "number": n, "state": state, "authorAssociation": who, "labels": {"nodes": [{"name": x} for x in labels]},
            "parent": {"number": parent} if parent else None, "projectItems": {"nodes": cards}}


def test_each_card_goes_to_its_column_and_a_right_one_is_left():
    gh = Fake([issue(1, "in work"), issue(2, "to prove"), issue(3, state="CLOSED"), issue(4, "ready"), issue(5, at="o3"), issue(6, at=None)])
    board.sync(gh, "o", "r")
    assert gh.moved == {"card-1": "o2", "card-2": "o2", "card-3": "o3", "card-5": "o1", "card-6": "o1"}


def test_an_epic_is_in_progress_once_a_ticket_of_it_is_and_done_only_when_closed():
    gh = Fake([issue(1, "epic"), issue(2, parent=1, state="CLOSED", at="o3"), issue(3, "epic"), issue(4, parent=3)])
    board.sync(gh, "o", "r")
    assert gh.moved == {"card-1": "o2"}


def test_our_ticket_with_no_card_gets_one_and_a_strangers_does_not():
    gh = Fake([issue(1), issue(2, "in work", on=()), issue(3, who="NONE", on=())])
    board.sync(gh, "o", "r")
    assert (gh.added, gh.moved) == (["2"], {"card-2": "o2"})


def test_an_archived_card_is_left_and_the_ones_after_it_still_move():
    gh = Fake([issue(1, state="CLOSED", archived=True), issue(2, "in work")])
    board.sync(gh, "o", "r")
    assert (gh.added, gh.moved) == ([], {"card-2": "o2"})


@pytest.mark.parametrize(("issues", "options", "says"), [
    ([issue(1, "in work", on=())], OPTIONS, "0 boards fit"),
    ([issue(1, "in work", on=("P", "Q"))], OPTIONS, "2 boards fit"),
    ([issue(1, "in work")], {"Todo": "o1", "Done": "o3"}, "no column for: inprogress")])
def test_a_board_that_is_not_plain_is_said_and_nothing_moves(issues, options, says):
    gh = Fake(issues, options)
    with pytest.raises(board.BoardError, match=says):
        board.sync(gh, "o", "r")
    assert not gh.moved and not gh.added


def test_the_number_picks_one_of_two_boards():
    gh = Fake([issue(1, "in work", on=("P", "Q"))])
    assert board.sync(gh, "o", "r", "4") == ["#1 -> inprogress"]


def test_with_no_key_it_says_so_and_asks_nothing(monkeypatch, capsys):
    monkeypatch.delenv("BOARD_TOKEN", raising=False)
    monkeypatch.setattr(board, "client", lambda token: pytest.fail("asked with no key"))
    assert board.main() == 0 and "BOARD_TOKEN is not set" in capsys.readouterr().out


def test_the_workflow_gives_the_key_to_that_step_alone_and_no_issue_text_to_a_shell():
    text = (Path(__file__).resolve().parents[1] / ".github/workflows/board.yml").read_text()
    job = yaml.safe_load(text)["jobs"]["sync"]
    assert [s for s in job["steps"] if "BOARD_TOKEN" in str(s)] == [job["steps"][-1]] and "env" not in job
    assert job["environment"] == "board"                 # it gives its key to main alone
    assert "github.event" not in text and yaml.safe_load(text)["permissions"] == {"contents": "read"}

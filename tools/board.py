"""Puts every ticket's card in the right column of the project board (W1.483, W1.509), and in its iteration (W1.485). Design: requirements/epics.md, "The board".

  BOARD_TOKEN=... python tools/board.py        # run by .github/workflows/board.yml

The state of a ticket is its labels, and open or closed; the board only shows it. Each run compares all tickets with their cards and
changes what differs, so a run that was missed is made good by the next. It prints numbers and columns, never a ticket's words.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

API = "https://api.github.com/graphql"
OURS = {"OWNER", "MEMBER", "COLLABORATOR"}          # a stranger may open an issue here: it gets no card by itself
BUILT = "dev complete"                              # the label: merged, not proved on a real job yet
STARTED = {"in work", BUILT}
TODO, DOING, DONE = "todo", "inprogress", "done"
PROVING = "devcomplete"                             # its own column, where the board has one; else it stands with DOING
NOW, NEXT = "this iteration", "next iteration"      # the labels

Ask = Callable[[str, dict], dict]

ISSUES = """query($owner:String!,$name:String!,$after:String){repository(owner:$owner,name:$name){
 issues(first:50,after:$after){pageInfo{hasNextPage endCursor} nodes{id number state authorAssociation
  labels(first:20){nodes{name}} parent{number}
  projectItems(first:10,includeArchived:true){nodes{id isArchived project{id number title closed}
   fieldValueByName(name:"Status"){... on ProjectV2ItemFieldSingleSelectValue{optionId}}
   fieldValues(first:30){nodes{... on ProjectV2ItemFieldIterationValue{iterationId field{... on ProjectV2IterationField{id}}}}}}}}}}}"""
STATUS = """query($id:ID!){node(id:$id){... on ProjectV2{field(name:"Status"){... on ProjectV2SingleSelectField{id options{id name}}}}}}"""
ITERATIONS = """query($id:ID!){node(id:$id){... on ProjectV2{fields(first:50){nodes{... on ProjectV2IterationField{id name
 configuration{iterations{id title startDate duration}}}}}}}}"""
ADD = "mutation($p:ID!,$c:ID!){addProjectV2ItemById(input:{projectId:$p,contentId:$c}){item{id}}}"
MOVE = """mutation($p:ID!,$i:ID!,$f:ID!,$o:String!){updateProjectV2ItemFieldValue(input:{projectId:$p,itemId:$i,fieldId:$f,
 value:{singleSelectOptionId:$o}}){projectV2Item{id}}}"""
PLAN = """mutation($p:ID!,$i:ID!,$f:ID!,$o:String!){updateProjectV2ItemFieldValue(input:{projectId:$p,itemId:$i,fieldId:$f,
 value:{iterationId:$o}}){projectV2Item{id}}}"""
CLEAR = "mutation($p:ID!,$i:ID!,$f:ID!){clearProjectV2ItemFieldValue(input:{projectId:$p,itemId:$i,fieldId:$f}){projectV2Item{id}}}"


class BoardError(Exception):
    """The board cannot be read or is not the one we expect. Said in plain words; no card was moved by a guess."""


@dataclass(frozen=True)
class Card:
    item: str
    board: str
    option: str | None
    archived: bool = False                           # GitHub refuses to move one, and whoever archived it wanted it gone
    iterations: tuple[tuple[str, str], ...] = ()     # field and iteration


@dataclass(frozen=True)
class Ticket:
    id: str
    number: int
    closed: bool
    ours: bool
    labels: frozenset[str]
    parent: int | None
    cards: tuple[Card, ...]


def client(token: str) -> Ask:
    def ask(query: str, variables: dict) -> dict:
        req = urllib.request.Request(API, json.dumps({"query": query, "variables": variables}).encode(),
                                     {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "board"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                got = json.load(r)
        except OSError as e:                         # a refused key too (401): its text holds no key
            raise BoardError(f"GitHub did not answer: {e}") from None
        if got.get("errors"):
            raise BoardError("GitHub refused: " + "; ".join(str(x.get("message")) for x in got["errors"]))
        return got["data"]
    return ask


def tickets(ask: Ask, owner: str, name: str) -> tuple[list[Ticket], dict[str, str]]:
    """Every issue, and the open boards their cards stand on: id to title."""
    out: list[Ticket] = []
    boards: dict[str, str] = {}
    after = None
    while True:
        page = ask(ISSUES, {"owner": owner, "name": name, "after": after})["repository"]["issues"]
        for x in page["nodes"]:
            cards = [c for c in x["projectItems"]["nodes"] if c and not c["project"]["closed"]]
            boards |= {c["project"]["id"]: f"{c['project']['number']} {c['project']['title']}" for c in cards}
            out.append(Ticket(x["id"], x["number"], x["state"] == "CLOSED", x["authorAssociation"] in OURS,
                              frozenset(n["name"] for n in x["labels"]["nodes"]), (x["parent"] or {}).get("number"),
                              tuple(Card(c["id"], c["project"]["id"], (c["fieldValueByName"] or {}).get("optionId"), c["isArchived"],
                                         tuple((v["field"]["id"], v["iterationId"]) for v in c["fieldValues"]["nodes"] if v and "iterationId" in v))
                                    for c in cards)))
        if not page["pageInfo"]["hasNextPage"]:
            return out, boards
        after = page["pageInfo"]["endCursor"]


def columns(all_tickets: Iterable[Ticket]) -> dict[int, str]:
    """The column of each ticket. An epic is in progress once one of its tickets is started or closed; only closing it makes it done."""
    ts = list(all_tickets)
    begun = {t.parent for t in ts if t.parent is not None and (t.closed or t.labels & STARTED)}
    return {t.number: DONE if t.closed else DOING if "in work" in t.labels else PROVING if BUILT in t.labels else DOING if t.number in begun else TODO for t in ts}


def the_board(boards: Mapping[str, str], wanted: str) -> str:
    """The one board to keep. More than one: BOARD_NUMBER says which, nothing is guessed."""
    found = [i for i, title in boards.items() if not wanted or title.split()[0] == wanted]
    if len(found) != 1:
        raise BoardError(f"{len(found)} boards fit, one is needed. Found: {', '.join(sorted(boards.values())) or 'none that this key can see'}. "
                         "Put one ticket on the board by hand, or set the repository variable BOARD_NUMBER.")
    return found[0]


def now_and_next(ask: Ask, board: str, today: date) -> tuple[str, dict[str, str], str]:
    """The board's iteration field, the iteration each label stands for, and what to say of it. No field: "" and nothing to plan with."""
    fields = [f for f in ask(ITERATIONS, {"id": board})["node"]["fields"]["nodes"] if f and "configuration" in f]
    if len(fields) != 1:
        return "", {}, f"::warning::No iteration was set: the board has {len(fields)} iteration fields, one is needed."
    every = sorted(fields[0]["configuration"]["iterations"], key=lambda x: x["startDate"])
    ahead = [x for x in every if date.fromisoformat(x["startDate"]) + timedelta(days=x["duration"]) > today]
    if not ahead or date.fromisoformat(ahead[0]["startDate"]) > today:
        return "", {}, f"::warning::No iteration was set: none of the board's {len(every)} holds {today}."
    said = "; ".join(f"{label}: {x['title']}, {x['duration']} days from {x['startDate']}" for label, x in zip((NOW, NEXT), ahead))
    if len(ahead) == 1:
        said += f"\n::warning::The board has no iteration after this one, so \"{NEXT}\" is not shown."
    return fields[0]["id"], {label: x["id"] for label, x in zip((NOW, NEXT), ahead)}, said


def sync(ask: Ask, owner: str, name: str, wanted: str = "", today: date | None = None) -> list[str]:
    ts, boards = tickets(ask, owner, name)
    board = the_board(boards, wanted)
    field = (ask(STATUS, {"id": board})["node"] or {}).get("field")
    if not field:
        raise BoardError("the board has no Status column")
    options = {"".join(ch for ch in o["name"].lower() if ch.isalnum()): o["id"] for o in field["options"]}
    if missing := {TODO, DOING, DONE} - options.keys():
        raise BoardError(f"the board has no column for: {', '.join(sorted(missing))}. It has: {', '.join(o['name'] for o in field['options'])}")
    options.setdefault(PROVING, options[DOING])
    plan, stands_for, about = now_and_next(ask, board, today or datetime.now(UTC).date())
    said = [about]
    where = columns(ts)
    for t in ts:
        card = next((c for c in t.cards if c.board == board), None)
        if card.archived if card else not t.ours:
            continue
        to = where[t.number]
        if card is None:
            card = Card(ask(ADD, {"p": board, "c": t.id})["addProjectV2ItemById"]["item"]["id"], board, None)
        if card.option != options[to]:
            ask(MOVE, {"p": board, "i": card.item, "f": field["id"], "o": options[to]})
            said.append(f"#{t.number} -> {to}")
        has = dict(card.iterations).get(plan)
        if not plan or (t.closed and has):           # a closed ticket stays in the iteration it was done in
            continue
        label = next((x for x in (NOW, NEXT) if x in t.labels), None)
        should = stands_for.get(label) if label else None
        if should and should != has:
            ask(PLAN, {"p": board, "i": card.item, "f": plan, "o": should})
            said.append(f"#{t.number} -> {label}")
        elif has and not should:
            ask(CLEAR, {"p": board, "i": card.item, "f": plan})
            said.append(f"#{t.number} -> no iteration")
    return said


def main() -> int:
    token = os.environ.get("BOARD_TOKEN", "")
    if not token:
        print("::warning::The board was not touched: the secret BOARD_TOKEN is not set (requirements/epics.md, The board).")
        return 0
    owner, _, name = os.environ["GITHUB_REPOSITORY"].partition("/")
    try:
        said = sync(client(token), owner, name, os.environ.get("BOARD_NUMBER", ""))
    except BoardError as e:
        print(f"::error::The board: {e}")
        return 1
    print("\n".join(said if len(said) > 1 else [*said, "Every card stands right already."]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

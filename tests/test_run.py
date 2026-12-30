"""The single run whole, from PDFs drawn by code to the draft, the AI's answers saved (design: architecture/design/run.md). The command is run as a person's session runs it."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests import run_house as h

pytest.importorskip("pymupdf")
openpyxl = pytest.importorskip("openpyxl")

ROOT = Path(__file__).resolve().parents[1]
ROOMS = {"Ground floor": ("Kitchen", "Study"), "First floor": ("Bedroom", "Office"), "Second floor": ("Playroom", "Store")}
FILES = {"Ground floor": "ground.pdf", "First floor": "first.pdf", "Second floor": "second.pdf"}
TIMES = {"shown": "2026-03-02T09:00:00+00:00", "answered": "2026-03-02T09:02:00+00:00", "pauses": []}


class Job:
    """A drawn job in a folder, its run beside it, and the answers a person gives."""

    def __init__(self, home: Path, floors=("Ground floor",), **drawn):
        self.home, self.floors, self.run, self.ai = home, floors, home / "run", home / "ai"
        (home / "in").mkdir()
        for n, name in enumerate(floors, 1):
            h.sheet(home / "in" / FILES[name], name, ROOMS[name], f"D{n}", number=f"P-10{n}", **drawn.get(name, {}))
        h.schedule(home / "in" / "doors.pdf", tuple(f"D{n}" for n in range(1, len(floors) + 1)))
        self.env = h.stand_in(self.ai, {f: h.traced() for f in floors}, [r for f in floors for r in ROOMS[f]])

    def go(self, *more: str) -> str:
        r = subprocess.run([sys.executable, str(ROOT / "proto" / "w1451" / "run.py"), str(self.home / "in"), str(self.run), *more], capture_output=True, text=True, check=False, env=self.env)
        assert "Traceback" not in r.stderr, r.stderr
        self.code, self.said = r.returncode, r.stdout + r.stderr
        return self.said

    def answer(self, folder: Path, **said) -> None:
        (folder / "answer.json").write_text(json.dumps({**TIMES, **said}))

    def sheets(self, not_yours=(), **changed) -> None:
        """Gate 1, with what differs on a floor under its name."""
        floors = [{"name": f, "file": FILES[f], "page": 1, "box_mm": h.BOX, "number": f"P-10{n}", "schedules": [{"file": "doors.pdf", "page": 1}], **changed.get(f, {})} for n, f in enumerate(self.floors, 1)]
        self.answer(self.run / "gate1", floors=floors, not_yours=list(not_yours), set_up=TIMES)

    def open(self, gate: int) -> dict[str, Path]:
        """The questions of a gate with no answer yet, by their floor or their words."""
        out = {}
        for q in sorted((self.run / f"gate{gate}").rglob("question.json")):
            if not (q.parent / "answer.json").exists():
                got = json.loads(q.read_text())
                assert (q.parent / got["picture"]).stat().st_size > 1000
                out[got.get("floor") or got["text"]] = q.parent
        return out

    def yes(self) -> None:
        for folder in self.open(2).values():
            self.answer(folder, says="yes")

    def doubts(self, choice=lambda q: "unknown") -> list[dict]:
        """Every doubt of gate 3 answered as it comes, till there is a draft."""
        out = []
        while self.go() and (left := self.open(3)):
            (folder,) = left.values()
            out.append(json.loads((folder / "question.json").read_text()))
            self.answer(folder, choice=choice(out[-1]))
            assert len(out) <= 10
        return out

    @property
    def asked(self) -> list[tuple[str, str]]:
        return h.asked(self.ai)

    def draft(self) -> dict:
        """The workbook as a person opens it: its lines, what is not measured, and the words of the first sheet."""
        path, = (self.run / "draft").glob("*.xlsx")
        book = openpyxl.load_workbook(path)
        rows = [[c.value for c in r] for r in book["Draft take-off"].iter_rows(min_row=4)]
        return {"lines": [r for r in rows if r[1]], "missing": [[c.value for c in r] for r in book["Not measured"].iter_rows(min_row=4)],
                "first": "\n".join(str(r[0].value) for r in book["Read me first"].iter_rows())}


def test_one_floor_goes_from_its_pdf_to_the_draft_with_a_stop_at_each_gate(tmp_path):
    job = Job(tmp_path)
    assert "gate 1" in job.go().lower() and job.asked == []
    job.sheets()
    job.go()
    assert list(job.open(2)) == ["Ground floor"] and [s for _, s in job.asked] == ["trace", "names", "rooms", "doors"]
    look = json.loads((job.open(2)["Ground floor"] / "question.json").read_text())
    assert (look["scale"], look["printed_m"], look["measured_m"]) == (50, 8.6, pytest.approx(8.6, abs=0.01))
    calls = len(job.asked)
    job.yes()
    asked = job.doubts()
    assert asked[0]["text"] == "Is all of this new work?" and "Is the ceiling flat here?" in [q["text"] for q in asked]
    got = job.draft()
    assert {(r[2], round(r[3], 2)) for r in got["lines"]} >= {("Floor, area to finish: Kitchen", 30.0), ("Floor, area to finish: Study", 17.4), ("Ceiling, area: total of the storey", 47.4), ("Inside walls, length: 60 to 120 mm thick", 6.0)}
    assert sum(r[3] for r in got["lines"] if r[2].startswith("Inside door")) == 1
    assert len(job.asked) == calls                            # every stop, and going on, asked the AI nothing
    assert "read once" in got["first"]

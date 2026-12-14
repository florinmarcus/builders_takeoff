"""The live page in a headless browser (ADR 0071; production/README.md rule 2). Opt-in: pytest -m ui.

Needs node with playwright (cloud sessions have both). The round trip has no hand step: the run (evals.grill human)
writes the trace in a fake ~/Take-offs, the real page reads it, the scripted customer answers on the page, and the
run reads the answers back from answers.jsonl.
"""
import base64
import functools
import http.server
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from evals import grill as G
from extract import trace

pytestmark = pytest.mark.ui
REPO = Path(__file__).resolve().parents[1]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
HOUSE = {"questions": [], "assumptions": [],
         "quantities": [{"id": "gf_ceil", "what": "GF ceilings", "unit": "m2", "value": 98.0, "refs": ["P001:d4"]}]}


def node(script: str, arg: str, timeout: int) -> subprocess.CompletedProcess:
    exe = shutil.which("node")
    assert exe, "node is needed for pytest -m ui"
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    env = os.environ | ({"NODE_PATH": root} if root else {})   # playwright installed globally is found
    return subprocess.run([exe, str(REPO / "tests" / "ui" / script), arg], capture_output=True, text=True,
                          timeout=timeout, env=env)


def test_the_page_passes_its_ui_checks():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(REPO))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: handler(*a))
    srv.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        r = node("suite.js", f"http://127.0.0.1:{srv.server_port}/tests/ui/live_view.html", 180)
    finally:
        srv.shutdown()
    assert r.returncode == 0 and r.stdout.startswith("PASS"), r.stdout + r.stderr


def test_a_question_round_trip_with_no_hand_step(tmp_path):
    home = tmp_path / "home"
    job = home / "Take-offs" / "J1"
    job.mkdir(parents=True)
    pages = tmp_path / "pages" / "P001"
    pages.mkdir(parents=True)
    (pages / "overview.png").write_bytes(PNG)
    (job / "job.json").write_text(json.dumps({"name": "Test house", "intro": "A 2-storey house."}), encoding="utf-8")
    trace.event(job, "draft", 70, "Draft take-off: 2 lines")
    got = {}

    def run():                                                   # the run's side, as evals.live drives it
        person = G.human(HOUSE, tmp_path / "pages", job)
        got[1] = person(1, {"question": "Ceilings GF only, 98 m2. Whole house?", "recommended": "Yes",
                            "targets": ["gf_ceil"]}, 2, "A 2-storey house.")
        got[2] = person(2, {"question": "Is the garage boarded too?", "recommended": "Yes", "targets": []}, 2)
        (job / "takeoff.csv").write_text("section,description,quantity,unit,was,answer\n"
                                         "Ceilings,Plasterboard to ceilings,230,m2,98,\n"
                                         "Floors,Screed 65 mm,212.6,m2,,\n", encoding="utf-8")
        trace.event(job, "takeoff", 100, "Take-off ready: 2 lines, 1 changed", state="done")

    th = threading.Thread(target=run, daemon=True)
    th.start()
    r = node("roundtrip.js", str(home), 120)
    th.join(10)
    assert r.returncode == 0, r.stdout + r.stderr
    seen = json.loads(r.stdout.strip().splitlines()[-1])
    assert got == {1: "Yes", 2: "No, about 230 m2 with the garage"}
    lines = [json.loads(x) for x in (job / trace.ANSWERS).read_text(encoding="utf-8").splitlines()]
    assert [trace.answer_problems(a) for a in lines] == [[], []] and [a["q"] for a in lines] == [1, 2]
    assert seen["asked"][0].startswith("Question 1") and seen["asked"][1].startswith("Question 2")
    assert seen["img"] == "data:image/png;base64,"           # the drawing piece came from q1.png in the folder
    assert seen["rows"] == 2 and seen["was"] == "was 98" and seen["errors"] == []

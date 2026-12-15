"""Technical golden set, W1.91: the sheets the symbols step counts on (cause K29; tech-golden.md, golden bug register;
ADR 0066, ADR 0084). An invented scrapbook and transcripts: sheet titles, room names and legend words only; no
firm's text, no model.

K29  `route.symbol_refs` picked sheets by the words electric/lighting/power/socket and kept the first 6: a ground
     floor sheet titled "M&E ground floor", "Mechanical services" and AV / data plans were never counted, and on a
     job with more services sheets the limit cut the rest silently; a storey's electrics were never counted.
"""
import json

import pytest

from extract import route
from extract import symbol_sheets as S

pytestmark = [pytest.mark.techgolden]


def _e(ref, title, shows=None, takeoff="yes", drawing=True):
    return {"ref": ref, "drawing": drawing, "takeoff": takeoff, "title": title, "shows": shows, "kind": "plan"}


def _transcript(out, ref, kind="plan", rooms=(), views=(), tables=()):
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    body = {"kind": kind, "title": ref, "views": [{"id": f"v{i}", "what": w} for i, w in enumerate(views, 1)],
            "rooms": [{"name": n, "view": "v1"} for n in rooms], "tables": list(tables)}
    (out / "transcripts" / f"{ref}.md").write_text(f"---\nref: \"{ref}\"\n---\n```json\n{json.dumps(body)}\n```\n",
                                                  encoding="utf-8")


# ------------------------------------------------------------------- 1. every common form of a services title
SCRAPBOOK = [_e("P1", "Ground floor plan"), _e("P2", "First floor plan"),
             _e("P3", "M&E ground floor"), _e("P4", "Electrical first floor"), _e("P5", "Mechanical services"),
             _e("P6", "AV GA plan second floor"), _e("P7", "Sections"), _e("P8", "M + E layout"),
             _e("P9", "Data and Wi-Fi layout"), _e("P10", "Underfloor heating and plumbing")]


def test_w191_m_and_e_mechanical_and_av_sheets_are_picked():
    got = route.symbol_refs(SCRAPBOOK)
    assert {"P3", "P4", "P5", "P6", "P8", "P9", "P10"} <= set(got)


def test_w191_control_plain_plans_and_sections_are_not_picked():
    assert not {"P1", "P2", "P7"} & set(route.symbol_refs(SCRAPBOOK))


def test_w191_a_services_word_in_the_summary_still_picks_and_a_sheet_not_transcribed_never():
    e = [_e("P1", "Plan", shows="small power and sockets"), _e("P2", "Lighting chart", takeoff="no"),
         _e("P3", "Electrical specification", drawing=False)]
    assert route.symbol_refs(e) == ["P1"]


# ------------------------------------------------------------------- 2. a services key on an unnamed sheet
def test_w191_a_sheet_whose_transcript_holds_a_services_key_is_picked(tmp_path):
    e = [_e("P1", "Ground floor layout"), _e("P2", "Ground floor plan")]
    _transcript(tmp_path, "P1", tables=[{"title": "Legend", "columns": ["Symbol", "Description"],
                                         "rows": [["S2", "Twin socket"], ["DL", "Downlight"], ["SD", "Smoke detector"]]}])
    _transcript(tmp_path, "P2", tables=[{"title": "Door schedule", "columns": ["No", "Size"],
                                         "rows": [["D1", "926 x 2070"], ["D2", "826 x 2070"]]}])
    res = S.pick(e, tmp_path)
    assert [(p["ref"], p["why"]) for p in res["picked"]] == [("P1", "key")]


def test_w191_control_a_wall_type_key_picks_nothing(tmp_path):
    e = [_e("P1", "Ground floor plan")]
    _transcript(tmp_path, "P1", tables=[{"title": "Wall key", "rows": [["W1", "100 block"], ["W2", "70 stud"]]}])
    assert S.pick(e, tmp_path)["picked"] == []


# ------------------------------------------------------------------- 3. no silent cut
def test_w191_eight_services_sheets_are_all_counted_none_cut():
    e = [_e(f"P{i}", f"Electrical layout sheet {i}") for i in range(1, 9)] + [_e("P9", "Mechanical services")]
    assert route.symbol_refs(e) == [f"P{i}" for i in range(1, 10)]


# ------------------------------------------------------------------- 4. a storey with rooms and no services sheet
def _three_storeys(tmp_path, services):
    e = [_e("P1", "Ground floor plan"), _e("P2", "First floor plan"), _e("P3", "Second floor plan")] + services
    _transcript(tmp_path, "P1", rooms=["KITCHEN", "LIVING"], views=["Proposed ground floor plan"])
    _transcript(tmp_path, "P2", rooms=["BEDROOM 1", "BATHROOM"], views=["Proposed first floor plan"])
    _transcript(tmp_path, "P3", rooms=["BEDROOM 3", "STUDY"], views=["Proposed second floor plan"])
    for s in services:
        _transcript(tmp_path, s["ref"])
    return e


def test_w191_a_storey_with_rooms_and_no_services_sheet_is_a_problem(tmp_path):
    e = _three_storeys(tmp_path, [_e("P4", "Electrical ground floor"), _e("P5", "Electrical first floor")])
    res = S.pick(e, tmp_path)
    assert [p["ref"] for p in res["picked"]] == ["P4", "P5"]
    assert len(res["problems"]) == 1 and res["problems"][0].startswith("storey sf draws rooms (sheets P3)")


def test_w191_control_every_storey_named_by_a_services_sheet_is_quiet(tmp_path):
    e = _three_storeys(tmp_path, [_e("P4", "M&E ground floor"), _e("P5", "Electrical first floor"),
                                  _e("P6", "AV GA second floor")])
    assert S.pick(e, tmp_path)["problems"] == []


def test_w191_control_a_job_with_no_services_sheet_has_no_problem(tmp_path):
    assert S.pick(_three_storeys(tmp_path, []), tmp_path) == {"schema": "symbol_sheets.v1", "picked": [],
                                                              "problems": []}


def test_w191_the_route_writes_the_pick_and_logs_each_problem(tmp_path):
    e = _three_storeys(tmp_path, [_e("P4", "Electrical ground floor")])
    log = tmp_path / "route.log"
    probs = route.symbol_sheet_problems(tmp_path, e, log)
    saved = json.loads((tmp_path / S.FILE).read_text(encoding="utf-8"))
    assert saved["problems"] == probs and len(probs) == 2           # ff and sf
    assert log.read_text(encoding="utf-8").count("# symbols problem: ") == 2

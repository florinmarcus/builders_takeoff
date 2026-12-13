"""Wall runs, linings and room perimeters on a made-up 1:50 plan (paper mm; 1 paper mm = 50 real mm)."""
from extract import wallruns as W

S = 50
k = 1 / S * 1000          # paper mm per real metre (20)


def rect(x0, y0, x1, y1):
    return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


def plan():
    """A 8 x 4 m inside, 300 mm external walls; a 100 mm stud partition at x = 4 m with a 900 mm door gap;
    plasterboard drawn on both partition faces. Two rooms of 4 x 4 m (less half the partition each)."""
    t, p = 0.3 * k, 0.1 * k
    ext = rect(0, 0, 8 * k + 2 * t, 4 * k + 2 * t) + rect(t, t, 8 * k + t, 4 * k + t)
    xa, xb = t + 4 * k - p / 2, t + 4 * k + p / 2
    gap0, gap1 = t + 1.0 * k, t + 1.9 * k
    stud = [(xa, t, xa, gap0), (xb, t, xb, gap0), (xa, gap1, xa, 4 * k + t), (xb, gap1, xb, 4 * k + t)]
    board = [(xa - 0.0125 * k, t, xa - 0.0125 * k, gap0), (xb + 0.0125 * k, t, xb + 0.0125 * k, gap0),
             (xa - 0.0125 * k, gap1, xa - 0.0125 * k, 4 * k + t), (xb + 0.0125 * k, gap1, xb + 0.0125 * k, 4 * k + t)]
    door = [(xa, gap0, xb, gap0), (xa, gap1, xb, gap1)]
    return {"Brickwork": ext, "P Timber": stud, "P Plasterboard": board, "Door": door, "Furniture": rect(50, 50, 60, 60)}


def test_layers_are_grouped_by_their_names():
    g = W.layer_groups(["Brickwork", "P Timber", "P Plasterboard", "12.5mm Soundbloc", "Door", "Window",
                        "P Insulation", "Titlesheet", "Furniture", "-"])
    assert g == {"structure": ["Brickwork", "P Timber"], "board": ["12.5mm Soundbloc", "P Plasterboard"],
                 "opening": ["Door", "Window"]}


def test_a_partition_with_a_door_is_one_internal_run_less_the_door_way():
    r = W.measure(plan(), S)
    assert r["internal_wall_m"] == round(4.0 - 0.9, 2)
    cls = {(x["side"], x["class"]) for x in r["wall_runs"]}
    assert ("internal", "up to 110") in cls and ("external", "over 250") in cls
    assert 23.0 <= r["external_wall_m"] <= 25.5           # centre line round 8.3 x 4.3: 25.2, corners overlap


def test_linings_count_each_lined_face_once():
    r = W.measure(plan(), S)
    assert r["lining_face_m"] == round(2 * (4.0 - 0.9), 2)


def test_the_door_way_is_closed_so_two_rooms_with_their_perimeters():
    r = W.measure(plan(), S)
    assert len(r["rooms"]) == 2
    for room in r["rooms"]:
        assert 15.0 <= room["area_m2"] <= 16.2                # 3.95 x 4 = 15.8
        assert 15.4 <= room["perimeter_m"] <= 16.4            # 2 x (3.95 + 4) = 15.9
    assert 31 <= r["room_perimeter_m"] <= 32.6


def test_no_structure_layer_is_a_question_not_a_figure():
    r = W.measure({"Furniture": rect(0, 0, 10, 10)}, S)
    assert "question" in r and "internal_wall_m" not in r


def test_door_widths_come_off_the_skirting_from_the_schedule_rows():
    rows = {"schedules": [{"id": "sch1", "title": "Internal Door Schedule"},
                          {"id": "sch2", "title": "External Door Schedule"},
                          {"id": "sch3", "title": "Window Schedule"}],
            "rows": [{"schedule": "sch1", "storey": "ff", "cells": {"size": "926 x 2040"}},
                     {"schedule": "sch1", "storey": "ff", "cells": {"size": "826x2040"}},
                     {"schedule": "sch1", "storey": "ff", "cells": {"size": "tbc"}},
                     {"schedule": "sch1", "storey": "gf", "cells": {"size": "926 x 2040"}},
                     {"schedule": "sch2", "storey": "ff", "cells": {"size": "1010 x 2100"}},
                     {"schedule": "sch3", "storey": "ff", "cells": {"size": "1200 x 1050"}}]}
    d = W.door_widths(rows, "ff")
    assert (d["doors"], d["unknown_width"]) == (4, 1)
    assert d["deduct_m"] == round(2 * (0.926 + 0.826) + 1.010, 2)


def test_a_twin_frame_drawn_as_four_lines_is_one_wall():
    # two 89 mm studs with a 50 mm gap: lines at 0, 89, 139, 228 mm, 3 m long
    xs = [0, 89, 139, 228]
    segs = [(100 + x / S, 100, 100 + x / S, 100 + 3000 / S) for x in xs]
    runs = W.pair_runs(segs, S)
    assert len(runs) == 1 and abs(runs[0]["length_m"] - 3.0) < 0.01 and runs[0]["class"] == "160 to 250"


def test_a_balcony_is_left_out_of_the_room_totals():
    p = plan()
    r = W.measure(p, S, words=[(0.3 * 20 + 20, 0.3 * 20 + 20, "Balcony")])
    assert sum(x["open_air"] for x in r["rooms"]) == 1
    assert 15.4 <= r["room_perimeter_m"] <= 16.4


def test_services_titles_are_not_measured():
    assert W.SERVICES.search("ME SF") and W.SERVICES.search("M&E First Floor") and W.SERVICES.search("Lighting Layout")
    assert not W.SERVICES.search("FF") and not W.SERVICES.search("Proposed First Floor Plan")


def test_a_very_big_room_is_a_doubt():
    big = {"Brickwork": rect(0, 0, 12 * k, 8 * k) + rect(6, 6, 12 * k - 6, 8 * k - 6)}
    r = W.measure(big, S)
    assert r["rooms"][0]["area_m2"] > 60 and "doubt" in r
    assert "doubt" not in W.measure(plan(), S)


def test_one_sheet_per_storey_a_ga_first():
    sh = {"P1": {"title": "First Floor Plan (Proposed)", "storey": "ff", "internal_wall_m": 80, "room_perimeter_m": 9},
          "P2": {"title": "First Floor GA", "storey": "ff", "internal_wall_m": 70, "room_perimeter_m": 9},
          "P3": {"title": "Finishes Layout", "storey": None, "internal_wall_m": 0, "room_perimeter_m": 0}}
    W.pick_per_storey(sh)
    assert "question" not in sh["P2"] and "P2 is used" in sh["P1"]["question"] and "question" in sh["P3"]

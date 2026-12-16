"""Stage 1, step 1 of the full-circle test (ADR 0094; Florin, 16 Dec: option b, as a test, red first).

Every room, wall, door and window a storey holds in the BIM model is on that storey's floor plan: solid if the
1.2 m cut passes through it, dashed if it is above the cut. The answer key is read from the BIM model itself.

Input: the public Duplex Apartment model (buildingSMART community sample files, CC BY 4.0, "BSI (2020) Duplex
Apartment Test Files, buildingSMART International"), fetched at test time from a pinned commit and checked by
sha256; cached outside git (BT_BIM_CACHE, default ~/.cache/builders-takeoff/bim). Not committed: 2.4 MB, and IFC
files are firm data by default (`*.ifc` is ignored).

Run on demand: `uv sync --group bim`, then `uv run pytest -m bim`.
"""
import hashlib
import os
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.bim

DUPLEX_URL = ("https://media.githubusercontent.com/media/buildingsmart-community/Community-Sample-Test-Files/"
              "9246c02f479e39f928ce11545f89c9b53023a932/IFC%202.3.0.1%20(IFC%202x3)/Duplex%20Apartment/"
              "Duplex_A_20110907.ifc")
DUPLEX_SHA256 = "b347a2c8aa8fff6db896a4417a9c50c22ac0ccd7c5cfc22b99b8d29336c606ed"
KINDS = ("IfcSpace", "IfcWall", "IfcDoor", "IfcWindow")
# The key's size, read once from the model by hand-run code (16 Dec): pins the answer key itself.
KEY_SIZE = {"Level 1": {"IfcSpace": 10, "IfcWall": 21, "IfcDoor": 8, "IfcWindow": 4},
            "Level 2": {"IfcSpace": 10, "IfcWall": 25, "IfcDoor": 8, "IfcWindow": 18}}


@pytest.fixture(scope="module")
def duplex():
    ifcopenshell = pytest.importorskip("ifcopenshell")
    cache = Path(os.environ.get("BT_BIM_CACHE", Path.home() / ".cache" / "builders-takeoff" / "bim"))
    path = cache / f"duplex-{DUPLEX_SHA256[:12]}.ifc"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(DUPLEX_URL, timeout=120) as r:
            data = r.read()
        assert hashlib.sha256(data).hexdigest() == DUPLEX_SHA256, "Duplex file changed at its pinned URL"
        path.write_bytes(data)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == DUPLEX_SHA256
    return ifcopenshell.open(str(path))


def answer_key(model):
    """{storey name: {kind: {GlobalId: name}}}: what each storey holds, by containment in the BIM model."""
    import ifcopenshell.util.element as ue
    key = {}
    for s in model.by_type("IfcBuildingStorey"):
        if s.Name in KEY_SIZE:
            held = ue.get_decomposition(s)
            key[s.Name] = {k: {e.GlobalId: e.Name for e in held if e.is_a(k)} for k in KINDS}
    return key


def test_answer_key_is_the_one_we_pinned(duplex):
    key = answer_key(duplex)
    assert {s: {k: len(v) for k, v in kinds.items()} for s, kinds in key.items()} == KEY_SIZE


def test_every_room_wall_door_window_is_on_its_storeys_plan(duplex):
    from bim.plans import storey_plans
    plans = {p.storey: p for p in storey_plans(duplex).values()}
    missing = []
    for storey, kinds in answer_key(duplex).items():
        plan = plans[storey]
        for kind, objs in kinds.items():
            missing += [f"{storey} {kind} {name}" for guid, name in objs.items() if guid not in plan.shown]
    assert not missing, f"{len(missing)} not on their storey's plan:\n" + "\n".join(missing)


CUT_M = 1.2
ABOVE_SIZE = {"Level 1": 6, "Level 2": 8}   # walls and doors wholly above the cut, by geometry (16 Dec): pins the key


def above_key(model):
    """{storey name: {GlobalId}}: rooms, walls, doors, windows of the storey whose body lies wholly above the cut."""
    import ifcopenshell.geom as geom
    import ifcopenshell.util.shape as us
    settings = geom.settings()
    settings.set("use-world-coords", True)
    storeys = {s.Name: s for s in model.by_type("IfcBuildingStorey")}
    out = {}
    for name, kinds in answer_key(model).items():
        cut = float(storeys[name].Elevation) + CUT_M
        out[name] = {g for objs in kinds.values() for g in objs
                     if us.get_bottom_elevation(geom.create_shape(settings, model.by_guid(g)).geometry) >= cut}
    return out


def test_above_key_is_the_one_we_pinned(duplex):
    assert {s: len(v) for s, v in above_key(duplex).items()} == ABOVE_SIZE


def test_objects_above_the_cut_are_dashed(duplex):
    from bim.plans import storey_plans, SVG, IFC_NS
    plans = {p.storey: p for p in storey_plans(duplex).values()}
    wrong = []
    for storey, guids in above_key(duplex).items():
        groups = {g.get(IFC_NS + "guid"): g for g in plans[storey].svg.iter(SVG + "g") if g.get(IFC_NS + "guid")}
        for guid in guids:
            g = groups.get(guid)
            dashed = (g is not None and plans[storey].shown.get(guid) == "above"
                      and "above" in (g.get("class") or "").split()
                      and all(p.get("stroke-dasharray") for p in g.iter(SVG + "path")))
            if not dashed:
                wrong.append(f"{storey} {guid}")
    assert not wrong, f"{len(wrong)} objects above the cut not drawn dashed: {wrong}"


def test_cut_objects_are_solid(duplex):
    from bim.plans import storey_plans, SVG, IFC_NS
    for plan in storey_plans(duplex).values():
        for g in plan.svg.iter(SVG + "g"):
            if plan.shown.get(g.get(IFC_NS + "guid")) == "cut":
                assert not any(p.get("stroke-dasharray") for p in g.iter(SVG + "path"))


def test_rooms_carry_their_number(duplex):
    from bim.plans import storey_plans, SVG
    plans = {p.storey: p for p in storey_plans(duplex).values()}
    for storey, kinds in answer_key(duplex).items():
        words = " ".join("".join(t.itertext()) for t in plans[storey].svg.iter(SVG + "text"))
        assert [n for n in kinds["IfcSpace"].values() if n not in words] == []


def test_our_outlines_land_where_ifcopenshell_draws(duplex):
    """Placement check: our outline of each wall IfcOpenShell cuts has the same paper extent as its drawing, 1 mm."""
    import json
    import re
    import ifcopenshell.geom as geom
    from bim.plans import storey_plans, outline, to_paper, SVG, IFC_NS
    num = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
    settings = geom.settings()
    settings.set("use-world-coords", True)
    gaps = []
    for plan in storey_plans(duplex).values():
        matrix = json.loads(plan.svg.get(IFC_NS + "matrix3"))
        for g in plan.svg.iter(SVG + "g"):
            cls = (g.get("class") or "").split()
            if "cut" not in cls or not any(c.startswith("IfcWall") for c in cls):
                continue
            nums = [float(x) for p in g.iter(SVG + "path") for x in num.findall(p.get("d"))]
            ours = to_paper(matrix, outline(duplex, g.get(IFC_NS + "guid"), settings)[0])
            xs, ys = nums[0::2], nums[1::2]
            ox, oy = [x for x, _ in ours], [y for _, y in ours]
            gaps.append(max(abs(min(xs) - min(ox)), abs(max(xs) - max(ox)),
                            abs(min(ys) - min(oy)), abs(max(ys) - max(oy))))
    assert len(gaps) >= 30 and max(gaps) <= 1.0, (len(gaps), sorted(gaps)[-5:])


def test_sheet_is_a1_with_title_scale_bar_and_every_room_label(duplex):
    """Stage 1 step 2: the storey's A1 sheet carries its title, the printed scale, a 0-5 m bar, every room number."""
    import xml.etree.ElementTree as ET
    from bim.plans import storey_plans, SVG
    from bim.sheets import sheet
    plans = {p.storey: p for p in storey_plans(duplex).values()}
    for storey, kinds in answer_key(duplex).items():
        root = ET.fromstring(sheet(plans[storey]))
        assert (root.get("width"), root.get("height")) == ("841mm", "594mm")
        words = " ".join("".join(t.itertext()) for t in root.iter(SVG + "text"))
        assert f"{storey.upper()} FLOOR PLAN" in words and "SCALE 1:100 @ A1" in words
        assert all(str(i) in words for i in range(6))
        assert [n for n in kinds["IfcSpace"].values() if n not in words] == []


def test_sheet_key_places_every_object_of_the_storey(duplex):
    from bim.plans import storey_plans
    from bim.sheets import sheet_key
    for plan in storey_plans(duplex).values():
        if plan.storey in KEY_SIZE:
            key = sheet_key(duplex, plan)
            counts = {k: sum(1 for o in key if o.kind == k) for k in KINDS}
            assert counts == KEY_SIZE[plan.storey]
            assert all(o.at for o in key if o.kind == "IfcSpace")
            assert all(o.area_m2 and o.area_m2 > 0 for o in key if o.kind == "IfcSpace")

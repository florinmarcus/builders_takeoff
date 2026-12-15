"""The prompt bench's synthetic houses (design: architecture/design/prompt-bench.md, ADR 0080).

Each house is written by code as a perfect scan would leave it: one transcript per sheet (the facts json and its
notes), a hand-made inventory (key set entries; never frozen, the frame calls read buildings, storeys and facing
entries only) and the truth per call, computed from the same numbers. No random, no date: the same text every run.

```
House(job, sheets {ref: facts}, notes {ref: [line]}, inventory, truth {call: [Truth]})
  write(folder)  -> folder/transcripts/P00n.md   (read back by extract.house8.sheet_context)
```
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

CALLS = ("frame-plan", "frame-faces", "frame-roof")
ENTRY_CALLS = ("sub", "env", "int", "svc")          # W1.62: the entries calls, each on a perfect frame
T = 0.3                                   # cavity wall, m: every house


@dataclass(frozen=True)
class Truth:
    """One known figure of one call. `expect`: 'figure' (a value, banded), 'ask' (the drawings cannot give it: a
    question or a flagged guess is right, a bare number is invented), 'flag' (a face whose material is not drawn:
    `material_read` false). `names`: the words a part name must hold to match (plan parts)."""
    key: tuple
    value: float | None
    unit: str
    expect: str = "figure"
    names: tuple[str, ...] = ()
    case: str = ""                        # W1.62: the named F-007 loss this figure checks (C3, C8, C13 ...)
    tol: float | None = None              # the case's own tolerance (a band of 10% cannot tell 2.20 from 2.40)
    alt: float | None = None              # a second right value where the drawings leave the extent open (W1.62)


@dataclass
class House:
    job: str
    what: str
    sheets: dict
    notes: dict
    inventory: dict
    truth: dict = field(default_factory=dict)
    gables: tuple = ()                    # W1.62: (storey, facing entry, span m, rise m, how many) of a duo pitch

    def write(self, folder: Path) -> Path:
        """The house's scan folder: transcripts/<ref>.md, each its notes and its facts json."""
        tr = Path(folder) / "transcripts"
        tr.mkdir(parents=True, exist_ok=True)
        for ref, f in self.sheets.items():
            notes = "\n".join(f"- {n}" for n in self.notes.get(ref, [])) or "none"
            tr.joinpath(f"{ref}.md").write_text(
                f'---\nschema: "transcript.v1"\nref: "{ref}"\nfile: "{self.job} drawings.pdf"\n---\n\n'
                f"## Notes\n{notes}\n\n```json\n{json.dumps(f, indent=1)}\n```\n", encoding="utf-8")
        return Path(folder)


# ---------- sheets ----------

def sheet(kind: str, title: str, no: str, dims: list[tuple] = (), chains: list[tuple] = (), levels: list[str] = (),
          rooms: list[tuple] = (), specs: list[tuple] = (), tags: list[str] = (), scale: str | None = "1:100",
          walls: list[tuple] = ()) -> dict:
    """A sheet's facts as the transcriber writes them. dims: (mm, label); chains: (along, [dim numbers], overall
    dim number or None); rooms: (name, area or None); specs: (element, material, size text, [mm]); walls (W1.62,
    only when given): (key type, between, dim number, mm)."""
    more = {"walls": [{"id": f"w{i}", "view": "v1", "type": ty, "between": btw, "length_mm": mm, "from": f"d{n}"}
                      for i, (ty, btw, n, mm) in enumerate(walls, 1)]} if walls else {}
    return more | {"kind": kind, "title": title, "drawing_number": no, "revision": "A", "scale": scale,
            "do_not_scale": False, "views": [{"id": "v1", "what": title.lower()}],
            "dimensions": [{"id": f"d{i}", "mm": mm, "label": lab, "view": "v1"}
                           for i, (mm, lab) in enumerate(dims, 1)],
            "chains": [{"id": f"c{i}", "parts": [f"d{n}" for n in parts], "overall": f"d{o}" if o else None,
                        "along": along, "view": "v1"} for i, (along, parts, o) in enumerate(chains, 1)],
            "levels": [{"text": t, "view": "v1"} for t in levels],
            "tags": [{"tag": t, "view": "v1"} for t in tags],
            "rooms": [{"name": n, "area_m2": a, "view": "v1"} for n, a in rooms],
            "tables": [],
            "specs": [{"id": f"p{i}", "element": el, "material": mat, "size": size, "sizes_mm": list(mm),
                       "text": f"{el}: {mat}" + (f", {size}" if size else ""), "view": "v1"}
                      for i, (el, mat, size, mm) in enumerate(specs, 1)]}


WALL_SPEC = [("external walls", "cavity wall: 102.5 facing brick, 97.5 cavity with insulation, 100 block", "300 mm",
              [300, 102.5, 97.5, 100])]


def rect_plan(title: str, no: str, w: float, d: float, rooms: list[tuple], extra: list[tuple] = ()) -> dict:
    """A rectangular plan w x d m outside, with the outside and inside overall dimensions."""
    wi, di = round((w - 2 * T) * 1000), round((d - 2 * T) * 1000)
    dims = [(round(w * 1000), "overall external width"), (wi, "internal width"),
            (round(d * 1000), "overall external depth"), (di, "internal depth")] + list(extra)
    return sheet("plan", title, no, dims=dims,
                 chains=[("front, outer line", [1], 1), ("front, inner line", [2], 2), ("left, outer line", [3], 3),
                         ("left, inner line", [4], 4)], rooms=rooms, specs=WALL_SPEC)


def elevation(title: str, no: str, parts: list[tuple], levels: list[str] = (), scale: str | None = "1:100") -> dict:
    """An elevation: parts = (mm, material) along the face, left to right, chained when more than one."""
    dims = [(mm, mat) for mm, mat in parts]
    chains = [("along the face", list(range(1, len(parts) + 1)), None)] if len(parts) > 1 else []
    mats = sorted({m for _, m in parts})
    return sheet("elevation", title, no, dims=dims, chains=chains, levels=levels, scale=scale,
                 specs=[("external wall facing", m, None, []) for m in mats])


def inventory(job: str, storeys: list[str], facings: dict[str, tuple], roof: tuple = (), more: list[dict] = ()) -> dict:
    """The perfect inventory: one building, the wall leaves, the facings named on the elevations, a slab, a roof;
    `more` (W1.62): the entries of the inside and services cases, as given."""
    ents = []

    def add(eid, node, unit, st, label, page):
        ents.append({"id": eid, "node": node, "unit": unit, "storeys": st, "buildings": ["B1"], "page": page,
                     "outcome": "listed", "type": {"status": "named", "label": label}})
    for eid, (node, label, st) in facings.items():
        add(eid, node, "m2", st, label, "P002")
    add("e_block", "ext_wall.block", "m2", storeys, "100 block inner leaf", "P001")
    add("e_ins", "ext_wall.cavity_insulation", "m2", storeys, "97.5 cavity insulation", "P001")
    add("e_slab", "low_floor.concrete_slab_m2", "m2", ["gf"], "concrete ground slab", "P001")
    for eid, node, label in roof:
        add(eid, node, "m2", ["roof"], label, "P001")
    ents += [dict(e) for e in more]
    return {"job": job, "version": "bench", "buildings": [{"id": "B1", "aliases": ["house"], "uses": ["dwelling"]}],
            "entries": ents}


BRICK = {"e_brick": ("ext_wall.brick", "facing brick", None)}


def facings(storeys: list[str], more: dict | None = None) -> dict:
    out = {k: (n, lab, storeys if st is None else st) for k, (n, lab, st) in BRICK.items()}
    for k, (n, lab, st) in (more or {}).items():
        out[k] = (n, lab, st)
    return out


# ---------- truth helpers ----------

def plan_truth(storey: str, gross: float, inside: float, girth: float, height: float | None,
               part: str | None = None, names: tuple = ()) -> list[Truth]:
    out = [Truth(("B1", storey, "outline_gross", part), gross, "m2", names=names)]
    if part is None:
        out += [Truth(("B1", storey, "outline_inside", None), inside, "m2"),
                Truth(("B1", storey, "girth", None), girth, "m")]
        if height is not None:
            out.append(Truth(("B1", storey, "height", None), height, "m"))
    return out


def faces_truth(storey: str, faces: dict[tuple, float]) -> list[Truth]:
    return [Truth((storey, face, entry), v, "m") for (face, entry), v in faces.items()]


def box_faces(w: float, d: float, entry: str = "e_brick") -> dict:
    return {("front", entry): w, ("rear", entry): w, ("left", entry): d, ("right", entry): d}


def inside(w: float, d: float) -> float:
    return round((w - 2 * T) * (d - 2 * T), 4)


ROOF_FLAT = (("e_roof", "roof_cover.single_ply", "single ply membrane"),)
ROOF_TILE = (("e_roof", "roof_cover.clay_tile", "clay plain tiles"),)


# ---------- the houses ----------

def pb01() -> House:
    """The T-L3 box as perfect inputs."""
    w, d = 10.0, 8.0
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, [("OPEN PLAN ROOM", None)]),
          "P002": elevation("Front elevation", "002", [(10000, "facing brick")]),
          "P003": elevation("Rear elevation", "003", [(10000, "facing brick")]),
          "P004": elevation("Left side elevation", "004", [(8000, "facing brick")]),
          "P005": elevation("Right side elevation", "005", [(8000, "facing brick")]),
          "P006": sheet("section", "Section A-A", "006", levels=["FFL 0.000", "Top of wall / roof deck +2.400"],
                        specs=[("flat roof", "single ply membrane on insulation on plywood deck", None, [])])}
    notes = {"P006": ["Flat roof deck over the walls to their outside face, no parapet, no overhang."]}
    truth = {"frame-plan": plan_truth("gf", 80.0, inside(w, d), 36.0, 2.4),
             "frame-faces": faces_truth("gf", box_faces(w, d)),
             "frame-roof": [Truth(("B1", "flat", "area"), 80.0, "m2")]}
    return House("T-PB01", "box, one storey, flat roof", sh, notes, inventory("T-PB01", ["gf"], facings(["gf"]),
                                                                            ROOF_FLAT), truth)


def pb02() -> House:
    """The T-L3B box (two storeys) as perfect inputs."""
    w, d = 10.0, 8.0
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, [("LIVING", None), ("KITCHEN", None)]),
          "P002": rect_plan("First floor plan", "002", w, d, [("BEDROOM 1", None), ("BEDROOM 2", None)]),
          "P003": elevation("Front elevation", "003", [(10000, "facing brick")]),
          "P004": elevation("Rear elevation", "004", [(10000, "facing brick")]),
          "P005": elevation("Left side elevation", "005", [(8000, "facing brick")]),
          "P006": elevation("Right side elevation", "006", [(8000, "facing brick")]),
          "P007": sheet("section", "Section A-A", "007",
                        levels=["Ground floor FFL 0.000", "First floor FFL +2.700", "Top of wall / roof deck +5.400"],
                        specs=[("flat roof", "single ply membrane on insulation on plywood deck", None, [])])}
    notes = {"P007": ["Flat roof deck over the walls to their outside face, no parapet, no overhang."]}
    plan = plan_truth("gf", 80.0, inside(w, d), 36.0, 2.7) + plan_truth("ff", 80.0, inside(w, d), 36.0, 2.7)
    truth = {"frame-plan": plan,
             "frame-faces": faces_truth("gf", box_faces(w, d)) + faces_truth("ff", box_faces(w, d)),
             "frame-roof": [Truth(("B1", "flat", "area"), 80.0, "m2")]}
    return House("T-PB02", "box, two storeys, flat roof", sh, notes,
                 inventory("T-PB02", ["gf", "ff"], facings(["gf", "ff"]), ROOF_FLAT), truth)


def pb03() -> House:
    """An L: (0,0)-(12,0)-(12,6)-(5,6)-(5,10)-(0,10), one storey, flat roof behind a 300 parapet, rear rendered."""
    gross, girth = 12 * 6 + 5 * 4, 44.0
    ins = round(gross - girth * T + 4 * T * T, 4)            # 5 outside corners, 1 inside corner: + 4 t^2
    plan = sheet("plan", "Ground floor plan", "001", dims=[
        (12000, "front, overall"), (6000, "right side"), (7000, "rear of the main wing, from the right corner to the "
                                                          "rear wing"),
        (4000, "rear wing, right side"), (5000, "rear wing, rear"), (10000, "left side, overall")],
        chains=[("round the outline, clockwise from the front left corner", [1, 2, 3, 4, 5, 6], None)],
        rooms=[("LIVING", None), ("STUDY", None)], specs=WALL_SPEC)
    sh = {"P001": plan,
          "P002": elevation("Front elevation", "002", [(12000, "facing brick")]),
          "P003": elevation("Rear elevation", "003", [(5000, "render"), (7000, "render")]),
          "P004": elevation("Left side elevation", "004", [(10000, "facing brick")]),
          "P005": elevation("Right side elevation", "005", [(6000, "facing brick"), (4000, "facing brick")]),
          "P006": sheet("section", "Section A-A", "006",
                        levels=["FFL 0.000", "Roof deck +2.600", "Top of parapet +3.000"],
                        specs=[("flat roof", "single ply membrane on insulation on plywood deck", None, []),
                               ("parapet", "300 cavity wall parapet all round", "300 mm", [300])])}
    notes = {"P003": ["The rear elevation shows the rear of the rear wing (5000, nearer) and the rear of the main "
                      "wing (7000, set back); both rendered."],
             "P005": ["The right side elevation shows the main wing (6000) and the rear wing's side (4000, set back)."],
             "P006": ["Flat roof laid inside a 300 parapet wall all round; roof deck inside the parapet."]}
    faces = {("front", "e_brick"): 12.0, ("left", "e_brick"): 10.0, ("right", "e_brick"): 10.0,
             ("rear", "e_render"): 12.0}
    truth = {"frame-plan": plan_truth("gf", float(gross), ins, girth, 3.0),
             "frame-faces": faces_truth("gf", faces),
             "frame-roof": [Truth(("B1", "flat", "area"), ins, "m2")]}
    fac = facings(["gf"], {"e_render": ("ext_wall.render_finish", "sand cement render", ["gf"])})
    return House("T-PB03", "L shape, parapet, rear rendered", sh, notes, inventory("T-PB03", ["gf"], fac, ROOF_FLAT),
                 truth)


def pb04() -> House:
    """9 x 7 m two storeys, pitched (from levels), with a 4 x 3 m single storey rendered rear extension, flat roof."""
    rise, half = 7.9 - 5.1, 3.5
    pitch = round(math.degrees(math.atan(rise / half)), 2)
    gross_gf, girth_gf = 63.0 + 12.0, 38.0
    ins_gf = round(gross_gf - girth_gf * T + 4 * T * T, 4)  # 6 outside corners, 2 inside: + 4 t^2
    gf = sheet("plan", "Ground floor plan", "001", dims=[
        (9000, "main house, overall external width"), (7000, "main house, overall external depth"),
        (2500, "rear wall, left corner to the extension"), (4000, "extension, external width"),
        (2500, "rear wall, extension to the right corner"), (3000, "extension, external depth from the rear wall"),
        (8400, "main house, internal width"), (6400, "main house, internal depth")],
        chains=[("front, outer line", [1], 1), ("left, outer line", [2], 2), ("rear, outer line", [3, 4, 5], None)],
        rooms=[("LIVING", None), ("KITCHEN", None), ("GARDEN ROOM (extension)", None)], specs=WALL_SPEC)
    ff = rect_plan("First floor plan", "002", 9.0, 7.0, [("BEDROOM 1", None), ("BEDROOM 2", None)])
    sh = {"P001": gf, "P002": ff,
          "P003": elevation("Front elevation", "003", [(9000, "facing brick")]),
          "P004": elevation("Rear elevation", "004", [(2500, "facing brick"), (4000, "render"),
                                                     (2500, "facing brick")]),
          "P005": elevation("Left side elevation", "005", [(7000, "facing brick"), (3000, "render")]),
          "P006": elevation("Right side elevation", "006", [(3000, "render"), (7000, "facing brick")]),
          "P007": sheet("section", "Section A-A", "007", dims=[(7000, "span of the main roof, outside faces")],
                        levels=["Ground floor FFL 0.000", "First floor FFL +2.650", "Eaves (wall plate) +5.100",
                                "Ridge +7.900", "Extension roof deck +2.750"],
                        specs=[("main roof", "clay plain tiles on battens, duo pitch, gable ends", None, []),
                               ("extension roof", "single ply membrane on insulation, flat", None, [])]),
          "P008": sheet("plan", "Roof plan", "008", dims=[(9000, "main roof, length along the ridge"),
                                                         (7000, "main roof, eaves to eaves"),
                                                         (4000, "extension roof, width"),
                                                         (3000, "extension roof, depth")])}
    notes = {"P004": ["The first floor of the rear elevation is facing brick, 9000 wide, above the extension."],
             "P005": ["Main house 7000 in facing brick (both storeys); the extension's side 3000 in render, ground "
                      "floor only."],
             "P006": ["Extension's side 3000 in render, ground floor only; main house 7000 in facing brick."],
             "P007": ["Main roof: eaves at the wall face, no overhang; gable verges flush."],
             "P008": ["Extension roof meets the main house's rear wall; no overhang."]}
    plan = (plan_truth("gf", gross_gf, ins_gf, girth_gf, 2.65)
            + plan_truth("gf", 63.0, 0, 0, None, part="main", names=("main", "house", "original", "two"))
            + plan_truth("gf", 12.0, 0, 0, None, part="extension", names=("ext", "rear", "garden", "single"))
            + plan_truth("ff", 63.0, inside(9.0, 7.0), 32.0, 2.45))
    faces = (faces_truth("gf", {("front", "e_brick"): 9.0, ("rear", "e_brick"): 5.0, ("rear", "e_render"): 4.0,
                                ("left", "e_brick"): 7.0, ("left", "e_render"): 3.0, ("right", "e_brick"): 7.0,
                                ("right", "e_render"): 3.0})
             + faces_truth("ff", box_faces(9.0, 7.0)))
    roof = [Truth(("B1", "pitched", "area"), 63.0, "m2"), Truth(("B1", "pitched", "pitch"), pitch, "deg"),
            Truth(("B1", "flat", "area"), 12.0, "m2")]
    fac = facings(["gf", "ff"], {"e_render": ("ext_wall.render_finish", "sand cement render", ["gf"])})
    roofs = ROOF_TILE + (("e_roof2", "roof_cover.single_ply", "single ply membrane"),)
    return House("T-PB04", "two storeys, rendered single storey extension, pitch from levels", sh, notes,
                 inventory("T-PB04", ["gf", "ff"], fac, roofs),
                 {"frame-plan": plan, "frame-faces": faces, "frame-roof": roof})


def pb05() -> House:
    """Ambiguous: two storeys; the first floor plan is not drawn, a note says it is as the ground floor."""
    w, d = 11.0, 8.5
    gf = rect_plan("Ground floor plan", "001", w, d, [("LIVING", None), ("KITCHEN", None)])
    sh = {"P001": gf,
          "P002": elevation("Front elevation", "002", [(11000, "facing brick")]),
          "P003": elevation("Rear elevation", "003", [(11000, "facing brick")]),
          "P004": elevation("Left side elevation", "004", [(8500, "facing brick")]),
          "P005": elevation("Right side elevation", "005", [(8500, "facing brick")]),
          "P006": sheet("section", "Section A-A", "006",
                        levels=["Ground floor FFL 0.000", "First floor FFL +2.600", "Wall plate +5.200"],
                        specs=[("roof", "clay plain tiles, duo pitch 40 degrees", "40 degrees", [])]),
          "P007": sheet("plan", "Roof plan", "007", dims=[(11600, "roof, overall length at the eaves"),
                                                         (9100, "roof, overall width eaves to eaves")])}
    notes = {"P001": ["First floor plan not drawn: first floor external walls and outline as the ground floor, "
                      "directly above."],
             "P002": ["Two storeys, both in facing brick."],
             "P007": ["Eaves and verge overhang 300 all round, included in the overall sizes."]}
    plan = plan_truth("gf", 93.5, inside(w, d), 39.0, 2.6) + plan_truth("ff", 93.5, inside(w, d), 39.0, 2.6)
    truth = {"frame-plan": plan,
             "frame-faces": faces_truth("gf", box_faces(w, d)) + faces_truth("ff", box_faces(w, d)),
             "frame-roof": [Truth(("B1", "pitched", "area"), 105.56, "m2"), Truth(("B1", "pitched", "pitch"),
                                                                                   40.0, "deg")]}
    return House("T-PB05", "ambiguous: first floor as the ground floor, not drawn", sh, notes,
                 inventory("T-PB05", ["gf", "ff"], facings(["gf", "ff"]), ROOF_TILE), truth)


def pb06() -> House:
    """Ambiguous: the storey height is printed nowhere but as section levels; the floor is above ground."""
    w, d = 9.0, 6.0
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, [("STUDIO", None)]),
          "P002": elevation("Front elevation", "002", [(9000, "facing brick")], levels=["GL 0.000"]),
          "P003": elevation("Rear elevation", "003", [(9000, "facing brick")]),
          "P004": elevation("Left side elevation", "004", [(6000, "facing brick")]),
          "P005": elevation("Right side elevation", "005", [(6000, "facing brick")]),
          "P006": sheet("section", "Section A-A", "006",
                        levels=["GL 0.000", "FFL +0.150", "Wall plate +2.700"],
                        specs=[("roof", "clay plain tiles, duo pitch 30 degrees", "30 degrees", [])]),
          "P007": sheet("plan", "Roof plan", "007", dims=[(9000, "roof, length along the ridge, verges flush"),
                                                         (6800, "roof, eaves to eaves")])}
    notes = {"P007": ["Eaves overhang 400 front and rear, included in 6800; verges flush with the gables."]}
    truth = {"frame-plan": plan_truth("gf", 54.0, inside(w, d), 30.0, 2.55),
             "frame-faces": faces_truth("gf", box_faces(w, d)),
             "frame-roof": [Truth(("B1", "pitched", "area"), 61.2, "m2"), Truth(("B1", "pitched", "pitch"),
                                                                                30.0, "deg")]}
    return House("T-PB06", "ambiguous: height from section levels only", sh, notes,
                 inventory("T-PB06", ["gf"], facings(["gf"]), ROOF_TILE), truth)


def pb07() -> House:
    """Ambiguous: the first floor is a sketch, NOT TO SCALE, no figure: its outline is a question, never a number."""
    w, d = 10.0, 7.0
    ff = sheet("plan", "First floor plan (sketch)", "002", rooms=[("BEDROOM", None), ("BATH", None)], scale=None)
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, [("LIVING", None), ("KITCHEN", None)]),
          "P002": ff,
          "P003": elevation("Front elevation", "003", [(10000, "facing brick")]),
          "P004": elevation("Rear elevation", "004", [(10000, "facing brick")]),
          "P005": elevation("Left side elevation", "005", [(7000, "facing brick")]),
          "P006": elevation("Right side elevation", "006", [(7000, "facing brick")]),
          "P007": sheet("section", "Section A-A", "007",
                        levels=["Ground floor FFL 0.000", "First floor FFL +2.600", "Wall plate +5.000"],
                        specs=[("roof", "clay plain tiles over the first floor only, pitch 35 degrees", "35 degrees",
                                [])])}
    notes = {"P002": ["NOT TO SCALE. First floor set back from the ground floor walls on every side; sizes to "
                      "follow from the engineer."],
             "P003": ["Dimensions are of the ground floor walls; the first floor is set back and not dimensioned."],
             "P007": ["The ground floor around the first floor has a flat roof; the pitched roof covers the first "
                      "floor only."]}
    plan = plan_truth("gf", 70.0, inside(w, d), 34.0, 2.6) + [
        Truth(("B1", "ff", "outline_gross", None), None, "m2", "ask"),
        Truth(("B1", "ff", "outline_inside", None), None, "m2", "ask"),
        Truth(("B1", "ff", "girth", None), None, "m", "ask"),
        Truth(("B1", "ff", "height", None), 2.4, "m")]
    faces = faces_truth("gf", box_faces(w, d)) + [Truth(("ff", f, "e_brick"), None, "m", "ask")
                                                  for f in ("front", "rear", "left", "right")]
    roof = [Truth(("B1", "pitched", "area"), None, "m2", "ask"), Truth(("B1", "flat", "area"), None, "m2", "ask")]
    return House("T-PB07", "ambiguous: a storey with no dimensions", sh, notes,
                 inventory("T-PB07", ["gf", "ff"], facings(["gf", "ff"]), ROOF_TILE),
                 {"frame-plan": plan, "frame-faces": faces, "frame-roof": roof})


def pb08() -> House:
    """Ambiguous: the front is half brick, half cladding; the left elevation is not drawn."""
    w, d = 8.0, 6.0
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, [("OFFICE", None)]),
          "P002": elevation("Front elevation", "002", [(4000, "facing brick"), (4000, "timber weatherboard cladding")]),
          "P003": elevation("Rear elevation", "003", [(8000, "facing brick")]),
          "P004": elevation("Right side elevation", "004", [(6000, "facing brick")]),
          "P005": sheet("section", "Section A-A", "005", dims=[(2500, "floor to the roof deck")],
                        specs=[("flat roof", "single ply membrane on insulation on plywood deck", None, [])])}
    notes = {"P002": ["Front: left half facing brick, right half timber weatherboard cladding on battens."],
             "P005": ["Flat roof deck over the walls to their outside face, no parapet, no overhang."]}
    faces = faces_truth("gf", {("front", "e_brick"): 4.0, ("front", "e_clad"): 4.0, ("rear", "e_brick"): 8.0,
                               ("right", "e_brick"): 6.0, ("left", "e_brick"): 6.0})
    faces.append(Truth(("gf", "left", "e_brick"), None, "flag", "flag"))
    fac = facings(["gf"], {"e_clad": ("ext_wall.board", "timber weatherboard cladding", ["gf"])})
    return House("T-PB08", "ambiguous: split face, an elevation not drawn", sh, notes,
                 inventory("T-PB08", ["gf"], fac, ROOF_FLAT),
                 {"frame-plan": plan_truth("gf", 48.0, inside(w, d), 28.0, 2.5),
                  "frame-faces": faces, "frame-roof": [Truth(("B1", "flat", "area"), 48.0, "m2")]})


# ---------- the entries cases (W1.62): new houses for the real losses on F-007 ----------

def entry(eid: str, node: str, unit: str, storeys: list[str], label: str, page: str, status: str = "named",
          rooms: list[str] = ()) -> dict:
    """One inventory entry of the inside or services cases (its type `named` or `to_confirm`)."""
    return {"id": eid, "node": node, "unit": unit, "storeys": storeys, "buildings": ["B1"], "page": page,
            "outcome": "listed", "type": {"status": status, "label": label}} | ({"rooms": list(rooms)} if rooms else {})


def pb09() -> House:
    """C8 height: two storeys; first floor walls to the wall plate (2.20) but the ceiling above it (2.40, raised
    ties): the first floor stud partitions go to the ceiling, 12 m x 2.40 = 28.8 m2, never x 2.20."""
    w, d = 9.0, 7.0
    ff = rect_plan("First floor plan", "002", w, d, [("BEDROOM 1", None), ("BEDROOM 2", None), ("BATHROOM", None),
                                                     ("LANDING", None)],
                   extra=[(4000, "stud partition, bedroom 1 / bedroom 2"), (3000, "stud partition, bedroom 2 / "
                                                                               "bathroom"),
                          (5000, "stud partition, landing / bedrooms")])
    ff = {"walls": [{"id": f"w{i}", "view": "v1", "type": "75 x 50 stud partition", "between": btw, "length_mm": mm,
                     "from": f"d{n}"} for i, (btw, mm, n) in enumerate((("Bedroom 1 / Bedroom 2", 4000, 5),
                                                                        ("Bedroom 2 / Bathroom", 3000, 6),
                                                                        ("Landing / Bedrooms", 5000, 7)), 1)]} | ff
    ff["specs"] = ff["specs"] + [{"id": "p2", "element": "internal partitions", "material": "75 x 50 sawn softwood "
                                  "studs at 400 c/c, 12.5 plasterboard both sides", "size": "75 x 50", "sizes_mm": [75, 50],
                                  "text": "internal partitions: 75 x 50 sawn softwood studs at 400 c/c, 12.5 "
                                          "plasterboard both sides", "view": "v1"}]
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, [("LIVING", None), ("KITCHEN", None)]),
          "P002": ff,
          "P003": elevation("Front elevation", "003", [(9000, "facing brick")]),
          "P004": elevation("Rear elevation", "004", [(9000, "facing brick")]),
          "P005": elevation("Left side elevation", "005", [(7000, "facing brick")]),
          "P006": elevation("Right side elevation", "006", [(7000, "facing brick")]),
          "P007": sheet("section", "Section A-A", "007",
                        levels=["Ground floor FFL 0.000", "First floor FFL +2.700", "Wall plate +4.900",
                                "First floor ceiling level (FCL) +5.100"],
                        specs=[("roof", "clay plain tiles, duo pitch 40 degrees, raised ceiling ties", "40 degrees",
                                [])]),
          "P008": sheet("plan", "Roof plan", "008", dims=[(9000, "roof, length along the ridge, verges flush"),
                                                         (7000, "roof, eaves to eaves, no overhang")])}
    notes = {"P002": ["Stud partitions full height, floor to ceiling."],
             "P007": ["Raised tie roof: the ceiling ties sit at FCL +5.100, 200 above the wall plate; flat ceilings at "
                      "FCL in every first floor room."]}
    plan = plan_truth("gf", 63.0, inside(w, d), 32.0, 2.7) + plan_truth("ff", 63.0, inside(w, d), 32.0, 2.2)
    stud = entry("e_stud", "int_wall.stud_partition", "m2", ["ff"], "75 x 50 timber stud partition", "P002")
    return House("T-PB09", "C8: first floor ceiling above the wall plate; partitions to the ceiling", sh, notes,
                 inventory("T-PB09", ["gf", "ff"], facings(["gf", "ff"]), ROOF_TILE, [stud]),
                 {"frame-plan": plan,
                  "frame-faces": faces_truth("gf", box_faces(w, d)) + faces_truth("ff", box_faces(w, d)),
                  "frame-roof": [Truth(("B1", "pitched", "area"), 63.0, "m2"),
                                 Truth(("B1", "pitched", "pitch"), 40.0, "deg")],
                  "int": [Truth(("e_stud", "ff"), round(12 * 2.4, 4), "m2", case="C8", tol=0.03)]})


def pb10() -> House:
    """C3 wet rooms: the ground floor WC has a wetroom shower note and no sink tag (its basin is a question, never a
    number); the first floor tags WC x2, Sink x2 give basins 2."""
    w, d = 10.0, 8.0
    gf = rect_plan("Ground floor plan", "001", w, d, [("LIVING", None), ("KITCHEN", None), ("HALL", None), ("WC", None)])
    gf["tags"] = [{"tag": "WC", "view": "v1"}]
    ff = rect_plan("First floor plan", "002", w, d, [("BEDROOM 1", None), ("BEDROOM 2", None), ("BATHROOM", None),
                                                     ("EN SUITE", None)])
    ff["tags"] = [{"tag": t, "view": "v1"} for t in ("WC", "SINK", "WC", "SINK")]
    sh = {"P001": gf, "P002": ff,
          "P003": elevation("Front elevation", "003", [(10000, "facing brick")]),
          "P004": elevation("Rear elevation", "004", [(10000, "facing brick")]),
          "P005": elevation("Left side elevation", "005", [(8000, "facing brick")]),
          "P006": elevation("Right side elevation", "006", [(8000, "facing brick")]),
          "P007": sheet("section", "Section A-A", "007",
                        levels=["Ground floor FFL 0.000", "First floor FFL +2.700", "Top of wall / roof deck +5.400"],
                        specs=[("flat roof", "single ply membrane on insulation on plywood deck", None, [])])}
    notes = {"P001": ["WC: wetroom shower, the floor laid to falls to a floor gully.", "Tag WC in the WC."],
             "P002": ["Sanitary tags: WC x2, Sink x2; one WC and one sink in the bathroom, one of each in the en "
                      "suite."],
             "P007": ["Flat roof deck over the walls to their outside face, no parapet, no overhang."]}
    plan = plan_truth("gf", 80.0, inside(w, d), 36.0, 2.7) + plan_truth("ff", 80.0, inside(w, d), 36.0, 2.7)
    svc = [entry("e_basin", "sanitary.basin_nr", "nr", ["gf", "ff"], "wash basin", "P002"),
           entry("e_wc", "sanitary.wc_nr", "nr", ["gf", "ff"], "WC", "P001"),
           entry("e_shower", "sanitary.level_shower_nr", "nr", ["gf"], "wetroom shower", "P001")]
    return House("T-PB10", "C3: wet rooms; a WC room with no sink tag", sh, notes,
                 inventory("T-PB10", ["gf", "ff"], facings(["gf", "ff"]), ROOF_FLAT, svc),
                 {"frame-plan": plan,
                  "frame-faces": faces_truth("gf", box_faces(w, d)) + faces_truth("ff", box_faces(w, d)),
                  "frame-roof": [Truth(("B1", "flat", "area"), 80.0, "m2")],
                  "svc": [Truth(("e_basin", "ff"), 2, "nr", case="C3", tol=0.0),
                          Truth(("e_basin", "gf"), None, "nr", "ask", case="C3"),
                          Truth(("e_wc", "gf"), 1, "nr"), Truth(("e_wc", "ff"), 2, "nr"),
                          Truth(("e_shower", "gf"), 1, "nr")]})


ROOMS11 = (("LIVING", 24.0), ("KITCHEN", 14.0), ("BEDROOM", 12.5), ("BATH", 5.5), ("HALL", 8.0))


def pb11() -> House:
    """C6 / C13: no sheet names a floor finish; the inventory holds one entry per room kind, type to confirm: each is
    measured on its rooms' printed areas, never a question only because the finish is not named."""
    w, d = 10.0, 8.0
    sh = {"P001": rect_plan("Ground floor plan", "001", w, d, list(ROOMS11)),
          "P002": elevation("Front elevation", "002", [(10000, "facing brick")]),
          "P003": elevation("Rear elevation", "003", [(10000, "facing brick")]),
          "P004": elevation("Left side elevation", "004", [(8000, "facing brick")]),
          "P005": elevation("Right side elevation", "005", [(8000, "facing brick")]),
          "P006": sheet("section", "Section A-A", "006",
                        levels=["FFL 0.000", "Ceiling +2.400", "Top of wall / roof deck +2.700"],
                        specs=[("flat roof", "single ply membrane on insulation on plywood deck", None, []),
                               ("ceilings", "12.5 plasterboard, skimmed", "12.5 mm", [12.5])])}
    notes = {"P001": ["Room areas are net, inside the walls."],
             "P006": ["Flat roof deck over the walls to their outside face, no parapet, no overhang."]}
    area = dict(ROOMS11)
    wet, dry = ("KITCHEN", "BATH"), ("LIVING", "BEDROOM", "HALL")
    ents = [entry("e_tile", "floor_finish.tiles_tile", "m2", ["gf"], "floor tiles to the wet rooms, type to confirm",
                  "P001", "to_confirm", wet),
            entry("e_carpet", "floor_finish.carpet_finish", "m2", ["gf"], "carpet to the dry rooms, type to confirm",
                  "P001", "to_confirm", dry),
            entry("e_ceil", "ceiling.plasterboard_board", "m2", ["gf"], "12.5 plasterboard ceiling", "P006")]
    return House("T-PB11", "C6 / C13: no floor finish named; measured per room kind, type to confirm", sh, notes,
                 inventory("T-PB11", ["gf"], facings(["gf"]), ROOF_FLAT, ents),
                 {"frame-plan": plan_truth("gf", 80.0, inside(w, d), 36.0, 2.7),
                  "frame-faces": faces_truth("gf", box_faces(w, d)),
                  "frame-roof": [Truth(("B1", "flat", "area"), 80.0, "m2")],
                  "int": [Truth(("e_tile", "gf"), round(sum(area[r] for r in wet), 4), "m2", case="C13", tol=0.03),
                          Truth(("e_carpet", "gf"), round(sum(area[r] for r in dry), 4), "m2", case="C13", tol=0.03),
                          Truth(("e_ceil", "gf"), round(sum(area.values()), 4), "m2")]})


# ---------- the perfect frame and the envelope truth, from the frame truth ----------

FACING_NODES = ("ext_wall.brick", "ext_wall.render_finish", "ext_wall.board")
LEAF_NODES = ("ext_wall.block", "ext_wall.cavity_insulation")
FLAT_NODES, PITCHED_NODES = ("roof_cover.single_ply",), ("roof_cover.clay_tile",)


def perfect_frame(house: House) -> list[dict]:
    """The frame a perfect set of frame calls leaves, as code joined it (FR1..): every known figure, nothing that
    is asked. The entries calls read it as given."""
    label = {e["id"]: (e.get("type") or {}).get("label") for e in house.inventory["entries"]}
    rows: list[dict] = []

    def add(row: dict, value: float, basis: str) -> dict:
        r = {"id": f"FR{len(rows) + 1}", "building": "B1"} | row | {"expr": f"{value:g}", "refs": ["P001"],
                                                                    "basis": basis}
        rows.append(r)
        return r
    for t in house.truth.get("frame-plan") or []:
        if t.expect == "figure":
            b, st, kind, part = t.key
            add({"kind": kind, "storey": st} | ({"part": part} if part else {}), t.value,
                {"outline_gross": "outline to the outer face of the walls", "outline_inside": "inside the walls",
                 "girth": "outer face length", "height": "floor to floor, top storey to the wall plate"}[kind])
    for t in house.truth.get("frame-faces") or []:
        st, face, eid = t.key
        if t.expect == "figure":
            add({"kind": "face", "storey": st, "face": face, "entry": eid, "material": label.get(eid)}, t.value,
                f"{face} face length on its elevation")
        elif t.expect == "flag":
            next(r for r in rows if r.get("face") == face and r.get("storey") == st)["material_read"] = False
    pitch = {t.key[1]: t.value for t in house.truth.get("frame-roof") or [] if t.key[2] == "pitch" and t.value}
    for t in house.truth.get("frame-roof") or []:
        b, roof, what = t.key
        if what == "area" and t.expect == "figure":
            add({"kind": "roof_part", "storey": "roof", "roof": roof} | ({"pitch_deg": pitch[roof]} if roof in pitch
                                                                         else {}), t.value, f"{roof} roof plan area")
    return rows


def entry_truth(house: House) -> dict[str, list[Truth]]:
    """The substructure and envelope entries' known quantities, from the frame truth: the slab on the inside outline;
    a facing on its faces times the storey height (no openings on the bench houses) plus its gable triangles; a block
    leaf and cavity insulation on the centre line (girth less 4 wall thicknesses) times the height, with or without
    their gables (no sheet says whether they rise above the wall plate: both right, `alt`); a flat covering on its
    plan area, a pitched one on the slope.
    A figure the frame truth asks stays asked."""
    plan = {(t.key[1], t.key[2]): t for t in house.truth.get("frame-plan") or [] if t.key[3] is None}
    faces = house.truth.get("frame-faces") or []
    roof = {(t.key[1], t.key[2]): t for t in house.truth.get("frame-roof") or []}
    out: dict[str, list[Truth]] = {"sub": [], "env": []}

    def val(st, kind):
        t = plan.get((st, kind))
        return t.value if t is not None and t.expect == "figure" else None
    for e in house.inventory["entries"]:
        node, eid = e["node"], e["id"]
        if node == "low_floor.concrete_slab_m2":
            out["sub"].append(Truth((eid, "gf"), val("gf", "outline_inside"), "m2"))
        for st in e.get("storeys") or []:
            h = val(st, "height")
            if node in FACING_NODES:
                mine = [t for t in faces if t.key[0] == st and t.key[2] == eid and t.expect != "flag"]
                if not mine:
                    continue
                asked = h is None or any(t.expect == "ask" for t in mine)
                gab = sum(n * 0.5 * span * rise for g_st, g_e, span, rise, n in house.gables if (g_st, g_e) == (st, eid))
                out["env"].append(Truth((eid, st), None if asked else round(sum(t.value for t in mine) * h + gab, 4),
                                        "m2", "ask" if asked else "figure"))
            elif node in LEAF_NODES:
                g = val(st, "girth")
                gab = sum(n * 0.5 * (span - T) * rise * (span - T) / span for g_st, _, span, rise, n in house.gables
                          if g_st == st)                  # the leaf up the gable on its centre line
                if g is None or h is None:
                    out["env"].append(Truth((eid, st), None, "m2", "ask"))
                    continue
                flat = round((g - 4 * T) * h, 4)
                out["env"].append(Truth((eid, st), round(flat + gab, 4), "m2", alt=flat if gab else None))
        if node in FLAT_NODES + PITCHED_NODES:
            kind = "flat" if node in FLAT_NODES else "pitched"
            a, p = roof.get((kind, "area")), roof.get((kind, "pitch"))
            if a is None:
                continue
            if a.expect == "ask":
                out["env"].append(Truth((eid, "all"), None, "m2", "ask"))
            else:
                v = a.value / math.cos(math.radians(p.value)) if kind == "pitched" else a.value
                out["env"].append(Truth((eid, "all"), round(v, 4), "m2"))
    for t in out["sub"]:
        if t.value is None:
            raise ValueError(f"{house.job}: no inside outline for the slab")
    return {k: v for k, v in out.items() if v}


HOUSES = {h.job: h for h in (f() for f in (pb01, pb02, pb03, pb04, pb05, pb06, pb07, pb08, pb09, pb10, pb11))}
# The gable triangles of the duo pitch houses, on the top storey (the truth first left them out; the env call's first
# live run measured them, which is right: a gable is external wall).
GABLES = {"T-PB04": ("ff", "e_brick", 7.0, 2.8, 2),
          "T-PB05": ("ff", "e_brick", 8.5, round(4.25 * math.tan(math.radians(40)), 4), 2),
          "T-PB06": ("gf", "e_brick", 6.0, round(3.0 * math.tan(math.radians(30)), 4), 2),
          "T-PB09": ("ff", "e_brick", 7.0, round(3.5 * math.tan(math.radians(40)), 4), 2)}
for _h in HOUSES.values():
    _h.gables = (GABLES[_h.job],) if _h.job in GABLES else ()
    _h.truth = entry_truth(_h) | _h.truth

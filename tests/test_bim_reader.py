"""The IFC writer (design: architecture/design/bim-reader.md, increment 1): walls.json and walls.ifc from walls, two
runs byte-identical. The first reader that fed it (`bim/reader/walls.py`, increments 1 and 2) was removed in W1.180:
the drawing reader now reads one wall per side of a given outline. Needs IfcOpenShell (marked `bim`).
"""
import pytest

pytestmark = pytest.mark.bim

def walls():
    from bim.reader.write import Wall
    return [Wall("Level 1", (0.0, 0.0), (10.0, 0.0), 0.3), Wall("Level 1", (10.0, 0.0), (10.0, 8.0), 0.3)]


def test_two_runs_give_the_same_bytes(tmp_path):
    from bim.reader.write import write_walls
    outs = []
    for run in ("a", "b"):
        d = tmp_path / run
        write_walls(walls(), d)
        outs.append(((d / "walls.json").read_bytes(), (d / "walls.ifc").read_bytes()))
    assert outs[0] == outs[1]


def test_the_ifc_file_holds_the_walls(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from bim.reader.write import write_walls
    write_walls(walls(), tmp_path)
    model = ifcopenshell.open(str(tmp_path / "walls.ifc"))
    assert [s.Name for s in model.by_type("IfcBuildingStorey")] == ["Level 1"]
    assert len(model.by_type("IfcWall")) == 2

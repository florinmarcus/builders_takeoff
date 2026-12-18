"""Which tile each id goes to for the drawing checker (design: bim-reader.md, "The drawing expert labels every
candidate"). Pure: a tiles list written by hand, no PDF."""
import json

import pytest


def tiles_at(tmp_path, tiles):
    (tmp_path / "tiles.json").write_text(json.dumps(tiles))
    return tmp_path


TILES = [{"id": "t01", "ids": ["C1", "C2"]}, {"id": "t02", "ids": ["C2", "C3"]}, {"id": "t03", "ids": ["C4"]}]


def test_ids_are_grouped_by_tile_and_an_id_on_two_tiles_goes_to_the_first(tmp_path):
    from bim.reader.expert import checker_tiles
    got = checker_tiles(tiles_at(tmp_path, TILES), ["C2", "C3", "C4", "C1"])
    assert got == {"t01": ["C2", "C1"], "t02": ["C3"], "t03": ["C4"]}


def test_an_id_no_tile_shows_is_refused_never_skipped(tmp_path):
    from bim.reader.expert import checker_tiles
    with pytest.raises(ValueError, match="C9"):
        checker_tiles(tiles_at(tmp_path, TILES), ["C1", "C9"])

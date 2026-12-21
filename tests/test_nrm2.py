"""W1.200 (ADR 0107): NRM 1 for whole buildings, NRM 2 work sections for trade packages. No NRM text in the map."""
import pytest

from evals import dictionary as DI
from evals import expected_set as E
from evals import nrm2 as N


def test_the_map_names_real_nodes_and_its_own_sections():
    assert N.check_map(N.load(), E.node_table(DI.load())) == []


def test_kind_picks_the_standard_and_an_unknown_kind_is_refused():
    assert N.standard("whole_building") == "NRM 1" and N.standard("trade_package") == "NRM 2"
    with pytest.raises(N.NotMapped):
        N.standard("refurb")


def test_dry_lining_nodes_map_to_partitions_and_an_unmapped_node_is_refused():
    assert N.section_of("int_wall.metal_stud_partition") == {
        "section": "20", "item": "metal stud partition, lined both faces", "height_banded": True}
    assert N.section_of("false_ceiling.plasterboard")["section"] == "30"
    with pytest.raises(N.NotMapped, match="no NRM 2 work section"):
        N.section_of("fnd.strip_m")


def test_height_bands_come_from_given_edges_only():
    edges = [3.0, 4.5]                                   # invented edges for the test; real ones are not in git
    assert [N.height_band(h, edges) for h in (2.4, 3.0, 4.0, 6.0)] == [
        "up to 3 m", "up to 3 m", "3 to 4.5 m", "over 4.5 m"]
    for bad in ([], [4.5, 3.0], [0, 3.0]):
        with pytest.raises(N.NotMapped):
            N.height_band(3.0, bad)


def test_a_broken_map_is_reported():
    m = {"sections": {"20": "x"}, "nodes": {"no.such_node": {"section": "99", "item": "", "height_banded": "yes"}}}
    assert len(N.check_map(m, {})) == 4


def test_a_bad_height_or_an_empty_map_is_refused():
    for h in (float("nan"), 0, -1.0, None, True):
        with pytest.raises(N.NotMapped):
            N.height_band(h, [3.0])
    with pytest.raises(N.NotMapped):
        N.section_of("int_wall.stud_partition", {})

"""The score: our BIM model's walls against the original's (design: architecture/design/bim.md, "The score",
frozen 17 Dec 2026). Red first. Made-up walls, standard library only.
"""
import pytest

from bim.score import Axis, band, original_axes, score

T = 0.3


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


BOX = [("S", rect(0, 0, 10, 0.3)), ("E", rect(9.7, 0.3, 10, 8)), ("N", rect(0, 7.7, 9.7, 8)),
       ("W", rect(0, 0.3, 0.3, 7.7))]          # 10 x 8 m outside, butt joints: centreline loop 9.7 x 7.7


def ours_box(dx=0.0, dy=0.0, t=T, skip=()):
    c = [(0.15, 0.15), (9.85, 0.15), (9.85, 7.85), (0.15, 7.85)]
    out = []
    for i in range(4):
        if i in skip:
            continue
        a, b = c[i], c[(i + 1) % 4]
        out.append(Axis(f"W{i + 1}", (a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy), t))
    return out


@pytest.mark.parametrize("ours,orig,want", [
    (10.0, 10.0, "within 10%"), (11.0, 10.0, "within 10%"), (9.0, 10.0, "within 10%"),
    (11.01, 10.0, "within 25%"), (12.5, 10.0, "within 25%"), (15.0, 10.0, "within 50%"), (15.01, 10.0, "over 50%"),
])
def test_bands_by_number(ours, orig, want):
    assert band(ours, orig) == want


def test_the_originals_length_is_joined_centreline():
    axes = {a.id: a for a in original_axes(BOX)}
    assert {k: round(a.length, 6) for k, a in axes.items()} == {"S": 9.7, "E": 7.7, "N": 9.7, "W": 7.7}
    assert all(a.thickness == pytest.approx(T) for a in axes.values())


def test_the_same_walls_score_all_within_10():
    s = score(ours_box(), original_axes(BOX))
    assert len(s.pairs) == 4 and s.missed == [] and s.invented == []
    assert all(p.length_band == "within 10%" and p.thickness_band == "within 10%" for p in s.pairs)
    assert s.headline == {"original": 4, "paired": 4, "within_10": 4, "missed": 0, "invented": 0,
                          "measured_wrong": 0}


def test_a_wall_we_did_not_find_is_missed():
    s = score(ours_box(skip=(1,)), original_axes(BOX))
    assert s.missed == ["E"] and s.headline["missed"] == 1 and s.headline["paired"] == 3


def test_a_wall_we_made_up_is_invented():
    s = score(ours_box() + [Axis("W9", (20.0, 0.0), (25.0, 0.0), T)], original_axes(BOX))
    assert s.invented == ["W9"] and s.headline["invented"] == 1


def test_400_mm_off_is_not_a_pair():
    s = score(ours_box(dy=0.4), original_axes(BOX))
    assert "S" in s.missed and "N" in s.missed
    assert len(s.invented) == 2


def test_250_mm_off_is_a_pair():
    s = score(ours_box(dy=0.25), original_axes(BOX))
    assert s.missed == [] and s.invented == []


def test_6_degrees_is_not_a_pair_4_is():
    import math
    for deg, paired in ((6.0, False), (4.0, True)):
        a = math.radians(deg)
        dx, dy = 4.85 * math.cos(a), 4.85 * math.sin(a)                       # turned about its middle
        w = Axis("W1", (5.0 - dx, 0.15 - dy), (5.0 + dx, 0.15 + dy), T)
        s = score([w], original_axes(BOX))
        assert (s.headline["paired"] == 1) is paired, deg


def test_overlap_under_half_is_not_a_pair():
    s = score([Axis("W1", (6.0, 0.15), (12.0, 0.15), T)], original_axes(BOX))   # overlaps S by 3.85 of 6: over half
    assert s.headline["paired"] == 1
    s = score([Axis("W1", (8.0, 0.15), (14.0, 0.15), T)], original_axes(BOX))   # 1.85 of 6: under half
    assert s.headline["paired"] == 0


def test_a_wall_20_percent_short_is_measured_wrong():
    w = ours_box()
    w[0] = Axis("W1", (0.15, 0.15), (0.15 + 9.7 * 0.8, 0.15), T)
    s = score(w, original_axes(BOX))
    p = next(p for p in s.pairs if p.original == "S")
    assert p.length_band == "within 25%" and p.measured_wrong
    assert s.headline["measured_wrong"] == 1 and s.headline["within_10"] == 3


def test_thickness_40_percent_off_is_measured_wrong():
    s = score(ours_box(t=0.42), original_axes(BOX))
    assert all(p.thickness_band == "within 50%" and p.measured_wrong for p in s.pairs)
    assert s.headline["within_10"] == 0


def test_one_to_one_the_closest_pairs_first():
    w = ours_box() + [Axis("W9", (0.15, 0.30), (9.85, 0.30), T)]                 # a second south wall, 150 mm off
    s = score(w, original_axes(BOX))
    assert next(p for p in s.pairs if p.original == "S").ours == "W1"
    assert s.invented == ["W9"]

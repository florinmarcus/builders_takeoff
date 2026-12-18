"""The full circle on the flavoured Duplex in code mode (design: bim-reader.md, "The loop that stops us going in
circles"): reference BIM model -> flavoured PDF -> candidates -> a FAKE expert (a stand-in that answers with the
reference's truth, never the AI) -> measured walls -> the frozen score, wall by wall. Every flavour alone and all
together, in every style, printed both ways (`bim.printer`): as vectors, and as a picture with its text kept as
vectors (F-002; design: bim-reader.md, "Picture pages"): the same 4 walls, all within 10%, closed.
"""
import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

STYLES = ("hatch", "fill", "two-line")
MEDIA = ("vector", "picture")
TWO_LINE_PICTURE = ("two-line style printed as a picture: two thin lines with white between are not a filled wall, "
                    "so the pixel finder reads nothing (P233; red, not fixed, W1.174)")
FLAVOURS = ((), ("floor_pattern",), ("site_line",), ("floor_pattern", "site_line"), ("cavity_leaves",),
            ("second_plan",), ("frame_lines",), ("glass_lines",))


SITE_LINE_OPEN = "site line: a kerb outside the building is still read as walls in the hatch style (reported, W1.175)"
PATTERN_EDGE = ("floor pattern: the dashes at the pattern's corners have 7 look-alikes, under pattern_min (8), so one "
                "pair is still a candidate; lowering the threshold changes the real plans a lot (reported, W1.175)")


CAVITY_OPEN = ("cavity leaves: an outside wall drawn as two leaves with a cavity is read leaf by leaf (F-005, F-011; "
               "red, not fixed, W1.175)")
SECOND_OPEN = ("second plan: a second plan on the same sheet with its walls lined up merges into one band across "
               "both (F-007; red, not fixed, W1.175)")


GLASS_ANCHOR = ("ANCHOR of W1.180: a window drawn in several lines near the outer face (F-009): the face pairs with "
                "the window's ink and the wall is lost; red until the habit glass_line")
GLASS_OUTLINE = ("glass lines, walls drawn as outlines (hatch, fill): the window's ink still pairs into thin bands "
                 "that clash with the wall; the habit glass_line reads faces drawn as lines (open, W1.180)")


def _marks(style, flavours, noise, medium="vector"):
    if medium == "picture":
        return _picture_marks(style, flavours, noise)
    if "glass_lines" in flavours and style in ("hatch", "fill") and not noise:
        return [pytest.mark.xfail(strict=True, reason=GLASS_OUTLINE)]
    if "glass_lines" in flavours and style == "two-line":
        return [pytest.mark.xfail(strict=True, reason=GLASS_ANCHOR)]
    if "cavity_leaves" in flavours and (not noise or style == "two-line"):
        return [pytest.mark.xfail(strict=True, reason=CAVITY_OPEN)]
    if "second_plan" in flavours:
        return [pytest.mark.xfail(strict=True, reason=SECOND_OPEN)]
    if style == "hatch" and "site_line" in flavours:
        return [pytest.mark.xfail(strict=True, reason=SITE_LINE_OPEN)]
    if noise and "floor_pattern" in flavours:
        return [pytest.mark.xfail(strict=True, reason=PATTERN_EDGE)]
    return []


def _picture_marks(style, flavours, noise):
    if style == "two-line":                  # no walls read; its noise counts are no baseline either, except where
        if noise and flavours in ((), ("second_plan",), ("frame_lines",), ("glass_lines",)):   # adds nothing new
            return []
        return [pytest.mark.xfail(strict=True, reason=TWO_LINE_PICTURE)]
    if "second_plan" in flavours:                                     # the same cause as for vectors
        return [pytest.mark.xfail(strict=True, reason=SECOND_OPEN)]
    return []


def _cases(noise):
    return [pytest.param(st, fl, md, id=f"{st}-{'+'.join(fl) or 'plain'}-{md}", marks=_marks(st, fl, noise, md))
            for md in MEDIA for st in STYLES for fl in FLAVOURS]


_PLAIN: dict = {}


def _plain_counts(duplex, style, tmp_path_factory, medium="vector"):  # noqa: F811
    """What the plain drawing gives in this style and medium: (truly outside, truly not a wall) candidates."""
    from evals.duplex_ai import prepare_flavour
    if (style, medium) not in _PLAIN:
        t = prepare_flavour(duplex, style, (), tmp_path_factory.mktemp(f"plain-{style}-{medium}"), medium)["truth"]
        _PLAIN[(style, medium)] = (sum(v == "outside wall" for v in t.values()),
                                   sum(v == "not a wall" for v in t.values()))
    return _PLAIN[(style, medium)]


@pytest.mark.parametrize(("style", "flavours", "medium"), _cases(noise=False))
def test_every_flavour_gives_the_reference_walls_in_code_mode(duplex, style, flavours, medium, tmp_path,  # noqa: F811
                                                              tmp_path_factory):
    """The same walls as the plain drawing, all 4 within 10% of the reference, the storey closed. Red first: the
    old two-line finder made 6 outside candidates of the floor pattern, not 4."""
    pytest.importorskip("pymupdf")
    from evals.duplex_ai import close_flavour, fake_expert, prepare_flavour
    prep = prepare_flavour(duplex, style, flavours, tmp_path, medium)
    truth = prep["truth"]
    outside = sum(v == "outside wall" for v in truth.values())
    assert outside == _plain_counts(duplex, style, tmp_path_factory, medium)[0], (style, flavours, medium, outside)
    r, within, walls = close_flavour(duplex, tmp_path, fake_expert(truth), fake_expert(truth))
    assert r.problems == [], r.problems
    assert r.closed, (style, flavours, r.ask_again)
    assert within == 4 and walls == 4, (style, flavours, within, walls)


@pytest.mark.parametrize(("style", "flavours", "medium"), _cases(noise=True))
def test_a_flavour_adds_no_candidates_that_are_not_walls(duplex, style, flavours, medium, tmp_path,  # noqa: F811
                                                         tmp_path_factory):
    """Noise the expert would have to throw out: none beyond the plain drawing's. The old two-line finder added 5
    for the floor pattern; the pattern rule leaves 1 (an expected fail, reported)."""
    pytest.importorskip("pymupdf")
    from evals.duplex_ai import prepare_flavour
    truth = prepare_flavour(duplex, style, flavours, tmp_path, medium)["truth"]
    noise = sum(v == "not a wall" for v in truth.values())
    assert noise == _plain_counts(duplex, style, tmp_path_factory, medium)[1], (style, flavours, medium, noise)


def test_the_flavours_are_drawn(duplex):  # noqa: F811
    from bim.firm_sheet import firm_sheet
    plain = firm_sheet(duplex, "Level 1").svg
    both = firm_sheet(duplex, "Level 1", flavours=("floor_pattern", "site_line")).svg
    assert b"floor-pattern" not in plain and b"floor-pattern" in both and b"site-line" in both
    with pytest.raises(ValueError):
        firm_sheet(duplex, "Level 1", flavours=("no such flavour",))

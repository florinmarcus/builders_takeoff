"""The full circle on the flavoured Duplex in code mode, its outline given (the reference BIM model's footprint;
design: bim-reader.md, "The loop that stops us going in circles"): reference BIM model -> flavoured PDF -> candidates -> a FAKE expert (a stand-in that answers with the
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


CAVITY_OPEN = ("cavity leaves: an outside wall drawn as two leaves with a cavity: the outer leaf's inner face is "
               "taken as the wall's (the inner-face question; F-005, F-011; open, W1.180)")


def _marks(style, flavours, noise, medium="vector"):
    """Since W1.180 the outline is given (bim-reader.md, "Today: the outline is given"): lines off the outline (a
    site line, a second plan, a floor pattern's edge) are never side walls, so only the inner-face question and the
    two-line picture stay red."""
    if noise:
        return []
    if medium == "picture" and style == "two-line":
        return [pytest.mark.xfail(strict=True, reason=TWO_LINE_PICTURE)]
    if medium == "vector" and "cavity_leaves" in flavours:
        return [pytest.mark.xfail(strict=True, reason=CAVITY_OPEN)]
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

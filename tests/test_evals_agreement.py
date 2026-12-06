"""P121 step 7: Bland-Altman of house against vector, per item kind."""
import pytest

from evals.agreement import agreement


def row(kind, vector, house, note=""):
    return {"item_kind": kind, "unit": "m", "vector": str(vector), "house": str(house), "note": note}


def test_bias_and_limits_and_what_is_left_out():
    rows = [row("girth", 100, 110), row("girth", 100, 90), row("girth", 100, 100),
            row("girth", 80, 100, "house wrong: pocket"), row("girth", 90, 95, "not usable: roofs"),
            row("girth", 0.0, 50), row("girth", 60, ""),
            row("run", 50, 55)]
    got = {r["item_kind"]: r for r in agreement(rows)}
    g = got["girth"]
    assert g["n"] == 4 and g["bias_pct"] == pytest.approx(5.3, abs=0.1)     # the house error counts
    assert g["limits_pct"][0] < -15 and g["limits_pct"][1] > 25
    assert g["left_out"] == {"not usable": 1, "one side missing": 2}
    assert got["run"]["n"] == 1 and "limits_pct" not in got["run"]

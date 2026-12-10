from evals.live import AGREED, rows_for

HOUSE = {"quantities": [{"id": "wall_net", "value": 195.634}, {"id": "slab", "value": 100.0}]}
BEFORE = [{"section": "2.5.1", "description": "Brick", "quantity": 242.18, "unit": "m2"},
          {"section": "1.1.3", "description": "Slab", "quantity": 100.0, "unit": "m2"}]
AFTER = [{"section": "2.5.1", "description": "Brick", "quantity": 242.18, "unit": "m2"},
         {"section": "1.1.3", "description": "Slab", "quantity": 123.84, "unit": "m2"}]
CHANGES = [{"replaces": "wall_net", "what": "Facing brick net. PROVISIONAL.", "unit": "m2", "value": 195.634, "how": "Q5"},
           {"replaces": "slab", "what": "Beam and block floor", "unit": "m2", "value": 123.84, "how": "Q4"},
           {"replaces": None, "what": "PROVISIONAL SUM: drainage", "unit": "item", "value": 1, "how": "Q8"},
           {"replaces": None, "what": "no number", "unit": "m", "value": "n/a"}]


def test_every_agreed_change_is_in_the_takeoff_even_one_no_line_uses():
    rows, _ = rows_for(BEFORE, AFTER, HOUSE, CHANGES)
    agreed = [r for r in rows if r[0] == AGREED]
    assert [r[1] for r in agreed] == ["Facing brick net. PROVISIONAL.", "Beam and block floor", "PROVISIONAL SUM: drainage"]
    assert rows[:3] == agreed                                   # listed first, for the estimator


def test_was_only_where_the_quantity_really_changed():
    rows, changed = rows_for(BEFORE, AFTER, HOUSE, CHANGES)
    by = {r[1]: r for r in rows}
    assert by["Facing brick net. PROVISIONAL."][4] == ""        # same figure: no "was"
    assert by["Beam and block floor"][4] == 100.0
    assert by["Slab"][4] == 100.0 and by["Brick"][4] == ""
    assert changed == 1

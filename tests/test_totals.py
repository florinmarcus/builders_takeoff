from evals import totals as T


def _l(code, q, u):
    return {"code": code, "quantity": q, "unit": u, "description": "x"}


def test_splits_do_not_matter():
    firm = [_l("2.5.1", 11, "m2"), _l("2.5.1", 11, "m2"), _l("2.5.1", 78, "m2")]
    ours = [_l("2.5.1", 100, "m2")]
    c = T.compare(firm, ours, "element")
    assert c["buckets"] == 1 and c["within_tol"] == 1 and c["closeness"] == 1.0


def test_levels_roll_up():
    firm = [_l("2.5.1", 50, "m2"), _l("2.5.2", 50, "m2"), _l("2.3.2", 30, "m2")]
    ours = [_l("2.5.1", 100, "m2"), _l("2.3.2", 30, "m2")]
    el = T.compare(firm, ours, "element")
    assert el["buckets"] == 3 and el["within_tol"] == 1      # 2.3.2 right; 2.5.1 double; 2.5.2 missing
    gr = T.compare(firm, ours, "group")
    assert gr["within_tol"] == 2                                # 2.5 and 2.3 totals both right
    jb = T.compare(firm, ours, "job")
    assert jb["buckets"] == 1 and jb["within_tol"] == 1


def test_missing_is_zero_closeness_and_extra_is_counted():
    c = T.compare([_l("2.1.1", 10, "m3")], [_l("2.2.1", 5, "m3")], "element")
    assert c["closeness"] == 0.0 and c["within_tol"] == 0 and c["extra"] == 1


def test_items_units_and_unknown_codes_left_out():
    firm = [_l("9", 1, "item"), _l(None, 5, "m"), _l("2.1.1", 0, "m3"), _l("2.6.1", 4, "nr")]
    c = T.compare(firm, [_l("2.6.1", 4, "nr")], "element")
    assert c["buckets"] == 1 and c["within_tol"] == 1
    assert T.compare(firm, [], "job")["buckets"] == 2          # job level keeps the uncoded m line


def test_tolerance_and_band():
    assert T.ok(104, 100, "m2") and not T.ok(106, 100, "m2")
    assert not T.ok(5, 4, "nr")
    c = T.compare([_l("2.5.1", 100, "m2")], [_l("2.5.1", 120, "m2")], "element")
    assert c["within_tol"] == 0 and c["within_25"] == 1 and c["closeness"] == round(100 / 120, 4)


def test_size_counts_layers_once_and_adds_rooms():
    ours = [_l("2.5.1", 100, "m2"), _l("2.5.1", 100, "m2"), _l("2.5.1", 100.2, "m2")]  # brick, insulation, block
    firm = [_l("2.5.1", 60, "m2"), _l("2.5.1", 40, "m2")]                               # two walls
    c = T.compare(firm, ours, "size")
    assert c["within_tol"] == 1 and c["closeness"] >= 0.99
    assert T.compare(firm, ours, "element")["within_tol"] == 0
    assert abs(T.size([10, 10.03, 5, 2.5]) - 17.53) < 1e-9   # 10 is a layer of 10.03 (rounding)
    assert abs(T.size([385, 378]) - 763) < 1e-9              # two walls 2% apart are two walls, not layers

from evals import alt_units as A

MEASURED = [{"id": "win_a_nr", "unit": "nr", "value": 12}, {"id": "trench_a", "unit": "m", "value": 40.0},
         {"id": "trench_b", "unit": "m", "value": 20.5}, {"id": "patio", "unit": "m2", "value": 80.0},
         {"id": "vol", "unit": "m3", "value": 13.2}]


def _ln(desc, unit, qty, expr):
    return {"description": desc, "unit": unit, "quantity": qty, "qty": expr}


def test_count_from_size_printed_in_the_words():
    assert A.alt(_ln("Sash window, 1100 x 1800, safety glass", "m2", 11.88, "6 * 1.1 * 1.8"), MEASURED) == {"nr": 6.0}
    assert A.alt(_ln("Sash window 700 x 1400", "m2", 0.98, "0.7 * 1.4"), MEASURED) == {"nr": 1.0}
    assert A.alt(_ln("Window type A, 1300.5 x 2100 opening", "m2", 32.77, "q:win_a_nr * 1.3005 * 2.1"),
                 MEASURED) == {"nr": 12.0}


def test_no_count_when_the_size_is_not_in_the_words():
    assert A.alt(_ln("Sash windows", "m2", 11.88, "6 * 1.1 * 1.8"), MEASURED) == {}


def test_area_from_count_and_one_printed_size():
    assert A.alt(_ln("Front door, 1000 x 2100 opening", "nr", 2, "2"), MEASURED) == {"m2": 4.2}
    assert A.alt(_ln("Door 1000 x 2100 and 900 x 2100", "nr", 2, "2"), MEASURED) == {}     # two sizes: no guess


def test_steel_section_is_not_a_size_and_gives_no_weight():
    assert A.alt(_ln("Steel beam B1 RHS250x100x10", "nr", 2, "2"), MEASURED) == {}


def test_base_quantity_under_a_layer():
    got = A.alt(_ln("Strip foundation concrete", "m3", 8.17, "(q:trench_a + q:trench_b) * 0.6 * 0.225"), MEASURED)
    assert got == {"m": 60.5}
    assert A.alt(_ln("Excavate patio 250 deep", "m3", 20.0, "q:patio * 0.25"), MEASURED) == {"m2": 80.0}


def test_no_second_unit_from_a_bare_measured_quantity_or_an_item():
    assert A.alt(_ln("Sub-base", "m3", 13.2, "q:vol"), MEASURED) == {}
    assert A.alt(_ln("Provisional sum: lighting", "item", None, None), MEASURED) == {}

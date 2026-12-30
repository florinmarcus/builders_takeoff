"""The history of our measurements (W1.385). Every number here is invented."""
from __future__ import annotations

import csv
import io
import os
import re

import pytest

from evals import history as hi

TRUTH, OTHER = "a" * 64, "b" * 64
FIRST, SECOND = "aaaaaaa1", "aaaaaaa2"


MADE = {FIRST: "2026-01-02T10:00", SECOND: "2026-01-02T12:00", "aaaaaaa3": "2026-01-02T14:00"}
ROOMS, DOORS = "rooms, floor area", "inside doors"


def row(commit, group, house, floor, reading, unit, true, over, under, missed, count=0, silent=0.0, note="", **more):
    whole = true or 100.0
    n = lambda x: f"{x:.1f}"
    return {"date": "2026-01-02", "made": MADE[commit], "commit": commit, "merged": "yes", "what": ROOMS, "blanks": "wrong", "truth": TRUTH, "scorer": "c" * 12, "base": FIRST,
            "group": group, "house": house, "floor": floor, "reading": reading, "unit": unit, "true": n(true) if true else "", "over": n(over), "under": n(under),
            "missed": n(missed), "silent_count": str(count), "silent": n(silent), "net": n((over - under - missed) * 100 / whole),
            "gross": n((over + under + missed) * 100 / whole), "note": note, "houses": "", "replaces": ""} | more


def scored(commit=FIRST, over=20.0, **more):
    """Two known houses, 200 (120 + 80) and 100 m2; two new ones and a tuned one, each 100 m2, which only these lines know. P-010: a ground floor of 60 and a loft of 40."""
    r = lambda *a, **k: row(commit, *a, **k, **more)
    whole = [r("known", "F-007", "all", "r1", "m2", 100.0, 0, 5, 0), r("known", "F-007", "all", "r2", "m2", 100.0, 0, 10, 0),
             r("new", "P-003", "all", "r1", "%", None, 4, 0, 0, 1, 4.0), r("new", "P-003", "all", "r2", "%", None, 4, 0, 0, 1, 4.0),
             r("new", "P-009", "all", "r1", "%", None, 0, 2, 0), r("new", "P-009", "all", "r2", "%", None, 0, 0, 0)]
    return [r("known", "F-005", "g", "r1", "m2", 120.0, over, 0, 0, 1, 4.0), r("known", "F-005", "g", "r2", "m2", 120.0, 5, 0, 0, 2, 3.0),
            r("known", "F-005", "1", "r1", "m2", 80.0, 0, 10, 0), r("known", "F-005", "1", "r2", "m2", 80.0, 0, 10, 0),
            r("known", "F-005", "all", "r1", "m2", 200.0, over, 10, 0, 1, 4.0), r("known", "F-005", "all", "r2", "m2", 200.0, 5, 10, 0, 2, 3.0),
            *(x | {"floor": f} for x in whole for f in ("g", "all")),
            *(r("tuned", "P-010", f, x, "%", None, 0, 0, 100, note="stopped") for f in ("g", "loft", "all") for x in ("r1", "r2")),
            r("known", "total", "all", "worse", "m2", 300.0, over, 20, 0, 1, 4.0), r("known", "total", "all", "other", "m2", 300.0, 5, 15, 0, 2, 3.0),
            r("new", "total", "all", "worse", "%", None, 2, 1, 0, 1, 2.0), r("new", "total", "all", "other", "%", None, 2, 0, 0, 1, 2.0),
            r("tuned", "total", "all", "worse", "%", None, 0, 0, 100, note="stopped"), r("tuned", "total", "all", "other", "%", None, 0, 0, 100, note="stopped")]


def doors(commit=SECOND):
    """Ten doors of F-005's ground floor, one missed; one public floor. Nobody counted the silent ones of F-005."""
    r = lambda *a, **k: row(commit, *a, **k, what=DOORS, truth=OTHER)
    known, new = [["known", "F-005", f, x, "no.", 10.0, 0, 0, 1] for f in ("g", "all") for x in ("r1", "r2")], [["new", "P-003", f, x, "%", None, 20, 0, 0] for f in ("g", "all") for x in ("r1", "r2")]
    totals = [[g, "total", "all", x, *n] for x in ("worse", "other") for g, *n in (("known", "no.", 10.0, 0, 0, 1), ("new", "%", None, 20, 0, 0))]
    return [r(*a, "" if a[4] == "%" else 0, 20.0 if a[4] == "%" else 0.0) for a in (*known, *new, *totals)]


def sealed(house="F-007", floor="g", what=DOORS, **more):
    return dict.fromkeys(hi.FIELDS, "") | {"date": "2026-01-02", "what": what, "truth": OTHER, "house": house, "floor": floor, "note": "not scored"} | more


def git(rows):
    """What of a scorer's rows goes in git."""
    behind = hi._hashes([r for r in rows if hi.is_public(r)])
    return [hi._stepped(r) | {"houses": behind.get((hi.version(r), r["group"]), "") if r["house"] == "total" else ""} for r in rows if not hi.is_public(r)]


def add(tmp_path, rows, table, **more):
    return hi.add([file(tmp_path, rows, **more)], table, private=tmp_path / "private.csv")


def file(tmp_path, rows, name="scored.csv", fields=hi.FIELDS):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    p = tmp_path / name
    p.write_text(out.getvalue(), encoding="utf-8")
    return p


def changed(rows, group, house, reading, floor="all", **to):
    at = (group, house, floor, reading)
    assert any((r["group"], r["house"], r["floor"], r["reading"]) == at for r in rows)
    return [r | to if (r["group"], r["house"], r["floor"], r["reading"]) == at else r for r in rows]


# ---------- what goes in ----------

def test_a_scored_version_goes_in_and_the_next_one_goes_after_it(tmp_path):
    table = tmp_path / "history.csv"
    assert add(tmp_path, scored(), table) == 16
    first = table.read_text()
    add(tmp_path, scored(SECOND, over=8.0), table)
    assert table.read_text().startswith(first) and len(hi.read(table)) == 32
    assert table.read_text().count("date,made,commit") == 1


@pytest.mark.parametrize("house, says", [("F-003", "holdout"), ("F-006", "holdout"), ("F-010", "holdout"), ("B-001", "holdout"), ("B-003", "holdout"),
                                         ("F-099", "no house we score"), ("P-002", "no house we score"), ("Old Mill Lane", "no text goes in")])
def test_a_holdout_house_and_an_unknown_one_are_refused(tmp_path, house, says):
    refused(tmp_path, [r | {"house": house} if r["house"] == "F-005" else r for r in scored()], says)


def refused(tmp_path, rows, says, old=None, fields=hi.FIELDS):
    table = tmp_path / "history.csv"
    if old:
        add(tmp_path, old, table)
    both = lambda: [p.read_text() if p.exists() else None for p in (table, tmp_path / "private.csv")]
    before = both()
    with pytest.raises(hi.Refused) as e:
        add(tmp_path, rows, table, fields=fields)
    assert says in str(e.value), str(e.value)
    assert both() == before


@pytest.mark.parametrize("gone", hi.FIELDS[:-2])
def test_a_missing_column_is_refused_by_name(tmp_path, gone):
    refused(tmp_path, scored(), f"no column {gone}", fields=[f for f in hi.FIELDS if f != gone])


def test_a_file_that_replaces_nothing_need_not_say_so_and_the_hash_is_the_codes(tmp_path):
    assert add(tmp_path, scored(), tmp_path / "ok.csv", fields=hi.FIELDS[:-2]) == 16


def test_a_column_nobody_knows_is_refused_and_its_name_is_not_repeated(tmp_path):
    rows = [r | {"a firm's name": "x"} for r in scored()]
    refused(tmp_path, rows, "1 columns that we do not know", fields=[*hi.FIELDS, "a firm's name"])


def test_an_old_row_is_never_changed_nor_added_twice(tmp_path):
    refused(tmp_path, scored(over=8.0), "would change an old row", old=scored())
    refused(tmp_path, scored(), "already in the table")


@pytest.mark.parametrize("to", [{"net": "4.0"}, {"gross": "14.0"}, {"over": "25.0"}])
def test_amounts_that_do_not_give_the_net_and_the_gross_are_refused(tmp_path, to):
    refused(tmp_path, changed(scored(), "known", "F-005", "r1", **to), "over, under and missed give a")


@pytest.mark.parametrize("to", [{"true": "100.0"}, {"true": "100.0", "unit": "m2"}, {"unit": "m2"}])
@pytest.mark.parametrize("group, house, reading", [("new", "P-003", "r1"), ("tuned", "P-010", "r1"), ("new", "total", "worse"), ("tuned", "total", "worse")])
def test_a_public_house_and_its_group_never_carry_square_metres(tmp_path, group, house, reading, to):
    refused(tmp_path, changed(scored(), group, house, reading, **to), "nowhere in git")


def test_a_known_house_wants_its_true_amount(tmp_path):
    refused(tmp_path, changed(scored(), "known", "F-005", "r1", true=""), "with their true amount")
    refused(tmp_path, changed(scored(), "known", "F-005", "r1", unit="%", true=""), "with their true amount")


@pytest.mark.parametrize("field, value, says", [("note", "the owner's extension", "fixed words"), ("what", "rooms within 5%", "only rooms, floor area"), ("floor", "attic of the annexe", "only b, g"), ("made", "yesterday", "not in its form"),
                                                ("commit", "main", "not in its form"), ("truth", "abc", "not in its form"), ("merged", "soon", "not in its form"),
                                                ("scorer", "m2_table", "not in its form"), ("date", "29 Dec", "no date"), ("over", "-3.0", "not in its form"),
                                                ("over", "nan", "not in its form"), ("silent_count", "1.5", "not in its form")])
def test_only_numbers_hashes_and_fixed_words_go_in(tmp_path, field, value, says):
    refused(tmp_path, [r | {field: value} if (r["house"], r["floor"], r["reading"]) == ("F-005", "g", "r1") else r for r in scored()], says)


def test_a_house_that_stopped_is_all_missed_and_says_so(tmp_path):
    refused(tmp_path, changed(scored(), "tuned", "P-010", "r1", note="", floor="g"), "all is missed")
    refused(tmp_path, changed(scored(), "new", "P-009", "r1", note="stopped"), "yet not all is missed")


def test_a_house_or_a_reading_left_out_is_refused(tmp_path):
    refused(tmp_path, [r for r in scored() if (r["house"], r["floor"], r["reading"]) != ("P-010", "loft", "r2")], "P-010, floor loft, has no r2")
    refused(tmp_path, [r for r in scored() if (r["house"], r["floor"]) != ("F-007", "all")], "F-007 has no row for all its floors together")
    refused(tmp_path, [r for r in scored() if (r["house"], r["floor"]) != ("F-007", "g")], "F-007 r1 has no floor of its own")
    fewer = [r for r in scored(SECOND) if (r["house"], r["floor"]) != ("P-010", "loft")]
    refused(tmp_path, fewer, "on the same true amounts: P-010 loft", old=scored())
    fewer = [r for r in scored(SECOND) if r["house"] != "P-009"]
    refused(tmp_path, fewer, "other houses or floors than the versions before it")
    refused(tmp_path, [r for r in scored(SECOND) if (r["group"], r["house"]) != ("known", "total")], "no worse row for known")


@pytest.mark.parametrize("place, to, says", [
    (("known", "total", "worse"), {"true": "301.0"}, "true 301.0 is not the sum of its parts"),
    (("known", "total", "worse"), {"over": "21.0", "net": "0.3", "gross": "13.7"}, "over 21.0 is not the sum"),
    (("known", "total", "other"), {"silent_count": "1"}, "silent_count is not the sum"),
    (("new", "total", "worse"), {"silent_count": "0"}, "silent_count is not the sum"),
    (("new", "total", "worse"), {"over": "5.0", "net": "4.0", "gross": "6.0"}, "over does not lie between its parts")])
def test_the_groups_must_add_up(tmp_path, place, to, says):
    refused(tmp_path, changed(scored(), *place, **to), says)


@pytest.mark.parametrize("house, floor, to, says", [
    ("F-005", "g", {"true": "110.0", "net": "18.2", "gross": "18.2"}, "F-005 r1: true 200.0 is not the sum of its parts, 190.0"),
    ("F-005", "1", {"under": "12.0", "net": "-15.0", "gross": "15.0"}, "F-005 r1: under 10.0 is not the sum"),
    ("F-005", "1", {"silent_count": "1", "silent": "0.0"}, "F-005 r1: silent_count is not the sum"),
    ("P-003", "g", {"over": "9.0", "net": "9.0", "gross": "9.0"}, "P-003 r1: over does not lie between its parts"),
    ("P-010", "loft", {"missed": "0.0", "net": "0.0", "gross": "0.0", "note": ""}, "P-010 r1: its note does not fit")])
def test_the_floors_must_add_up_to_their_house(tmp_path, house, floor, to, says):
    group = {"F": "known", "P": "tuned" if house == "P-010" else "new"}[house[0]]
    refused(tmp_path, changed(scored(), group, house, "r1", floor=floor, **to), says)


def test_each_thing_measured_has_its_one_unit(tmp_path):
    assert add(tmp_path, scored() + doors(), tmp_path / "ok.csv") == 16 + 8
    refused(tmp_path, [r | {"unit": "m2"} if r["unit"] == "no." else r for r in doors()], "in no. with their true amount")
    refused(tmp_path, [r | {"unit": "no.", "true": "5.0"} if r["house"] == "P-003" else r for r in doors()], "nowhere in git")


def test_a_count_of_silent_mistakes_that_gives_a_public_houses_doors_is_refused(tmp_path):
    refused(tmp_path, changed(doors(), "new", "P-003", "r1", silent_count="1"), "gives the number of doors")


def test_silent_mistakes_nobody_counted_are_left_empty_never_0(tmp_path):
    none = [r | {"silent": "", "silent_count": ""} for r in doors()]
    assert add(tmp_path, none, tmp_path / "ok.csv") == 8 and "not counted" in hi.pages(none)["trend.md"]
    refused(tmp_path, changed(scored(), "known", "F-005", "r1", silent=""), "stand together")
    walls = [r | {"what": "inside walls, length", "unit": "m" if r["unit"] == "m2" else "%", "silent_count": ""} for r in scored() if r["group"] == "known"]
    assert add(tmp_path, walls, tmp_path / "walls.csv") == 12                      # metres, and no count: a wall has no fair one


def test_in_git_public_houses_stand_by_group_only_and_their_doors_in_steps_of_5(tmp_path):
    """Else their true amounts could be worked out: from a sum beside its parts, or from a fine share of a small number."""
    table, private = tmp_path / "history.csv", tmp_path / "private.csv"
    exact = [r | {"over": "18.5", "missed": "3.7", "net": "14.8", "gross": "22.2", "silent": "3.7"} if r["group"] == "new" else r for r in doors()]
    add(tmp_path, scored() + exact, table)
    rows, kept = hi.read(table), hi.parse(private.read_text(), "private.csv")
    public = [r for r in rows if r["group"] != "known"]
    assert {(r["group"], r["house"], r["floor"], r["true"], r["unit"]) for r in public} == {(g, "total", "all", "", "%") for g in ("new", "tuned")}
    assert {tuple(r[k] for k in ("over", "missed", "silent", "net", "gross")) for r in public if r["what"] == DOORS} == {("20.0", "5.0", "5.0", "15.0", "20.0")}
    assert {r["house"] for r in kept} == {"P-003", "P-009", "P-010"} and not [r for r in kept if r["true"]] and {r["over"] for r in kept if r["what"] == DOORS} == {"18.5"}
    fine = [r | {"over": "21.0"} if r["what"] == DOORS and r["group"] == "new" else r for r in rows]
    house = [r | {"houses": ""} for r in kept[:1]]
    for bad, says in ((fine, "steps of 5%"), (rows + house, "in git by group only"), ([r | {"houses": ""} for r in rows], "names the hash"),
                      ([r | {"group": "all"} if r["group"] == "tuned" else r for r in rows], "does not fit"), ([r | {"group": "new+tuned"} if r["group"] == "tuned" else r for r in rows], "does not fit")):
        assert says in "\n".join(hi.problems(bad)), says


def test_the_private_file_is_the_one_the_table_was_made_with(tmp_path):
    table, private = tmp_path / "history.csv", tmp_path / "private.csv"
    with pytest.raises(hi.Refused, match="name the private file"):
        hi.add([file(tmp_path, scored())], table)
    with pytest.raises(hi.Refused, match="outside the repo"):
        hi.add([file(tmp_path, scored())], table, private=hi.ROOT / "private.csv")
    add(tmp_path, scored(), table)
    assert set(hi.pages(hi.read(table))) == {"trend.md", "trend/F-005.md", "trend/F-007.md"}
    assert "trend/P-009.md" in hi.pages(hi.read(table) + hi.read_private(hi.read(table), private))
    good = private.read_text()
    private.write_text(good.replace("4.0", "5.0", 1))
    refused(tmp_path, scored(SECOND), "has not the rows this was made from")
    private.write_text(good)
    add(tmp_path, scored(SECOND), table)


def test_blanks_left_out_are_another_trend_than_blanks_counted_as_wrong(tmp_path):
    out = [r | {"blanks": "left out"} for r in scored(over=8.0)]
    add(tmp_path, scored() + out, tmp_path / "history.csv")
    got = hi.pages(hi.read(tmp_path / "history.csv"))
    assert "### Rooms, floor area, blanks left out" in got["trend.md"] and "| Rooms, floor area, blanks left out | Ground | 120.0 m2 | +6.7 / 6.7 |" in got["trend/F-005.md"]
    refused(tmp_path, [r | {"blanks": "some"} for r in scored()], "wrong or left out")


def test_a_floor_that_has_none_in_truth_shows_what_we_hold_there(tmp_path):
    """An attic with no outside wall, and 8 m held: no share can be given, and it is still in the house's sum."""
    r = lambda *a, **k: row(FIRST, *a, **k, what="outside walls, length", base="none", silent_count="")
    held = {"true": "0.0", "net": "", "gross": "", "note": "none there"}
    rows = [x for y in ("r1", "r2") for x in (r("known", "F-007", "g", y, "m", 50.0, 0, 0, 0), r("known", "F-007", "2", y, "m", 1.0, 8, 0, 0) | held, r("known", "F-007", "all", y, "m", 50.0, 8, 0, 0))]
    rows += [r("known", "total", "all", y, "m", 50.0, 8, 0, 0) for y in ("worse", "other")]
    add(tmp_path, rows, tmp_path / "ok.csv")
    got = hi.pages(rows)
    assert "| Outside walls, length | Second | 0.0 m | none there, 8.0 m too much |" in got["trend/F-007.md"] and "**+16.0 / 16.0**" in got["trend/F-007.md"] and "| not said |" in got["trend.md"]
    refused(tmp_path, changed(rows, "known", "F-007", "r1", floor="2", gross="8.0"), "left empty")
    refused(tmp_path, changed(rows, "known", "F-007", "r1", floor="2", note=""), "not in its form")
    refused(tmp_path, changed(rows, "known", "F-007", "r1", floor="2", over="0.0"), "over 8.0 is not the sum")


def test_one_commit_was_made_at_one_time(tmp_path):
    refused(tmp_path, [r | {"made": "2026-01-02T11:00"} for r in doors(FIRST)], "two times it was made", old=scored())


def test_a_sealed_measuring_goes_in_without_a_number(tmp_path):
    assert add(tmp_path, scored() + [sealed()], tmp_path / "ok.csv") == 17
    for row, says in ((sealed(gross="3.0"), "yet gross is given"), (sealed(true="9.0"), "yet true is given"), (sealed(floor="all"), "one row for each"), (sealed(house="F-003"), "holdout"), (sealed(truth="x"), "not in its form")):
        refused(tmp_path, [row], says)
    refused(tmp_path, [sealed(), sealed()], "twice in the file")


def test_rounding_alone_refuses_nothing(tmp_path):
    rows = changed(scored(), "known", "total", "worse", over="20.1", net="0.0", gross="13.4")
    assert add(tmp_path, rows, tmp_path / "history.csv") == 16


def test_a_table_whose_old_rows_differ_from_main_takes_nothing(tmp_path):
    table = tmp_path / "history.csv"
    add(tmp_path, scored(), table)
    main = table.read_text()
    table.write_text(main.replace("20.0", "19.0", 1))
    with pytest.raises(hi.Refused, match="an old row was changed"):
        hi.add([file(tmp_path, scored(SECOND))], table, main, tmp_path / "private.csv")
    assert not hi.only_added(main.replace("aaaaaaa1", "aaaaaaa3", 1), main) and not hi.only_added("", main) and hi.only_added(main + "x\n", main)


def test_a_longer_commit_id_is_the_same_version(tmp_path):
    table = tmp_path / "history.csv"
    add(tmp_path, scored() + [r | {"commit": FIRST + "beef", "base": FIRST + "beef+" + SECOND + "beef"} for r in doors(FIRST)], table)
    assert {(r["commit"], r["base"]) for r in hi.read(table)} == {(FIRST, FIRST), (FIRST, f"{FIRST}+{SECOND}")}      # known and public houses read at two commits


def put_right(rows):
    """F-005's ground floor had 8 m2 too much, not 20: that floor, its house and the two totals, each naming the row it replaces."""
    ids = {hi._place(r): hi.row_id(r) for r in rows}
    old = {hi._place(r): r for r in rows}
    return [r | {"replaces": ids[hi._place(r)]} for r in scored(over=8.0) if r["group"] == "known" and r != old[hi._place(r)]]


def test_a_wrong_row_is_put_right_by_one_that_names_it_and_both_stay(tmp_path):
    table = tmp_path / "history.csv"
    add(tmp_path, scored(), table)
    before, new = table.read_text(), put_right(hi.read(table))
    assert add(tmp_path, new, table) == len(new) == 3
    rows = hi.read(table)
    assert table.read_text().startswith(before) and len(rows) == 19 and len(hi.live(rows)) == 16 and not hi.problems(rows)
    got = hi.pages(rows)
    assert "| Rooms, floor area | Ground | 120.0 m2 | +6.7 / 6.7 |" in got["trend/F-005.md"] and "+16.7" not in got["trend/F-005.md"]
    assert "- aaaaaaa1, rooms, floor area: 3 row(s) were wrong and are put right. The table keeps the old ones too." in got["trend/F-005.md"] and "3 row(s)" in got["trend.md"]


def test_what_is_put_right_must_name_a_row_that_counts_and_still_add_up(tmp_path):
    new = put_right(scored())
    refused(tmp_path, new[:1], "is not the sum of its parts", old=scored())
    table = tmp_path / "history.csv"
    for rows, says in (([new[0] | {"replaces": "0" * 12}, *new[1:]], "no row that counts has that id"), ([new[0] | {"replaces": ""}, *new[1:]], "Is the old one wrong? Then say so: replaces " + new[0]["replaces"])):
        with pytest.raises(hi.Refused, match=re.escape(says)):
            add(tmp_path, rows, table)
    add(tmp_path, new, table)
    with pytest.raises(hi.Refused, match="no row that counts has that id"):      # the one replaced counts no more
        add(tmp_path, [new[0] | {"over": "9.0", "net": "7.5", "gross": "7.5"}], table)


def test_a_row_cannot_be_taken_out_by_calling_it_not_scored(tmp_path):
    was = next(r for r in scored() if (r["house"], r["floor"], r["reading"]) == ("F-005", "g", "r1"))
    refused(tmp_path, [sealed("F-005", "g", hi.version(was)[0], truth=TRUTH, replaces=hi.row_id(was))], "F-005, floor g, has no r1", old=scored())


def test_a_floor_with_the_wrong_name_is_put_right_too(tmp_path):
    rows, table = scored(), tmp_path / "history.csv"
    add(tmp_path, rows, table)
    add(tmp_path, [r | {"floor": "b", "replaces": hi.row_id(r)} for r in rows if (r["house"], r["floor"]) == ("F-007", "g")], table)
    text = hi.pages(hi.read(table))["trend/F-007.md"]
    assert "| Rooms, floor area | Basement |" in text and "Ground" not in text


# ---------- the pages ----------

def test_the_groups_come_last_and_show_the_worse_reading():
    text = hi.pages(scored() + scored(SECOND, over=8.0))["trend.md"]
    assert "| aaaaaaa1 | 2026-01-02 | yes | its own | +0.0 / 13.3 | +1.0 / 3.0 | -100.0 / 100.0, stopped | 1 (1.3%) | 1 (2.0%) | 0 (0.0%) |" in text
    assert "| aaaaaaa2 | 2026-01-02 | yes | of aaaaaaa1 |" in text
    assert "line [13.3, 9.3]\n    line [3.0, 3.0]" in text and text.count("xychart-beta") == 1 and "differs by up to 6.6%" in text
    assert text.index("## Job by job") < text.index("| [F-005](trend/F-005.md) | ground, first | +5.0 / 15.0 | -1.0 / 9.0 |") < text.index("## Groups of jobs, last")


def test_a_jobs_page_has_every_floor_in_the_reading_that_is_the_houses_worse_one():
    got = hi.pages(scored() + scored(SECOND, over=8.0))
    text = got["trend/F-005.md"]
    assert "| Rooms, floor area | Ground | 120.0 m2 | +16.7 / 16.7 | +6.7 / 6.7 |" in text and "| Rooms, floor area | First | 80.0 m2 | -12.5 / 12.5 | -12.5 / 12.5 |" in text
    assert "| Rooms, floor area | All measured | 200.0 m2 | **+5.0 / 15.0** | **-1.0 / 9.0** |" in text and "line [15.0, 9.0]" in text
    assert "All measured" not in got["trend/F-007.md"]        # one floor is the house
    assert "True" not in got["trend/P-003.md"] and "m2" not in got["trend/P-003.md"] and "shares only" in got["trend/P-003.md"]


def test_a_floor_is_shown_in_the_houses_worse_reading_also_where_its_own_other_one_is_worse():
    rows = changed(scored(), "known", "F-005", "r1", floor="g", under="4.0", net="13.3", gross="20.0")
    rows = changed(rows, "known", "F-005", "r1", floor="1", under="6.0", net="-7.5", gross="7.5")
    assert not hi.problems(rows, private=True)
    assert "| Rooms, floor area | First | 80.0 m2 | -7.5 / 7.5 |" in hi.pages(rows)["trend/F-005.md"]      # r2 there: 12.5


def test_every_job_and_thing_has_a_number_or_says_which_of_the_two_is_missing():
    rows = scored() + doors() + [sealed(), sealed("F-007", "1", "windows")]
    got = hi.pages(rows)
    for name, text in got.items():
        for line in (x for x in text.splitlines() if x.startswith("| ")):
            assert all(c.strip() for c in line.strip("|").split("|")), (name, line)
    for house in ("F-005", "F-007", "P-003", "P-009", "P-010"):
        text = got[f"trend/{house}.md"]
        assert all(f"| {hi._name(w)} |" in text for w in hi.WHAT), house
    f5, f7, p9 = (got[f"trend/{h}.md"] for h in ("F-005", "F-007", "P-009"))
    assert "| Inside doors | Ground | 10.0 no. | not scored | -10.0 / 10.0 |" in f5 and "| Inside doors | First | - | not measured | not measured |" in f5
    assert "| Rooms, floor area | Ground | 120.0 m2 | +16.7 / 16.7 | not scored |" in f5 and "| Windows | every floor | - | not measured | not measured |" in f5
    assert "| Inside doors | Ground | - | not scored |" in f7 and "| Windows | First | - | not scored |" in f7 and "| Windows | Ground | - | not measured |" in f7
    assert "| Inside doors | every floor | not measured |" in p9
    assert "| [F-007](trend/F-007.md) | none yet scored | not scored |" in got["trend.md"] and "**Measured by us, not scored yet**: Windows (F-007)." in got["trend.md"]


def test_the_versions_stand_in_the_order_their_code_was_made_and_the_last_six_are_shown():
    late = []
    for i in (3, 1, 8, 2, 5, 4, 7, 6):
        late += [r | {"commit": f"bbbbbbb{i}", "base": f"bbbbbbb{i}", "made": f"2026-01-0{i}T09:00"} for r in scored()]
    text = hi.pages(late)["trend/F-005.md"]
    assert "| What | Floor | True | " + " | ".join(f"bbbbbbb{i}" for i in range(3, 9)) + " |" in text and "bbbbbbb2" not in text
    groups = hi.pages(late)["trend.md"].partition("## Groups of jobs")[2]
    assert [x[2:10] for x in groups.splitlines() if x.startswith("| bbbbbbb")] == [f"bbbbbbb{i}" for i in range(3, 9)]


def test_other_true_amounts_stand_apart_and_say_why():
    got = hi.pages(scored() + scored(SECOND) + [r | {"truth": OTHER} for r in scored(SECOND)])
    text = got["trend.md"]
    assert text.index("### Rooms, floor area, against the true amounts bbbbbbbb") < text.index("### Rooms, floor area, against the true amounts aaaaaaaa") and "never on one line" in text
    assert "| Rooms, floor area, against bbbbbbbb | Ground | 120.0 m2 | not scored | +16.7 / 16.7 |" in got["trend/F-005.md"]


def test_a_version_on_other_ai_readings_is_marked_on_every_page():
    got = hi.pages(scored() + [r | {"base": SECOND} for r in scored(SECOND)])
    assert all("- aaaaaaa2, rooms, floor area: other AI readings than the version before it" in got[p] for p in ("trend.md", "trend/F-005.md"))
    assert "other AI readings" not in hi.pages(scored() + scored(SECOND))["trend/F-005.md"]


def test_a_version_that_was_not_in_main_says_so():
    got = hi.pages(scored() + [r | {"merged": "no"} for r in scored(SECOND)])
    assert all("| aaaaaaa1 | aaaaaaa2 (not in main then) |" in got[p] for p in ("trend.md", "trend/F-005.md"))


def test_one_commit_read_twice_shows_both():
    again = [r | {"base": SECOND} for r in scored(SECOND, over=8.0)]
    assert "| +5.0 / 15.0 | +5.0 / 15.0 and -1.0 / 9.0 |" in hi.pages(scored() + scored(SECOND) + again)["trend.md"]


def test_the_line_starts_again_where_new_holds_other_houses():
    swap = {"P-009": "tuned", "P-010": "new"}
    third = [r | {"group": swap.get(r["house"], r["group"])} for r in scored("aaaaaaa3")]
    text = hi.pages(scored() + scored(SECOND) + third)["trend.md"]
    assert "aaaaaaa3, rooms, floor area: other houses in new and in tuned" in text and "xychart" not in text and "The lines start at aaaaaaa3" in text


# ---------- what is in git ----------

def test_the_pages_in_git_are_what_the_table_gives():
    rows, there = hi.read(), {str(p.relative_to(hi.PAGES)) for p in (hi.PAGES / "trend").glob("*")} | {"trend.md"}
    got = hi.pages(rows)
    assert rows and there == set(got) and all((hi.PAGES / n).read_text(encoding="utf-8") == x for n, x in got.items()), "run: python -m evals.history page"


def test_every_row_in_git_passes_the_same_rules():
    assert not hi.problems(hi.read())


def test_no_old_row_was_changed_since_main():
    main = hi.on_main()
    if main is None:
        assert not os.environ.get("CI"), "CI must see origin/main"
        pytest.skip("git shows no origin/main here")
    assert hi.only_added(hi.TABLE.read_text(encoding="utf-8"), main), "evals/history.csv is append only"

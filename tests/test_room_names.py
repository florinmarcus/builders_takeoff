"""Room names, areas and sizes as sheets print them (W1.240), each case drawn by code: text lines with their places in paper mm."""
from __future__ import annotations

import pytest

from bim.reader.job.room_names import (
    HOME,
    NONE,
    UNSURE,
    RoomName,
    Text,
    area_to_check,
    asked,
    fits_no_room,
    room_list,
    room_names,
    rooms_among,
)

A_ROOM = "room"                                # the word the AI says; ROOM below is a style of print
PLAN = (0.0, 0.0, 300.0, 200.0)
ROOM, SMALL, TAG = ("Sans-Bold", 8.0, 0), ("Sans", 5.0, 0), ("Sans", 7.0, 0)


def line(text, x, y, style=ROOM, high=2.8, turned=False):
    """A line printed with its middle at x and its top at y."""
    wide = 0.7 * high * len(text)
    return Text(text, (x - wide / 2, y, x + wide / 2, y + high) if not turned else (y, x - wide / 2, y + high, x + wide / 2),
                style, turned)


def read(*texts, plan=PLAN):
    return [(n.number, n.name, n.area, n.size) for n in room_names(texts, plan).names]


def test_a_name_with_no_area():
    assert read(line("Kitchen", 50, 50), line("Snug", 120, 50)) == [(None, "Kitchen", None, None), (None, "Snug", None, None)]


def test_a_bare_area_under_a_name():
    assert read(line("Reading Nook", 50, 50), line("14.6 m²", 50, 53.4, SMALL)) == [(None, "Reading Nook", 14.6, None)]


def test_an_area_with_a_word_before_it():
    left = Text("Area: 17.6m²", (40.0, 53.4, 50.0, 55.1), SMALL)
    assert read(Text("BEDROOM 3", (40.0, 50.0, 56.0, 52.8), ROOM), left) == [(None, "BEDROOM 3", 17.6, None)]


def test_an_area_with_a_word_after_it():
    assert read(line("Lounge", 50, 50), line("22.4 sq m approx.", 50, 53.4)) == [(None, "Lounge", 22.4, None)]


def test_the_name_and_its_area_on_one_line_with_square_feet_beside_it():
    assert read(line("Lounge 22.4 sqm (241 sq ft)", 80, 50)) == [(None, "Lounge", 22.4, None)]


def test_an_area_over_a_thousand():
    assert read(line("Hall", 50, 50), line("1,250.5 m2", 50, 53.4)) == [(None, "Hall", 1250.5, None)]


def test_a_number_a_name_and_an_area_on_five_lines():
    got = read(line("0.2.K", 50, 47), line("Guest", 50, 50), line("shower", 50, 53), line("room", 50, 56), line("10.6 m²", 50, 59, SMALL))
    assert got == [("0.2.K", "Guest shower room", 10.6, None)]


def test_two_labels_one_over_the_other_are_two_rooms():
    got = read(line("1.04", 50, 47), line("Riser", 50, 50), line("1.0 m²", 50, 53, SMALL), line("1.05", 50, 56), line("Store", 50, 59),
               line("2.0 m²", 50, 62, SMALL))
    assert got == [("1.04", "Riser", 1.0, None), ("1.05", "Store", 2.0, None)]


def test_the_number_under_the_name():
    assert read(line("Kitchen", 50, 47), line("0.01", 50, 50), line("12.5 m²", 50, 53, SMALL)) == [("0.01", "Kitchen", 12.5, None)]


def test_two_labels_with_the_number_under_the_name():
    got = read(line("Kitchen", 50, 47), line("0.01", 50, 50), line("12.5 m²", 50, 53, SMALL), line("Store", 50, 56), line("0.02", 50, 59),
               line("2.0 m²", 50, 62, SMALL))
    assert got == [("0.01", "Kitchen", 12.5, None), ("0.02", "Store", 2.0, None)]


def test_a_name_with_no_number_over_a_label_keeps_out_of_it():
    """The other labels say that this sheet prints the number first."""
    others = [t for k in (0, 1) for t in (line(f"2.0{k}", 150 + 50 * k, 47), line("Office", 150 + 50 * k, 50))]
    got = read(line("Hall", 50, 47), line("1.05", 50, 50), line("Store", 50, 53), line("2.0 m²", 50, 56, SMALL), *others)
    assert [n[:3] for n in got] == [(None, "Hall", None), ("1.05", "Store", 2.0), ("2.00", "Office", None), ("2.01", "Office", None)]


def test_area_as_a_word_of_the_name():
    for text, name, area in (("Dining Area 12.5 m²", "Dining Area", 12.5), ("Waiting Area 12 m²", "Waiting Area", 12.0),
                             ("BEDROOM 3 Area: 17.6m²", "BEDROOM 3", 17.6), ("Kitchen floor area 9.5 m²", "Kitchen", 9.5)):
        assert read(line(text, 80, 50)) == [(None, name, area, None)]


def test_the_word_area_on_a_line_of_its_own_is_no_part_of_the_name():
    got = read(line("BEDROOM 3", 50, 47), line("Area:", 50, 50), line("17.6 m²", 50, 53, SMALL))
    assert got == [(None, "BEDROOM 3", 17.6, None)]
    assert read(line("DRESSING", 50, 47), line("AREA", 50, 50)) == [(None, "DRESSING AREA", None, None)]        # no colon: a name's word


def lone(*texts, plan=PLAN):
    return [t.text for _, t in room_names(texts, plan).lone_areas]


def test_every_line_with_an_area_tied_to_no_name_is_listed():
    """An odd name, no name, two areas, a name over six words, a digit pair, a thing that is no room, a number code cannot read."""
    lines_ = ["Reading Nook 14.6 m²", "14.6 m²", "Kitchen 12.5 m² 16.5 m²", "Kitchen dining and family living room area 40 m²",
              "Unit 12 45.0 m2", "Window 1.2 m²", "Total 31.0 m²", "Kitchen 12,5 m2", "Slab +5 m²"]
    for text in lines_:
        got = room_names([line("Hall", 50, 50), line(text, 150, 100)], PLAN)
        assert [n.name for n in got.names] == ["Hall"], text
        assert [(i, t.text) for i, t in got.lone_areas] == [("A1", text)]


def test_an_area_tied_to_a_name_or_to_a_row_of_the_list_is_not_lone():
    assert lone(line("Hall", 50, 50), line("9.4 m²", 50, 53.4, SMALL), *listed(ROWS)) == ["31.0 m²", "31.0 m²"]     # the two totals


def test_an_area_off_the_plan_is_listed_too():
    assert lone(line("Hall", 50, 50), line("412.3 sqm", 400, 100)) == ["412.3 sqm"]


def test_no_area_beside_a_load_is_seen():
    assert lone(line("5.0 kN/m²", 50, 50), line("0.18 W/m²K", 50, 90)) == []


def test_a_size_code_cannot_read_costs_only_the_size():
    assert read(line("Kitchen 12.5 m² 3 x 4", 80, 50)) == [(None, "Kitchen", 12.5, None)]


def test_open_plan_is_a_rooms_name():
    assert read(line("Open Plan Kitchen 30 m²", 80, 50)) == [(None, "Open Plan Kitchen", 30.0, None)]
    assert read(line("Open Plan Kitchen", 80, 50), line("30 m²", 80, 53.4)) == [(None, "Open Plan Kitchen", 30.0, None)]
    assert read(line("Kitchen Open Plan", 80, 50)) == [(None, "Kitchen Open Plan", None, None)]


def test_a_drawing_title_on_the_plan_is_no_room():
    """"Plan" as the last word, beside a storey or a scale: on the line, or on the line under it."""
    hall = line("Hall", 50, 50)
    for title in (["Basement Plan"], ["Proposed Kitchen Plan"], ["Kitchen Plan 1:20"], ["Kitchen Plan", "1 : 20"], ["Kitchen Plan", "Scale 1:20"]):
        got = read(hall, *[line(t, 150, 100 + 3.4 * k) for k, t in enumerate(title)])
        assert got == [(None, "Hall", None, None)], title


def test_a_strength_is_no_room_number():
    """7.3N was read as a room's number, so the notes' style became the style of the names (P284)."""
    got = read(line("7.3N BLOCKWORK INFILL", 150, 50, TAG), line("Store", 50, 50), line("Hall", 50, 90))
    assert got == [(None, "Store", None, None), (None, "Hall", None, None)]
    assert read(line("00.7.Q", 50, 47), line("Store", 50, 50)) == [("00.7.Q", "Store", None, None)]


def test_what_an_outline_is_checked_against_and_where_that_comes_from():
    plan, row = RoomName("Hall", (0, 0), area=9.0, area_from="plan"), RoomName("Store", (0, 0), area=2.0, area_from="list")
    sized, bare = RoomName("Snug", (0, 0), size=(3.0, 4.0)), RoomName("Den", (0, 0))
    assert area_to_check([plan]) == (9.0, "printed at the name")
    assert area_to_check([row]) == (2.0, "from the sheet's room list")
    assert area_to_check([sized]) == (12.0, "calculated from the printed sizes")
    assert area_to_check([plan, row]) == (11.0, "summed: 9 (printed at the name) + 2 (from the sheet's room list)")
    assert area_to_check([plan, bare]) is None and area_to_check([]) is None


def test_a_printed_width_by_length():
    assert read(line("Bedroom 1", 50, 50), line("3.20 x 4.15m", 50, 53.4)) == [(None, "Bedroom 1", None, (3.2, 4.15))]
    assert read(line("Bedroom 1", 50, 50), line("3200 x 4150", 50, 53.4)) == [(None, "Bedroom 1", None, (3.2, 4.15))]


def test_a_lifts_own_size_is_not_the_rooms():
    assert read(line("PLATFORM LIFT", 50, 50), line("1150 x 1450", 50, 53.4)) == [(None, "PLATFORM LIFT", None, None)]


def test_a_label_written_up_the_sheet():
    got = read(line("Store", 50, 50, turned=True), line("2.4 m²", 50, 53.4, SMALL, turned=True))
    assert got == [(None, "Store", 2.4, None)]


def test_a_letter_slash_letter_name():
    assert read(line("W/C", 50, 50), line("5 m²", 50, 53.4)) == [(None, "W/C", 5.0, None)]


def listed(rows, x=400.0):
    out = [line("Room schedule", x + 30, 10, TAG)]
    for k, (number, name, area) in enumerate(rows):
        y = 20 + 4 * k
        out += [Text(number, (x, y, x + 8, y + 3), TAG)] * bool(number) + [Text(name, (x + 12, y, x + 50, y + 3), TAG)] * bool(name)
        out += [Text(area, (x + 70 - 1.5 * len(area), y, x + 70, y + 3), TAG)]
    return out


ROWS = [("0.1", "Hall", "14.3 m²"), ("0.2", "Store", "2.0 m²"), ("0.3", "Store", "3.0 m²"), ("0.4", "Kitchen", "11.7 m²"), ("", "", "31.0 m²"),
        ("", "Grand total: 4", "31.0 m²")]


def test_the_room_list_is_matched_by_number():
    got = read(line("0.3", 50, 47), line("Store", 50, 50), line("0.1", 90, 47), line("Hall", 90, 50), *listed(ROWS))
    assert sorted(got) == [("0.1", "Hall", 14.3, None), ("0.3", "Store", 3.0, None)]


def test_the_room_list_is_matched_by_a_name_printed_once_on_both():
    got = room_names([line("Kitchen", 50, 50), line("Store", 90, 50), *listed(ROWS)], PLAN).names
    assert [(n.name, n.area, n.area_from) for n in got] == [("Kitchen", 11.7, "list"), ("Store", None, None)]


def test_totals_are_no_rooms_of_the_list():
    assert [r.number for r in room_list(listed(ROWS))] == ["0.1", "0.2", "0.3", "0.4"]


def test_a_short_number_is_a_rooms_when_the_list_has_it():
    rows = [("K51", "Hall", "9.0 m²"), ("K52", "Office", "8.0 m²"), ("K53", "Store", "2.0 m²")]
    assert read(line("K52", 50, 47), line("Office", 50, 50), *listed(rows)) == [("K52", "Office", 8.0, None)]


def test_a_quantity_beside_the_area_is_no_room_number():
    rows = listed([("0.1", "Hall", "9.0 m²"), ("0.2", "Office", "8.0 m²"), ("0.3", "Store", "2.0 m²")])
    rows += [Text("2", (454.0, 20 + 4 * k, 456.0, 23 + 4 * k), TAG) for k in range(3)]
    assert [r.number for r in room_list(rows)] == ["0.1", "0.2", "0.3"]


def test_a_count_and_a_note_beside_a_total_are_no_rows_of_the_list():
    """A subtotal with a bare count beside it made "Bedroom 2" room number 2."""
    rows = [*listed(ROWS), Text("2", (412.0, 60, 414.0, 63), TAG), Text("68.4 m²", (459.5, 60, 470.0, 63), TAG),
            Text("Edges to align", (330.0, 36, 360.0, 39), TAG)]
    assert [r.number for r in room_list(rows)] == ["0.1", "0.2", "0.3", "0.4"]
    assert read(line("0.9", 50, 47), line("Bedroom 2", 50, 50), *rows) == [("0.9", "Bedroom 2", None, None)]


def test_the_number_at_the_end_of_a_name_stays_in_the_name():
    rows = listed([("1", "Hall", "9.0 m²"), ("2", "Bedroom 1", "8.0 m²"), ("3", "Bedroom 2", "7.0 m²")])
    assert read(line("3", 50, 47), line("Bedroom 2", 50, 50), *rows) == [("3", "Bedroom 2", 7.0, None)]


def test_the_plan_and_the_list_disagree_the_plan_stands_and_both_are_kept():
    [n] = room_names([line("0.1", 50, 47), line("Hall", 50, 50), line("15.3 m²", 50, 53.4, SMALL), *listed(ROWS)], PLAN).names
    assert (n.area, n.area_from, n.listed) == (15.3, "plan", 14.3)


def test_storey_areas_are_no_room_list():
    rows = [("", "Ground Floor", "412.3 sqm"), ("", "First Floor", "305.6 sqm"), ("", "Attic Floor", "188.2 sqm")]
    feet = [Text("4,400 sq ft", (440.0, 20 + 4 * k, 455.0, 23 + 4 * k), TAG) for k in range(3)]
    assert room_list(listed(rows)) == room_list([*listed(rows), *feet]) == []


def test_what_must_not_be_taken():
    """Door, window and wall tags, levels, dimensions, notes, loads, the areas of other things."""
    names = [line("Kitchen", 50, 50), line("Hall", 90, 50)]
    other = ["DR77", "1 D-88", "W5", "ZT_91", "QD.07.55", "+41350", "FFL 12.500", "+0.150", "3140", "1412.5", "RWP", "SVP", "DN", "A",
             "Flush threshold", "Timber beam over", "Hall floor level", "Kitchen window 1.2 m²", "Rooflight 2.4 m²", "5.0 kN/m²",
             "Total 24.6 m²", "Refer to Kitchen Layout", "Stove vent", "1200 x 900 tray", "10 x 12"]
    texts = [line(t, 40 + 45 * (k % 5), 80 + 12 * (k // 5)) for k, t in enumerate(other)]
    assert read(*names, *texts) == [(None, "Kitchen", None, None), (None, "Hall", None, None)]


def test_a_dimension_and_a_door_tag_close_to_a_name_are_not_its_number_or_area():
    got = read(line("2240", 50, 47.2), line("WC", 50, 50), line("1880", 50, 53.4), line("DR78", 50, 56.4), line("Boot", 120, 50))
    assert got == [(None, "WC", None, None), (None, "Boot", None, None)]


def test_room_words_in_another_style_are_unsure_not_taken():
    """The names over the outside dimensions repeat the rooms'; notes use their words too."""
    got = room_names([line("STUDY", 50, 50), line("15.2 m²", 50, 53.4, SMALL), line("STUDY", 50, 180, TAG), line("3760", 50, 183.4, TAG)], PLAN)
    assert [(n.name, n.area) for n in got.names] == [("STUDY", 15.2)]
    assert [(i, t.text) for i, t in got.unsure] == [("T1", "STUDY")]


def test_the_title_block_is_outside_the_plan():
    assert read(line("Hall", 50, 50), line("Proposed Office", 400, 180), line("Boiler Room", 400, 150)) == [(None, "Hall", None, None)]


def name(text, x, number=None, area=None):
    return RoomName(text, (x, 0.0), number, area)


def test_one_room_named_twice_and_two_rooms_of_one_name():
    assert len(rooms_among([name("Office 6", 1, area=17.2), name("Office 6", 2, area=17.2)])) == 1
    assert len(rooms_among([name("Pool", 1, area=40.0), name("Pool", 2)])) == 1
    assert len(rooms_among([name("Bathroom", 1, "1.P", 4.3), name("Bathroom", 2, "1.R", 4.3)])) == 2
    assert len(rooms_among([name("Cupboard", 1), name("Cupboard", 2)])) == 2


# ---- the AI says by id which text names a room (W1.337) ------------------------------------------------------

def said(texts, words):
    """The reading when the AI calls each text by `words`, what is not in it being no name."""
    return room_names(texts, PLAN, {t: words.get(t.text, NONE) for _, t in asked(texts, PLAN)})


def test_every_text_that_is_words_is_asked_about_whatever_its_words_are():
    words = ["ZORBERY", "BDRM 3", "Kitchin", "AC", "M&E PLANT", "BDRM 6 / CINEMA", "Window seat", "Double socket", "House Q 91.5m2"]
    assert [t.text for _, t in asked([line(w, 50, 10 * k) for k, w in enumerate(words, 1)], PLAN)] == words


def test_a_size_a_tag_a_level_a_load_a_scale_and_a_long_note_are_not_asked_about():
    left_out = ["3.2 x 4.1 m", "14.6 m²", "2450", "D14", "FD30", "W-07", "FFL +12.450", "5.0 kN/m²", "100mm board", "Plan 1:50", "K",
                "all of the joinery here by others please"]
    assert asked([line(w, 50, 10 * k) for k, w in enumerate(left_out, 1)], PLAN) == ()
    assert asked([line("Kitchen", 400, 50)], PLAN) == ()                                   # off the plan


def test_a_name_no_word_list_knows_is_a_room_when_the_ai_says_so_and_stays_as_printed():
    texts = [line("Hall", 50, 50), line("ZORBERY", 120, 50), line("Kitchin", 200, 50, TAG), line("12.5 m²", 200, 53.4, SMALL)]
    got = said(texts, {"Hall": A_ROOM, "ZORBERY": A_ROOM, "Kitchin": A_ROOM})
    assert [(n.name, n.area) for n in got.names] == [("Hall", None), ("ZORBERY", None), ("Kitchin", 12.5)]
    assert not got.unsure and not got.denied and not got.lone_areas


def test_a_name_on_two_lines_and_an_area_on_the_names_own_line():
    got = said([line("BDRM 6 /", 50, 50), line("CINEMA", 50, 53), line("PLYRM 31.5 m²", 150, 50)], dict.fromkeys(["BDRM 6 /", "CINEMA", "PLYRM 31.5 m²"], A_ROOM))
    assert [(n.name, n.area) for n in got.names] == [("BDRM 6 / CINEMA", None), ("PLYRM", 31.5)]


def test_a_thing_in_a_room_is_no_part_of_its_name():
    got = said([line("Kitchen", 50, 50), line("Kitchen sink", 50, 53)], {"Kitchen": A_ROOM})
    assert [n.name for n in got.names] == ["Kitchen"]


def test_what_the_ai_cannot_tell_is_a_question_and_names_no_room():
    got = said([line("Hall", 50, 50), line("ZORBERY", 120, 50)], {"Hall": A_ROOM, "ZORBERY": UNSURE})
    assert [n.name for n in got.names] == ["Hall"] and got.unsure[0][0] == "T2" and [n.name for n in got.maybe] == ["ZORBERY"]


def test_a_doubtful_text_joins_no_sure_name():
    got = said([line("Hall", 50, 50), line("ZORBERY", 50, 53)], {"Hall": A_ROOM, "ZORBERY": UNSURE})
    assert [n.name for n in got.names] == ["Hall"] and [n.name for n in got.maybe] == ["ZORBERY"]


def test_a_name_code_reads_and_the_ai_denies_is_not_silent():
    got = said([line("Hall", 50, 50), line("Study", 120, 50)], {"Hall": A_ROOM})
    assert [n.name for n in got.names] == ["Hall"] and [n.name for n in got.denied] == ["Study"]


@pytest.mark.parametrize("texts", [[line("House Q", 50, 50), line("91.5m2", 50, 53)], [line("House Q 91.5m2", 50, 50)]])
def test_the_label_of_a_home_names_no_room_and_its_area_is_kept_apart(texts):
    got = said([*texts, line("Hall", 50, 56), line("6.5 m²", 50, 59)], {texts[0].text: HOME, "Hall": A_ROOM})
    assert [(n.name, n.area) for n in got.names] == [("Hall", 6.5)]
    assert [(n.name, n.area) for n in got.homes] == [("House Q", 91.5)]
    assert not got.lone_areas and not got.denied


def test_the_names_of_a_home_and_of_a_room_under_each_other_are_two_labels():
    got = said([line("House Q", 50, 50), line("Hall", 50, 53)], {"House Q": HOME, "Hall": A_ROOM})
    assert [n.name for n in got.names] == ["Hall"] and [n.name for n in got.homes] == ["House Q"]


HOMES_AREA = ["GIA 91.5 m²", "GIA: 91.5 m²", "NIA 91.5m2", "Gross internal area 91.5 m²", "Net internal area: 91.5 m²", "Gross internal floor area 91.5 m²", "Floor area 91.5 m²"]


@pytest.mark.parametrize("text", HOMES_AREA)
def test_a_line_that_only_labels_a_homes_area_never_gives_it_to_the_room_above_or_below(text):
    for texts, area in ([line("Hall", 50, 50), line(text, 50, 53)], None), ([line(text, 50, 50), line("Hall", 50, 53), line("6.5 m²", 50, 56)], 6.5):
        got = said(texts, {text: HOME, "Hall": A_ROOM})
        assert [(n.name, n.area) for n in got.names] == [("Hall", area)]
        assert [n.area for n in got.homes] == [91.5] and not got.lone_areas


@pytest.mark.parametrize("word", [A_ROOM, None])
def test_an_internal_area_on_the_rooms_own_line_is_its_area_and_no_part_of_its_name(word):
    texts = [line("Hall 6.5 m² NIA", 50, 50)]
    got = said(texts, {texts[0].text: word}) if word else room_names(texts, PLAN)
    assert [(n.name, n.area) for n in got.names] == [("Hall", 6.5)]


@pytest.mark.parametrize("word", [HOME, NONE])
def test_a_homes_area_on_two_lines_under_a_room_is_not_the_rooms(word):
    texts = [line("Hall", 50, 50), line("GIA", 50, 53), line("91.5 m²", 50, 56)]
    got = said(texts, {"Hall": A_ROOM, "GIA": word})
    assert [(n.name, n.area) for n in got.names] == [("Hall", None)]


def test_a_homes_area_with_no_room_beside_it_is_still_a_homes():
    got = said([line("GIA 91.5 m²", 50, 50)], {"GIA 91.5 m²": HOME})
    assert [(n.name, n.area) for n in got.homes] == [("GIA", 91.5)] and not got.names and not got.lone_areas


@pytest.mark.parametrize("text", HOMES_AREA[:-1])
@pytest.mark.parametrize("word", [A_ROOM, UNSURE, NONE, None])
def test_an_internal_area_is_no_rooms_whatever_the_ai_calls_it_or_when_it_is_not_asked(text, word):
    texts = [line("Hall", 50, 50), line(text, 50, 53)]
    got = said(texts, {"Hall": A_ROOM, text: word}) if word else room_names(texts, PLAN)
    assert [(n.name, n.area) for n in got.names] == [("Hall", None)] and [t.text for _, t in got.lone_areas] == [text]


@pytest.mark.parametrize("text", ["Area: 4.04 m²", "Area 4.04 m2", "Floor area: 4.04 m²", "approx. 4.04 m²"])
@pytest.mark.parametrize("word", [NONE, None])
def test_a_plain_area_under_a_name_is_still_that_rooms(text, word):
    texts = [line("Hall", 50, 50), line(text, 50, 53)]
    got = said(texts, {"Hall": A_ROOM}) if word else room_names(texts, PLAN)
    assert [(n.name, n.area) for n in got.names] == [("Hall", 4.04)] and not got.lone_areas


def test_a_name_the_ai_was_not_asked_about_is_a_doubt_and_not_lost():
    texts = [line("Bedroom 1+2", 50, 50), line("Hall", 120, 50)]
    assert [t.text for _, t in asked(texts, PLAN)] == ["Hall"]
    got = said(texts, {"Hall": A_ROOM})
    assert [n.name for n in got.names] == ["Hall"] and [n.name for n in got.maybe] == ["Bedroom 1+2"] and not got.denied
    assert [(i, t.text) for i, t in got.unsure] == [("T2", "Bedroom 1+2")]


@pytest.mark.parametrize("text", ["Kitchen 12,5 m2", "Kitchen 12,5 m²", "Kitchen 12.5 m2 14.0 m2"])
def test_an_area_code_cannot_read_is_no_part_of_the_name(text):
    got = said([line(text, 50, 50)], {text: A_ROOM})
    assert [(n.name, n.area) for n in got.names] == [("Kitchen", None)] and [t.text for _, t in got.lone_areas] == [text]


@pytest.mark.parametrize("answer", [{}, {"Hall": "a fence"}])
def test_an_answer_missing_or_outside_the_four_words_is_refused(answer):
    hall = line("Hall", 50, 50)
    with pytest.raises(ValueError, match="T1"):
        room_names([hall], PLAN, {hall: w for w in answer.values()})


def test_with_no_answer_code_decides_alone_as_before():
    got = room_names([line("Hall", 50, 50), line("ZORBERY", 120, 50)], PLAN)
    assert [n.name for n in got.names] == ["Hall"] and [t.text for _, t in got.unsure] == ["ZORBERY"] and got.homes == got.denied == ()


@pytest.mark.parametrize(("printed", "space", "floor", "alone", "no_room"), [
    (91.5, 14.0, 150.0, False, True),            # a home's area in one of its rooms
    (20.0, 10.5, 150.0, False, False),           # a false wall may cut a room in two
    (21.1, 10.5, 150.0, False, True),            # over twice
    (60.0, 40.0, 61.0, False, True),             # fits the whole floor, not the space
    (60.0, 59.0, 61.0, False, False),            # fits its space: nearly the whole floor is one room
    (60.0, 40.0, 40.0, True, False)])
def test_a_print_that_cannot_be_its_spaces_own(printed, space, floor, alone, no_room):
    assert fits_no_room(printed, space, floor, alone) is no_room

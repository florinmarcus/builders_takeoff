"""Schedule rows and tags by code (ADR 0057, stage 2, N2 and N8). Made-up transcripts: no firm's text."""
import json

from extract import schedules as S

HEAD = ("## Title block\n- none\n\n## What is drawn where\n- a table\n\n## Notes\nnone\n\n## Dimensions\nnone\n\n"
        "## Tags and labels\nnone\n\n")


def _page(out, ref, file, page, tables=None, md=""):
    body = HEAD + "## Schedules\n" + (md or "none") + "\n\n## Unreadable\nnone\n"
    if tables is not None:
        body += "\n```json\n" + json.dumps({"kind": "schedule", "tables": tables}) + "\n```\n"
    meta = {"ref": ref, "file": file, "page": page}
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    (out / "transcripts" / f"{ref}.md").write_text(
        "---\n" + "".join(f"{k}: {json.dumps(v)}\n" for k, v in meta.items()) + "---\n\n" + body, encoding="utf-8")


DOOR_COLS = ["Door Ref.", "Location", "Fire Rating", "Size"]


def _job(tmp_path):
    out = tmp_path / "job"
    # a door schedule over two pages of one file: the second page prints no title and no headings
    _page(out, "P001", "doors.pdf", 1, [{"title": "Internal Door Schedule", "columns": DOOR_COLS, "rows": [
        ["First Floor", "", "", ""],
        ["D1-01", "Flat 1 entrance", "FD30S", "926 x 2040"],
        ["D1-02", "Flat 1 bedroom", "", "826 x 2040"]]}])
    _page(out, "P002", "doors.pdf", 2, [{"title": None, "columns": ["col1", "col2", "col3", "col4"], "rows": [
        ["D1-03", "Store", "FD30", "726 x 2040"],
        ["", "", "", ""]]}])
    # a window table headed "Door No.", with a level column and a count column; one tag twice
    _page(out, "P003", "windows.pdf", 1, [{"title": "Door schedule", "columns": ["Door No.", "Level", "Qty",
                                                                                 "Frame Materials"], "rows": [
        ["W 01", "Ground Floor", "2", "timber"],
        ["1W 01", "First Floor", "1", "timber"],
        ["1W 01", "First Floor", "", "aluminium"]]}])
    # markdown only (no json tables): a sanitary schedule
    _page(out, "P004", "sanitary.pdf", 1, tables=[], md=(
        "**Sanitary schedule**\n\n| Ref | Item | No. off |\n|---|---|---|\n| S1 | basin | 3 |\n| S2 | WC | x |\n"))
    return out


def test_n_rows_in_n_rows_out(tmp_path):
    res = S.schedule_rows(_job(tmp_path))
    by = {s["title"]: s for s in res["schedules"]}
    doors = [r for r in res["rows"] if r["schedule"] == by["Internal Door Schedule"]["id"]]
    assert [r["tag"] for r in doors] == ["D1-01", "D1-02", "D1-03"]          # band and blank rows are no rows
    assert by["Internal Door Schedule"]["pages"] == ["P001", "P002"]         # continuation joined
    assert doors[2]["page"] == "P002" and doors[2]["cells"]["Door Ref."] == "D1-03"   # the first page's columns
    assert len(res["rows"]) == 3 + 3 + 2
    assert len({r["id"] for r in res["rows"]}) == len(res["rows"])


def test_band_sets_storey_and_axes_from_columns(tmp_path):
    res = S.schedule_rows(_job(tmp_path))
    d = res["rows"][0]
    assert (d["storey"], d["storey_from"], d["band"]) == ("ff", "band", "First Floor")
    assert d["axes"] == {"location": "Flat 1 entrance", "fire": "FD30S"}


def test_mis_headed_table_is_kept_with_level_count_and_plural_columns(tmp_path):
    res = S.schedule_rows(_job(tmp_path))
    w = [r for r in res["rows"] if r["schedule"] == res["schedules"][1]["id"]]
    assert res["schedules"][1]["title"] == "Door schedule"                   # code never sets a kind
    assert [(r["tag_norm"], r["storey"], r["count"]) for r in w] == [("W01", "gf", 2), ("W01", "ff", 1),
                                                                      ("W01", "ff", 1)]
    assert w[0]["axes"]["material"] == "timber"
    assert len(w) == 3                                                       # one tag twice: both rows kept


def test_markdown_table_when_no_json_table_and_bad_count(tmp_path):
    res = S.schedule_rows(_job(tmp_path))
    s = [r for r in res["rows"] if r["page"] == "P004"]
    assert [(r["tag"], r["count"]) for r in s] == [("S1", 3), ("S2", 1)]
    assert any("not a number" in p for p in res["problems"])


def test_json_table_wins_over_markdown_on_one_page(tmp_path):
    out = tmp_path / "j"
    _page(out, "P001", "a.pdf", 1, [{"title": "Window schedule", "columns": ["Ref", "Level"],
                                     "rows": [["W01", "Ground"]]}],
          md="**Window schedule**\n\n| Ref | Level |\n|---|---|\n| W01 | Ground |\n")
    assert len(S.schedule_rows(out)["rows"]) == 1


def test_continuation_needs_the_next_page_of_the_same_file(tmp_path):
    out = tmp_path / "j"
    _page(out, "P001", "a.pdf", 1, [{"title": "Door schedule", "columns": DOOR_COLS, "rows": [["D01", "x", "", ""]]}])
    _page(out, "P002", "b.pdf", 1, [{"title": None, "columns": ["1", "2", "3", "4"], "rows": [["D02", "y", "", ""]]}])
    res = S.schedule_rows(out)
    assert len(res["schedules"]) == 2 and not res["schedules"][1]["headers_printed"]


def test_normalise_tag_strips_a_storey_prefix():
    assert S.normalise_tag("1W 05") == ("W05", "ff")
    assert S.normalise_tag("W1-05") == ("W05", "ff")
    assert S.normalise_tag("D0-12") == ("D12", "gf")
    assert S.normalise_tag("2D 01") == ("D01", "sf")
    assert S.normalise_tag("W-05") == ("W05", None)
    assert S.normalise_tag("ed-01") == ("ED01", None)
    assert S.normalise_tag("RFL 04") == ("RFL04", None)
    assert S.normalise_tag("WR-01") == ("WR01", None)


def test_tags_match_within_storey():
    rows = [{"id": "a", "tag_norm": "W05", "storey": "gf"}, {"id": "b", "tag_norm": "W05", "storey": "ff"}]
    assert [r["id"] for r in S.match_tag("W-05", "ff", rows)] == ["b"]      # first-floor plan: never the gf row
    assert [r["id"] for r in S.match_tag("W 05", "gf", rows)] == ["a"]
    assert [r["id"] for r in S.match_tag("1W05", "gf", rows)] == ["b"]      # the tag's own prefix wins
    assert S.match_tag("W-06", "ff", rows) == []


def test_revision_question_for_one_tag_in_two_schedules(tmp_path):
    out = tmp_path / "j"
    _page(out, "P001", "a.pdf", 1, [{"title": "Window schedule rev A", "columns": ["Ref", "Level"],
                                     "rows": [["W01", "Ground"]]}])
    _page(out, "P002", "b.pdf", 1, [{"title": "Window schedule rev B", "columns": ["Ref", "Level"],
                                     "rows": [["W01", "Ground"]]}])
    q = S.schedule_rows(out)["revision_questions"]
    assert q == [{"tag": "W01", "storey": "gf", "rows": ["sch1.r1", "sch2.r1"]}]

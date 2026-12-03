"""ADR 0028 step 1: the page list, rendering and the text layer, on small PDFs made here."""
import json

import pytest

pytest.importorskip("pypdfium2")
pytest.importorskip("pdfplumber")

from extract import pages as P  # noqa: E402

PT_PER_MM = 72 / 25.4


def make_pdf(path, sheets):
    """A minimal PDF: sheets = [(w_mm, h_mm, [(x_mm, y_mm_from_top, text)], n_lines)]."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for w_mm, h_mm, texts, n_lines in sheets:
        w, h = w_mm * PT_PER_MM, h_mm * PT_PER_MM
        ops = []
        for x, y, t in texts:
            ops.append(f"BT /F1 10 Tf {x * PT_PER_MM:.1f} {h - y * PT_PER_MM:.1f} Td ({t}) Tj ET")
        for i in range(n_lines):
            ops.append(f"{10 + i % 50} {10 + i // 50} m {60 + i % 50} {10 + i // 50} l S")
        stream = "\n".join(ops).encode()
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream.decode()}\nendstream")
        content = len(objs)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w:.1f} {h:.1f}] "
                    f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content} 0 R >>")
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(out)


@pytest.fixture
def job(tmp_path):
    j = tmp_path / "job"
    j.mkdir()
    make_pdf(j / "b-plan.pdf", [(841, 594, [(100, 50, "W-01"), (200, 50, "1022"), (300, 80, "OVERALL")], 10)])
    make_pdf(j / "A-spec.pdf", [(210, 297, [(20, 20, "Specification")], 0),
                                (210, 297, [(20, 20, "Page two")], 400)])
    (j / "notes.txt").write_text("not a pdf")
    return j


def test_every_page_listed_in_name_order_with_refs(job):
    ps = P.list_pages(job)
    assert [(p["ref"], p["file"], p["page"]) for p in ps] == [
        ("P001", "A-spec.pdf", 1), ("P002", "A-spec.pdf", 2), ("P003", "b-plan.pdf", 1)]
    assert (ps[2]["w_mm"], ps[2]["h_mm"]) == (841, 594)
    assert ps[0]["text_chars"] > 0 and len(ps[0]["sha256"]) == 64 and ps[0]["sha256"] == ps[1]["sha256"]


def test_drawing_by_size_or_many_lines(job):
    ps = {p["ref"]: p for p in P.list_pages(job)}
    assert ps["P003"]["drawing"] is True            # A1
    assert ps["P001"]["drawing"] is False           # A4 text
    assert ps["P002"]["drawing"] is True            # A4 with 400 vector lines
    assert ps["P002"]["vector_lines"] == 400


def test_words_have_mm_boxes_from_top_left(job):
    ws = {w["text"]: w for w in P.words_of(job / "b-plan.pdf", 1)}
    assert set(ws) >= {"W-01", "1022", "OVERALL"}
    assert ws["W-01"]["x0"] == pytest.approx(100, abs=1) and ws["W-01"]["y1"] == pytest.approx(50, abs=2)
    assert ws["1022"]["upright"] is True


def test_tile_grid_covers_and_never_exceeds():
    grid = P.tile_grid(4967, 3508)
    assert len(grid) == 6 and (grid[-1][2] + P.TILE_PX, grid[-1][3] + P.TILE_PX) == (4967, 3508)
    assert P.tile_grid(1500, 900) == [(0, 0, 0, 0)]


def test_build_renders_drawing_pages_only(job, tmp_path):
    out = tmp_path / "out"
    ps = P.build(job, out, do_render=True)
    saved = json.loads((out / "pages.json").read_text())
    assert saved["schema"] == "pages.v1" and len(saved["pages"]) == 3
    plan = out / "pages" / "P003"
    assert (plan / "overview.png").exists() and (plan / "words.json").exists()
    r = next(p for p in ps if p["ref"] == "P003")["render"]
    assert len(r["tiles"]) == 6 and all((plan / t["name"]).exists() for t in r["tiles"])
    assert not (out / "pages" / "P001").exists()


def test_rotated_words_read_the_right_way_both_ways():
    from extract.pages import word_text
    up = [{"text": c, "top": 10 - i, "matrix": (0, 1, -1, 0, 0, 0)} for i, c in enumerate("1440")]   # bottom to top
    down = [{"text": c, "top": i, "matrix": (0, -1, 1, 0, 0, 0)} for i, c in enumerate("2483")]      # top to bottom
    assert word_text({"text": "0441", "upright": False, "chars": list(reversed(up))}) == "1440"
    assert word_text({"text": "x", "upright": False, "chars": down}) == "2483"
    assert word_text({"text": "W-09", "upright": True, "chars": []}) == "W-09"

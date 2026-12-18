"""The page kind (design: bim-reader.md, "Which pages the real-plan run reads"), on tiny PDFs drawn by code: perfect
vector, mixed (a picture over the drawing; text with no text layer), picture. Red first.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

pymupdf = pytest.importorskip("pymupdf")

import real_run as rr

K = 72 / 25.4
WORDS = "GROUND FLOOR PLAN SCALE 1:50"


def page(tmp_path, name, image_share=0.0, text=True, vectors=True):
    doc = pymupdf.open()
    pg = doc.new_page(width=420 * K, height=297 * K)
    if vectors:
        for i in range(40):
            pg.draw_line((40 * K, (40 + i * 5) * K), (300 * K, (40 + i * 5) * K), width=0.5)
    if text:
        pg.insert_text((20 * K, 20 * K), WORDS, fontsize=6)
    if image_share:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), 0)
        pix.set_rect(pix.irect, (150, 150, 150))
        w = 420 * image_share
        pg.insert_image(pymupdf.Rect(30 * K, 30 * K, (30 + w) * K, (30 + 297) * K), pixmap=pix)
    path = tmp_path / f"{name}.pdf"
    doc.save(path)
    return path


def test_vectors_and_a_text_layer_are_a_perfect_vector_page(tmp_path):
    assert rr.page_kind(page(tmp_path, "perfect")) == "perfect vector"


def test_a_small_logo_still_leaves_a_perfect_vector_page(tmp_path):
    assert rr.page_kind(page(tmp_path, "logo", image_share=0.015)) == "perfect vector"


def test_a_picture_over_part_of_the_drawing_is_mixed(tmp_path):
    assert rr.page_kind(page(tmp_path, "part", image_share=0.3)) == "mixed"


def test_text_with_no_text_layer_is_mixed(tmp_path):
    assert rr.page_kind(page(tmp_path, "outlines", text=False)) == "mixed"


def test_a_page_that_is_mostly_a_picture_is_a_picture(tmp_path):
    assert rr.page_kind(page(tmp_path, "picture", image_share=0.9, vectors=False)) == "picture"


def test_a_page_with_text_but_no_drawing_is_not_a_perfect_vector_page(tmp_path):
    assert rr.page_kind(page(tmp_path, "text only", vectors=False)) != "perfect vector"

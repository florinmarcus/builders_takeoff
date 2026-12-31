"""Scratch (W1.272): one marked plan a storey, with the rooms, doors and walls of the list by the same ids.

    python proto/w1272/marked.py HOUSE.json OUT_DIR
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pymupdf

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from proto.w1272.house import plan_page, shown

PT, ZOOM, TOP = 72 / 25.4, 1.6, 40
AGREE, ASK, NONE, EYE = (0.1, 0.6, 0.25), (0.9, 0.5, 0.0), (0.45, 0.45, 0.45), (0.0, 0.5, 0.65)
WALL, OUTER, DOOR, WINDOW = (0.45, 0.1, 0.6), (0.1, 0.25, 0.75), (0.8, 0.05, 0.1), (0.0, 0.5, 0.5)


def tone(r: dict) -> tuple:
    return NONE if not r["listed"] else AGREE if r["clear"] else EYE if r["eye"] else ASK


def main(path: Path, out: Path) -> None:
    house, got = json.loads(path.read_text(encoding="utf-8")), json.loads((out / "list.json").read_text(encoding="utf-8"))
    for s in house["storeys"]:
        x0, y0, x1, y1 = [v * PT for v in s["box_mm"]]
        page = plan_page(house, s)
        pix = page.get_pixmap(dpi=250, clip=pymupdf.Rect(x0, y0, x1, y1))
        doc = pymupdf.open()
        new = doc.new_page(width=(x1 - x0) * ZOOM, height=(y1 - y0) * ZOOM + TOP)
        new.insert_image(pymupdf.Rect(0, TOP, new.rect.width, new.rect.height), stream=pix.tobytes("png"))

        def at(p, s=s, x0=x0, y0=y0):
            return pymupdf.Point((p[0] * 1000 / s["scale"] * PT - x0) * ZOOM, (-p[1] * 1000 / s["scale"] * PT - y0) * ZOOM + TOP)
        mine = {n: {i: v for i, v in got[n].items() if v["storey"] == s["name"]} for n in ("rooms", "walls", "doors", "holes")}
        floor = {x["elements"][0]: x["quantity"] for x in got["lines"] if x["item"] == "Floor area" and x["what"] != "All rooms listed"}
        taken: list[pymupdf.Rect] = []
        for r in mine["rooms"].values():
            shape = new.new_shape()
            for loop in r["loops"]:
                shape.draw_polyline([at(p) for p in loop + loop[:1]])
            colour = tone(r)
            shape.finish(color=colour, fill=colour, fill_opacity=0.16, stroke_opacity=0.9, width=1.2, even_odd=True)
            shape.commit()
        for x in mine["holes"].values():                      # nothing to stand on: crossed through, as a drawing does it
            c = [at(p) for p in x["outline"]]
            new.draw_polyline(c + c[:1], color=EYE, width=1.6, dashes="[5 3] 0")
            for n in range(len(c) // 2):
                new.draw_line(c[n], c[n + len(c) // 2], color=EYE, width=0.8, dashes="[5 3] 0")
        for w in mine["walls"].values():
            new.draw_line(at(w["start"]), at(w["end"]), color=OUTER if w["external"] else WALL, width=2.2)

        for block in page.get_text("dict")["blocks"]:          # the plan's own large words stay in sight
            for span in (z for ln in block.get("lines", ()) for z in ln["spans"] if z["size"] > 9):
                b = pymupdf.Rect(span["bbox"]) * page.rotation_matrix
                b.normalize()
                taken.append(pymupdf.Rect((b.x0 - x0) * ZOOM, (b.y0 - y0) * ZOOM + TOP, (b.x1 - x0) * ZOOM, (b.y1 - y0) * ZOOM + TOP))

        def label(lines, spots, colour, size, fill=(1, 1, 1)):
            wide = max(pymupdf.get_text_length(t, fontname="hebo", fontsize=size) for t in lines) + 5
            high = len(lines) * size * 1.15 + 3
            box = None
            for p in spots:
                here = pymupdf.Rect(p.x - wide / 2, p.y - high / 2, p.x + wide / 2, p.y + high / 2)
                if not any(here.intersects(t) for t in taken) and here in new.rect:
                    box = here
                    break
            box = box or pymupdf.Rect(spots[0].x - wide / 2, spots[0].y - high / 2, spots[0].x + wide / 2, spots[0].y + high / 2)
            if math.dist(((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2), spots[0]) > 1.2 * high:
                new.draw_line(spots[0], pymupdf.Point((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2), color=colour, width=0.6)
            taken.append(box)
            new.draw_rect(box, color=colour, fill=fill, fill_opacity=0.92, width=0.8)
            for n, t in enumerate(lines):
                new.insert_text((box.x0 + 2.5, box.y0 + (n + 1) * size * 1.12), t, fontname="hebo", fontsize=size, color=colour)

        def around(p, reach):
            return [p] + [pymupdf.Point(p.x + math.cos(a / 8 * math.pi) * d, p.y + math.sin(a / 8 * math.pi) * d) for d in reach for a in range(16)]
        for i, r in sorted(mine["rooms"].items(), key=lambda x: -floor.get(x[0], 0)):
            mid = _inside(r["loops"][0])
            text = [shown(i)] + ([f"{floor[i]:.2f} m2"] if i in floor else ["not in the list"])
            big = floor.get(i, 0) > 1.5
            label(text, around(at(mid), (12, 24, 36, 50, 70, 90)), tone(r), 10 if big else 7)
        for i, x in mine["holes"].items():
            c = [at(p) for p in x["outline"]]
            label([shown(i), "no floor"], around(pymupdf.Point(sum(p.x for p in c) / len(c), sum(p.y for p in c) / len(c)), (14, 28, 44, 60)), EYE, 9)
        for i, d in mine["doors"].items():
            label([shown(i, d["kind"]) + (f" ({d['mark']})" if d["mark"] else "")], around(at(d["at"]), (12, 20, 30, 42, 55, 70)), ASK if not d["clear"] else WINDOW if d["kind"] == "window" else DOOR, 7.5)
        for i, w in sorted(mine["walls"].items(), key=lambda x: -math.dist(x[1]["start"], x[1]["end"])):
            a, b = at(w["start"]), at(w["end"])
            spots = [a + (b - a) * t for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8)]
            label([shown(i)], spots[:1] + spots[1:] + around(spots[0], (14, 24, 36, 50, 66, 84, 100))[1:], OUTER if w["external"] else WALL, 6.5)
        new.insert_text((10, 17), f"{got['job']}, {s['name'].lower()}: what is in the list. Draft: nobody has checked it.", fontname="hebo", fontsize=13)
        x = 10
        for text, colour in (("room: two readings agree on its floor", AGREE), ("room: floor partly read by eye", EYE), ("room or door: a question", ASK), ("space not in the list", NONE), ("dashed: hole in the floor", EYE), ("inside wall", WALL), ("outside wall", OUTER), ("door", DOOR), *([("window: looked for once", WINDOW)] if any(d["kind"] == "window" for d in mine["doors"].values()) else [])):
            new.draw_rect(pymupdf.Rect(x, 24, x + 9, 33), color=colour, fill=colour)
            new.insert_text((x + 13, 32), text, fontsize=9)
            x += 22 + pymupdf.get_text_length(text, fontsize=9)
        stem = out / f"{got['job']} marked plan {s['name'].lower()}"
        doc.save(f"{stem}.pdf", deflate=True)
        new.get_pixmap(dpi=130).save(f"{stem}.png")
        print(f"{stem}.pdf")


def _inside(loop):
    """A point well inside: the middle of the widest free run on a few level lines."""
    ys = [p[1] for p in loop]
    best = (-1.0, loop[0])
    for n in range(1, 12):
        y = min(ys) + (max(ys) - min(ys)) * (n / 12 + 0.001)
        xs = sorted(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in zip(loop, loop[1:] + loop[:1], strict=True) if (a[1] > y) != (b[1] > y))
        for a, b in zip(xs[::2], xs[1::2], strict=False):
            room = min((b - a) / 2, y - min(ys), max(ys) - y)
            best = max(best, (room, ((a + b) / 2, y)))
    return best[1]


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

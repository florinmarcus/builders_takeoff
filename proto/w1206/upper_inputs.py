"""W1.213 (scratch): the inputs for tracing an upper storey's outside wall, made as the ground floor's were.

One upper floor plan is handled as its own "plan key", `<job>.<storey number>` (ground is 0, so F-0xx.1 is the first
floor): its page alone as a PDF, and the grid picture cropped to that floor's plan, drawn by proto3 at the sheet's
scale. Which sheet holds which floor is a JSON file outside git (firm file names stay there), W1213_CFG:
    {"<job>": {"1": {"file": "<floor plan pdf>", "page": 1, "scale": 50, "kind": "vector",
                     "crop": [x0, y0, x1, y1] or null}}}
`crop` is in metres of proto3.render's own picture (as rebuild_inputs.CROP); null takes the render as it is.

    W1213_S=<new scratch root> W1213_CFG=<cfg.json> uv run --group bim --with pillow python proto/w1206/upper_inputs.py

Writes <root>/w186/pages/<key>.pdf, <root>/w193/inputs/<key>/{plan.pdf, plan_grid.png}, <root>/w193/inputs/<key>_grid.json.
"""
import json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pymupdf, proto3


def key(job, storey): return f"{job}.{storey}"


def load(cfg):
    """Register every plan key's scale with proto3. Returns {key: its cfg entry}."""
    out = {}
    for job, floors in cfg.items():
        for s, v in floors.items():
            proto3.SCALES[key(job, s)] = v["scale"]; out[key(job, s)] = v
    return out


def main():
    S = os.environ["W1213_S"]; keys = load(json.load(open(os.environ["W1213_CFG"]))); I = f"{S}/w193/inputs"
    for x in (f"{S}/w186/pages", f"{S}/w188", I): os.makedirs(x, exist_ok=True)
    proto3.S, proto3.OUT = S, f"{S}/w188"
    for k, v in keys.items():
        src = pymupdf.open(v["file"]); one = pymupdf.open(); one.insert_pdf(src, from_page=v["page"] - 1, to_page=v["page"] - 1)
        one.save(proto3.pdf(k)); pg = pymupdf.open(proto3.pdf(k))[0]
        proto3.render(k); g = json.load(open(f"{proto3.OUT}/{k}_grid.json")); c = g["clip"]
        if v.get("crop"):
            f = 72 / g["dpi"] * g["px_m"]; x0, y0, x1, y1 = v["crop"]
            r = pymupdf.Rect(c[0] + x0 * f, c[1] + y0 * f, min(pg.rect.x1, c[0] + x1 * f), min(pg.rect.y1, c[1] + y1 * f))
            proto3._draw(k, pg, r, g["dpi"])
        os.makedirs(f"{I}/{k}", exist_ok=True)
        shutil.copy(f"{proto3.OUT}/{k}_grid.png", f"{I}/{k}/plan_grid.png"); shutil.copy(f"{proto3.OUT}/{k}_grid.json", f"{I}/{k}_grid.json")
        shutil.copy(proto3.pdf(k), f"{I}/{k}/plan.pdf")
        print(k, json.load(open(f"{I}/{k}_grid.json"))["size"], flush=True)


if __name__ == "__main__":
    main()

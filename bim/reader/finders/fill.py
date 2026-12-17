"""FillFinder: a wall drawn as a filled outline, solid or grey; any outline shape (design: bim-reader.md)."""
from __future__ import annotations

from bim.reader.candidates import Drawing, WallCandidate
from bim.reader.finders.geometry import face_pair, inside_polygon
from bim.reader.tolerances import TOL


class FillFinder:
    id = "fill"

    def find(self, d: Drawing) -> list[WallCandidate]:
        fills = set(d.profile.fills)
        lo, hi = (d.mm(v) for v in TOL["thickness_m"])
        out = []
        for o in d.vectors.outlines:
            if o.fill is None or o.fill not in fills:
                continue
            c = o.corners
            edges = list(zip(c, c[1:] + c[:1]))
            seen = []
            for i in range(len(edges)):
                for j in range(i + 1, len(edges)):
                    got = face_pair(edges[i], edges[j], lo, hi, d.mm(TOL["same_line_m"]))
                    if got is None:
                        continue
                    fa, fb, _ = got
                    mid = ((fa[0][0] + fa[1][0] + fb[0][0] + fb[1][0]) / 4,
                           (fa[0][1] + fa[1][1] + fb[0][1] + fb[1][1]) / 4)
                    if not inside_polygon(mid, c):
                        continue
                    key = frozenset((round(p[0], 2), round(p[1], 2)) for p in (*fa, *fb))
                    if key in seen:
                        continue
                    seen.append(key)
                    out.append(WallCandidate(f"fill:{o.path}:{i}-{j}", self.id, "unknown", fa, fb, (o.path,),
                                             f"fill {o.fill}"))
        return out

"""W1.206 step 2 run (scratch): prog.py with the new prompt versions, read from the files beside this script
(prompt_stage1_v6.txt: parts of the building, each with its storey heights; prompt_stage2_v2.txt: each wall's part).
Everything else is prog.py unchanged. Set W1206_S (scratch root with the inputs) and W206_OUT (a new run folder).

    W1206_S=<root> W206_OUT=<root>/w206/run2 python proto/w1206/prog2.py 4 F-007 F-008 F-009 F-012 F-013
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import prog

p1 = open(f"{HERE}/prompt_stage1_v6.txt").read(); p2 = open(f"{HERE}/prompt_stage2_v2.txt").read()
assert p1.startswith(prog.CARD_LINE), "stage 1 v6 starts with the job card line"
prog.P1, prog.P2, prog.PROMPT_ID = p1[len(prog.CARD_LINE):], p2, "stage1-v6-parts+stage2-v2-part"


def shape1(d):
    try:
        assert isinstance(d["building"], dict) and isinstance(d["unsure"], list) and d["parts"]
        for t in d["wall_types"]: assert {"id", "thickness_mm", "source"} <= set(t)
        for p in d["parts"]:
            assert p["id"] and isinstance(p["heights"], list)
            for h in p["heights"]: assert {"storey", "height_mm", "source"} <= set(h)
        return None
    except Exception:
        return "stage 1 shape: building, wall_types (id, thickness_mm, source), parts (id, heights: storey, height_mm, source), unsure"


def shape2(d):
    why = _shape2(d)
    if why: return why
    return None if all("part" in w for w in d["walls"]) else "stage 2 shape: every wall has a part (an id from stage 1, or null)"


_shape2, prog.shape1, prog.shape2 = prog.shape2, shape1, shape2

if __name__ == "__main__":
    assert "W206_OUT" in os.environ, "set W206_OUT to a new run folder, so the first runs are kept"
    jobs = sys.argv[2:]; tasks = [(j, "S", n) for j in jobs for n in range(1, int(os.environ.get("W206_N", "2")) + 1)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for r in ex.map(lambda t: prog.one(*t), tasks): print(r, flush=True)

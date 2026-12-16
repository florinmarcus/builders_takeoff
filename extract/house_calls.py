"""The house's model tasks as typed functions (ADR 0064). The caller passes a HouseJob and typed values and gets
typed answers; prompts, parsing and checks live here (extract.tasks.run_task: fixes in the task's own session, at
most 2, then ModelAnswerError: the job's house stage fails).

```
HouseJob(key set, nodes, enums, entry views, prompt parts, sheet facts, grounds, context, tags)
   ├─ frame(hj, part)                          -> FrameAnswer    part: plan | faces | roof (v15), None: whole (v14)
   │     checks: every figure computes (compute_frame), every source grounded (ground)
   └─ measure_entries(hj, part, views, frame)  -> EntriesAnswer  part: sub | env | int | svc (v15)
         checks: validate_results on its entries, grounding, blind sheets (extract/measurement/)
         doubts (soft, W1.55): wet rooms and symbol counts against the scan (measurement/services.py): fix turns,
                never a failure; what is left becomes a count question (house8.services_questions); a legend
                item no count names (W1.92) is left to validate_house, which refuses the house
         W1.93: internal walls short of the wall runs of every thickness class, an external wall on a wall run
                (measurement/walls.py): sent back once as doubts; still there, a house problem (validate_house)
         W1.108: RWP tags, masonry schedule rows and the printed floor build-up a quantity leaves uncited
                (measurement/coverage.py): sent back once as doubts; still there, a code question
                (house8.coverage_questions); W1.116 adds F: an external works run or area asked or assumed
                while the site plan prints dimensions naming it, quoted from the transcript's Dimensions lines
         W1.107: wall finishes against the lining faces, ceilings against the printed room areas, room perimeters
                from code rooms (measurement/finishes.py): sent back once as doubts; still there, a code question
                (house8.settle), never a refusal
         W1.114: an entry asked as an overlap with a layer of its own build-up (measurement/carry.py): sent back
                once; still asked, code carries the sibling layer's area (house8.build, carry). A companion count
                (tray, screen, cold or waste point) short of its counted parents on a storey: sent back once naming
                the parents and rooms; still short, a code question (house8.implied_questions), never a count
         W1.121: a roof layer off the slope or plan of the roof parts it cites, or a VCL missing from a part the
                roof insulation lies on (measurement/roof.py): sent back once; still there, a code question
                (house8.settle, kind `roof_layer`), never a number; W1.122 adds the gutter, fascia and eaves runs
                (with the verges) short of the wall line a wall-line roof plan measures (kind `roof_edge`)
   frame, roof part (W1.122): roof parts over a wall-line roof plan (RP- outline wall_line) adding no overhang, or a
                flat part among them on a guessed figure (measurement/roof.py frame_findings): sent back once;
                still there, a code question (house8.settle, kind `roof_frame`); the plan call likewise for a
                storey height under 1.5 m (house8.low_heights, kind `frame`)
```
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypedDict

from extract.measurement import validate as MV
from extract.measurement.carry import implied_doubts, layer_doubts
from extract.measurement.coverage import coverage_problems
from extract.measurement.services import services_problems
from extract.measurement.finishes import finish_findings, printed_room_areas
from extract.measurement.roof import frame_findings, roof_findings
from extract.measurement.walls import wall_doubts
from extract.tasks import Reply, run_task


class FrameItem(TypedDict, total=False):
    id: str
    kind: str
    storey: str
    expr: str
    value: float
    refs: list[str]
    basis: str


class Assumption(TypedDict, total=False):
    id: str
    text: str
    value: float
    refs: list[str]


class FrameAnswer(TypedDict, total=False):
    frame: list[FrameItem]
    assumptions: list[Assumption]
    questions: list[dict]


class EntriesAnswer(TypedDict, total=False):
    results: list[dict]
    quantities: list[dict]
    tags: list[dict]
    changelog: list[dict]
    questions: list[dict]
    assumptions: list[Assumption]


@dataclass
class HouseJob:
    """What every house task of one job reads; `log` gets one row per model turn (house _meta.calls)."""
    ks: dict
    nodes: dict
    enums: dict
    entries: dict
    views: dict
    head: str
    frame_text: str
    entries_text: str
    facts: dict
    grounds: dict
    context: str
    tags: list
    log: list[dict] = field(default_factory=list)

    def turn(self, name: str, chars: int):
        def log(attempt: int, r: Reply) -> None:
            self.log.append({"call": name, "attempt": attempt, "chars": chars, "cost_usd": r.cost,
                             "seconds": round(r.seconds, 1)})
        return log


def _dict_lists(obj: dict, keys: tuple[str, ...]) -> list[str]:
    errs = []
    for k in keys:
        v = obj.get(k)
        if v is not None and not isinstance(v, list):
            errs.append(f"`{k}` must be a list")
        for i, x in enumerate(v if isinstance(v, list) else []):
            if not isinstance(x, dict):
                errs.append(f"{k}[{i}] must be an object")
    return errs


def frame(model, hj: HouseJob, part: str | None, text: str | None = None) -> FrameAnswer:
    """The frame (outlines, girth, heights, faces, roof parts) of the whole job, or one part of it (v15)."""
    from extract import house8 as H8
    p = H8.frame_prompt(hj.head, text if text is not None else hj.frame_text, hj.ks, list(hj.views.values()),
                        hj.context, facings=part in (None, "faces"))

    def parse(obj):
        return obj, _dict_lists(obj, ("frame", "assumptions", "questions"))

    def check(ans: FrameAnswer) -> list[str]:
        fr = [f for f in ans.get("frame") or [] if isinstance(f, dict)]
        probs = H8.compute_frame(fr)
        return probs + MV.ground({"frame": fr, "assumptions": ans.get("assumptions")}, hj.facts, hj.grounds)["problems"]
    roof_sent: list[bool] = []                            # W1.122: the roof parts send-back goes once

    def doubts(ans: FrameAnswer) -> list[str]:            # W1.122: roof parts against a wall-line roof plan,
        if roof_sent:                                     # storey heights under 1.5 m
            return []
        fr = [dict(f) for f in ans.get("frame") or [] if isinstance(f, dict)]
        H8.compute_frame(fr)
        out = H8.low_heights(fr) if part in (None, "plan") else []
        if part in (None, "roof"):
            out += frame_findings(fr, hj.grounds, ans.get("assumptions") or [])
        if out:
            roof_sent.append(True)
        return [f"W1.122 {t}" for t in out]
    name = "frame" if part is None else f"frame-{part}"
    return run_task(model, f"{hj.ks.get('job')} house: {name}", p, parse, check, log=hj.turn(name, len(p)),
                    soft=doubts)


def measure_entries(model, hj: HouseJob, part: str, views: list[dict], frame_items: list[dict],
                    frame_values: dict) -> EntriesAnswer:
    """The quantities of one part's entries (sub, env, int, svc), from the joined frame."""
    from extract import house8 as H8
    p = H8.entries_prompt(hj.head, hj.entries_text, hj.ks, views, frame_items, hj.tags, hj.context)
    mine = {v["entry"] for v in views}
    measured = {e["id"] for e in MV.to_measure(hj.ks, hj.nodes)}     # other calls' entries are not this one's

    def parse(obj):
        return obj, _dict_lists(obj, ("results", "quantities", "tags", "changelog", "questions", "assumptions"))

    def check(ans: EntriesAnswer) -> list[str]:
        res, qs, tg, cl, _ = H8.take_entries(ans, part, hj.nodes, hj.entries, frame_values)
        qs, _ = H8.split_checks(qs)
        H8.storey_wall_refs(qs, hj.grounds)               # W1.101: WR-P002 -> WR-P002:ff by the quantity's storey
        sub = {"entries": [hj.entries[i] for i in mine] + [e for e in hj.ks.get("entries") or []
                                                          if e["id"] not in mine and e.get("outcome") != "listed"
                                                          and e["id"] not in measured],
               "questions": hj.ks.get("questions") or []}     # W1.59 C6: a type-only question entry is measured
        h = {"results": res, "quantities": qs, "tags": tg, "changelog": cl,
             "questions": [{"entry": i, "kind": "count"} for i in mine]}       # count questions: code adds them
        g = MV.ground({"quantities": qs, "assumptions": ans.get("assumptions")}, hj.facts, hj.grounds)
        return (MV.validate_results(sub, h, hj.nodes, hj.enums) + g["problems"]
                + MV.blind_sheets(qs, H8.blind_pages(hj.facts)))

    walls_sent: list[bool] = []                           # W1.93: the wall runs send-back goes once
    cover_sent: list[bool] = []                           # W1.108: the coverage send-back goes once
    finish_sent: list[bool] = []                          # W1.107: the finishes send-back goes once
    layers_sent: list[bool] = []                          # W1.114: the layers of one build-up send-back goes once
    implied_sent: list[bool] = []                         # W1.114: the implied counts send-back goes once
    roof_sent: list[bool] = []                            # W1.121: the roof layers send-back goes once
    wr = {k: v for k, v in hj.grounds.items() if str(k).startswith("WR-")}
    rooms = printed_room_areas(hj.facts, wr)
    one = len([b for b in hj.ks.get("buildings") or [] if (b.get("id") if isinstance(b, dict) else b) != "site"]) <= 1

    def doubts(ans: EntriesAnswer) -> list[str]:          # W1.55: counts against the scan; fixed or asked, never fail
        res, qs, _, _, qq = H8.take_entries(ans, part, hj.nodes, hj.entries, frame_values)
        h = {"results": res, "quantities": H8.split_checks(qs)[0], "questions": qq}
        out = services_problems({"entries": [hj.entries[i] for i in mine]}, h, hj.nodes, hj.grounds,
                                hj.ks.get("entries"))           # W1.100: an item of another call's entry too
        if not walls_sent:
            walls = wall_doubts({"entries": [hj.entries[i] for i in mine]}, hj.nodes, h["quantities"], res,
                                frame_items, wr)
            if walls:
                walls_sent.append(True)
                out += walls
        if not cover_sent:
            cover = coverage_problems({"entries": [hj.entries[i] for i in mine]},
                                      dict(h, assumptions=ans.get("assumptions") or []), hj.nodes, hj.facts,
                                      hj.ks.get("entries"))
            if cover:
                cover_sent.append(True)
                out += cover
        if not finish_sent:
            fin = finish_findings({"entries": [hj.entries[i] for i in mine]}, hj.nodes, h["quantities"], frame_items,
                                  hj.grounds, rooms, one)
            if fin:
                finish_sent.append(True)
                out += [f"W1.107 {t}" for t in fin]
        if not layers_sent:
            lay = layer_doubts({"entries": [hj.entries[i] for i in mine]}, hj.nodes,
                               {"results": res, "quantities": h["quantities"]})
            if lay:
                layers_sent.append(True)
                out += [f"W1.114 {t}" for t in lay]
        if not implied_sent:
            imp = implied_doubts({"entries": [hj.entries[i] for i in mine]}, hj.nodes,
                                 {"results": res, "quantities": h["quantities"]})
            if imp:
                implied_sent.append(True)
                out += [f"W1.114 {t}" for t in imp]
        if not roof_sent:
            roof = roof_findings({"entries": [hj.entries[i] for i in mine], "buildings": hj.ks.get("buildings")},
                                 hj.nodes, h["quantities"], frame_items, hj.grounds)
            if roof:
                roof_sent.append(True)
                out += [f"W1.121 {t}" for _, t in roof]
        return out
    return run_task(model, f"{hj.ks.get('job')} house: {part}", p, parse, check, log=hj.turn(part, len(p)),
                    soft=doubts)

"""W1.217 (scratch): the same run (replay7.py's scores7.json) scored a second time, against a fresh copy of the
calibrated take-offs. Kept apart from the first table, which is like for like with W1.215 (the calibrated files that
step used). Plain code; changes no number of ours.

The fresh files are each job's calibrated take-off as `evals.expected_set.require` returns it (it refuses an
unapproved or changed one), written to <W1217_NEWKEY>/key-<job>.json by hand before this runs. Where a calibrated
line was replaced by split lines (W1.214), the outside-wall line takes its place: RELINE below. Nothing is doubled
or halved to fit: our block figure is one face, and a line that counts both leaves is scored as it is.

    W1217_OUT=<replay7.py's folder> W1217_NEWKEY=<folder of fresh key files> python proto/w1206/score7b.py
"""
import json, os

OUT = os.environ["W1217_OUT"]; NEW = os.environ["W1217_NEWKEY"]
RELINE = {"F-013": {"X40": ["TR60.out"], "X43": ["TR78.out"]}}       # old line id -> the outside-wall line(s) now
BANDS = ((10, "within 10%"), (25, "within 25%"), (50, "within 50%"))


def band(ours, key):
    pct = abs(100 * (ours - key) / key)
    return next((name for top, name in BANDS if pct <= top), "over 50%")


if __name__ == "__main__":
    d = json.load(open(f"{OUT}/scores7.json")); tot = {"saved": {}, "fresh": {}}; out = {}
    for job, v in d.items():
        if job == "totals": continue
        key = {l["id"]: l for l in json.load(open(f"{NEW}/key-{job}.json"))["lines"]}
        rows = []
        for l in v["lines"]:
            ids = [n for i in l["ids"] for n in RELINE.get(job, {}).get(i, [i])]
            missing = [i for i in ids if i not in key]
            assert not missing, f"{job}: {missing} not in the fresh calibrated take-off"
            k = round(sum(key[i]["quantity"] for i in ids), 3)
            row = dict(ids=l["ids"], fresh_ids=ids, unit=l["unit"], saved_key=l["key"], fresh_key=k, changed=ids != l["ids"] or abs(k - l["key"]) > 1e-6,
                       ours=l["now"], saved_pct=l["pct"], saved_bands=l["now_bands"],
                       fresh_pct=[round(100 * (o - k) / k, 1) for o in l["now"]], fresh_bands=[band(o, k) for o in l["now"]])
            for c, bs in (("saved", row["saved_bands"]), ("fresh", row["fresh_bands"])):
                for b in bs: tot[c][b] = tot[c].get(b, 0) + 1
            rows.append(row); print(job, row)
        out[job] = rows
    print("totals per band (per run):", json.dumps(tot, indent=1))
    out["totals"] = tot
    json.dump(out, open(f"{OUT}/scores7b.json", "w"), indent=1)

"""Did a headless call read plan.pdf? From the session's own tool log: a Read of *.pdf whose result is not an error."""
import glob, json, os, sys
def pdf_read(sid):
    f = glob.glob(os.path.expanduser(f"~/.claude/projects/*/{sid}.jsonl"))
    if not f: return None
    uses, ok, other = {}, False, []
    for l in open(f[0]):
        d = json.loads(l); m = d.get("message", {})
        if not isinstance(m, dict) or not isinstance(m.get("content"), list): continue
        for c in m["content"]:
            if c.get("type") == "tool_use": uses[c["id"]] = (c["name"], json.dumps(c["input"]))
            if c.get("type") == "tool_result" and c.get("tool_use_id") in uses:
                name, inp = uses[c["tool_use_id"]]
                if name == "Read" and ".pdf" in inp and not c.get("is_error"): ok = True
                if name != "Read" or c.get("is_error"): other.append((name, bool(c.get("is_error"))))
    return {"pdf_read": ok, "refused_or_other": other}
if __name__ == "__main__":
    from collections import Counter
    recs = [json.loads(l) for l in open(sys.argv[1])]
    c = Counter()
    for r in recs:
        x = pdf_read(r["session_id"]); key = (r["step"], None if x is None else x["pdf_read"]); c[key] += 1
        if x and not x["pdf_read"]: print(r["run"], r["step"], x["refused_or_other"])
    print(dict(c))

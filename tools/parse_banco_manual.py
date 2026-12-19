"""Parse the hand/agent transcription of the FlightSafety study guide + answer key into JSON."""
import re, json, sys, pathlib
files, keyfile, out = sys.argv[1:-2], sys.argv[-2], sys.argv[-1]
key = {}
for ln in open(keyfile, encoding="utf-8"):
    p = ln.split()
    if len(p) >= 2 and p[0].isdigit():
        key[int(p[0])] = p[1].upper()
qs, sec, page = [], None, None
for f in files:
    for ln in open(f, encoding="utf-8"):
        ln = ln.rstrip("\n").strip()
        if not ln: continue
        if ln.startswith("@page"): page = int(re.sub(r"\D", "", ln) or 0); continue
        if ln.startswith("## "): sec = ln[3:].strip(); continue
        m = re.match(r"^(\d{1,3})\.\s+(TF\s+)?(.*)$", ln)
        if m:
            qs.append({"n": int(m.group(1)), "sec": sec, "page": page, "tf": bool(m.group(2)), "q": m.group(3).strip(), "opts": [], "mark": None, "ctx": [], "fig": None}); continue
        m = re.match(r"^([a-e])\.\s+(.*)$", ln)
        if m and qs: qs[-1]["opts"].append(m.group(2).strip()); continue
        if ln.startswith("m:") and qs: qs[-1]["mark"] = ln[2:].strip().lower()[:1]; continue
        if ln.startswith("ctx:") and qs: qs[-1]["ctx"].append(ln[4:].strip()); continue
        if ln.startswith("fig:") and qs: qs[-1]["fig"] = ln[4:].strip(); continue
        if qs: (qs[-1]["opts"].__setitem__(-1, qs[-1]["opts"][-1] + " " + ln) if qs[-1]["opts"] else qs[-1].__setitem__("q", qs[-1]["q"] + " " + ln))
res, issues = [], []
seen = set()
for q in qs:
    if q["n"] in seen: issues.append(("dup", q["n"])); continue
    seen.add(q["n"])
    k = key.get(q["n"])
    if q["tf"]:
        opts = ["True", "False"]; ans = {"T": 0, "F": 1}.get(k)
    else:
        opts = q["opts"]; ans = "ABCDE".index(k) if k and k in "ABCDE" and "ABCDE".index(k) < len(opts) else None
    if k and ans is None: issues.append(("badkey", q["n"], k, len(opts)))
    if q["mark"] and ans is not None and "abcde".index(q["mark"]) != ans: issues.append(("mark≠key", q["n"], q["mark"], k))
    if not q["tf"] and len(opts) < 2: issues.append(("fewopts", q["n"], len(opts)))
    res.append({"src": "banco", "n": q["n"], "chapter": q["sec"], "page": q["page"], "q": q["q"], "opts": opts,
                "answer": ans, "mark": q["mark"], "ctx": " | ".join(q["ctx"]) or None, "fig": q["fig"]})
nums = sorted(seen)
gaps = [n for n in range(1, max(nums) + 1) if n not in seen]
pathlib.Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("questions", len(res), "gaps", gaps)
print("no answer:", [r["n"] for r in res if r["answer"] is None])
for i in issues: print(i)

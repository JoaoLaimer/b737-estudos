"""Parse 'Boeing 737 NG - Questionaire' extracted text into questions JSON."""
import re, json, sys, pathlib

src, out = sys.argv[1], sys.argv[2]
lines = pathlib.Path(src).read_text(encoding="utf-8").splitlines()

def clean(s):
    s = s.replace("\\'", "'").replace("\ufffd", "–")
    s = re.sub(r"(?<=\S)!(?=\S)", " ", s).replace("!", "")
    return re.sub(r"\s+", " ", s).strip()

# drop page markers and the page-number line right after them
L = []
skip_next = False
for ln in lines:
    if ln.startswith("=== PAGE"):
        skip_next = True
        continue
    if skip_next:
        skip_next = False
        if re.fullmatch(r"\s*\d+[!']?\s*", ln):
            continue
    L.append(ln)

chap_re = re.compile(r"^Questionnaire'[5–]'(.+?)'?\s*$")
gab_re = re.compile(r"^GABARITO\s*[-–]\s*(.+?)\s*$")
q_re = re.compile(r"^\s*(\d{1,3})\s*[.)]\s+(.*)")
opt_re = re.compile(r"^\s*([a-e])\s*[.)]\s*(.*)")

chapters = []  # {name, questions:[...], key:{}, comments:{}}
cur = None
mode = None
q = None
lastopt = None
for ln in L:
    m = chap_re.match(ln)
    if m:
        cur = {"name": m.group(1).replace("'", " ").strip(), "questions": [], "key": {}, "comments": {}}
        chapters.append(cur); mode = "q"; q = None
        continue
    if cur is None:
        continue
    m = gab_re.match(ln)
    if m:
        mode = "key"; continue
    if mode == "key":
        if ln.strip().startswith("Coment"):
            mode = "com"; lastc = None; continue
        for n, a in re.findall(r"(\d{1,3})\s*[-–]\s*([a-eA-E])\b", ln):
            cur["key"][int(n)] = a.lower()
        continue
    if mode == "com":
        t = ln.replace("!", " ").strip()
        m = re.match(r"^(\d{1,3})\s*[-–C]\s+(.*)", t)
        if m:
            lastc = int(m.group(1)); cur["comments"][lastc] = m.group(2)
        elif lastc and t and t != "'":
            cur["comments"][lastc] += " " + t
        continue
    # question mode
    m = q_re.match(ln)
    if m and (q is None or lastopt is not None or int(m.group(1)) == (q["n"] + 1)):
        q = {"n": int(m.group(1)), "q": m.group(2), "opts": []}
        cur["questions"].append(q); lastopt = None
        continue
    m = opt_re.match(ln)
    if m and q is not None:
        letter = m.group(1)
        expected = "abcde"[len(q["opts"])] if len(q["opts"]) < 5 else None
        if letter == expected:
            q["opts"].append(m.group(2)); lastopt = letter
            continue
    if q is not None and ln.strip() and ln.strip() not in ("!", "'"):
        if lastopt is None:
            q["q"] += " " + ln.strip()
        else:
            q["opts"][-1] += " " + ln.strip()

result = []
for ch in chapters:
    nums = [x["n"] for x in ch["questions"]]
    missing_key = [n for n in nums if n not in ch["key"]]
    bad = [x["n"] for x in ch["questions"] if len(x["opts"]) < 2]
    print(f"{ch['name']:<35} q={len(nums):>3} key={len(ch['key']):>3} max={max(nums) if nums else 0:>3} nokey={missing_key[:8]} badopts={bad[:8]} dup={[n for n in set(nums) if nums.count(n)>1][:5]}")
    for x in ch["questions"]:
        a = ch["key"].get(x["n"])
        result.append({
            "src": "ng", "chapter": ch["name"], "n": x["n"],
            "q": clean(x["q"]), "opts": [clean(o) for o in x["opts"]],
            "answer": "abcde".index(a) if a and "abcde".index(a) < len(x["opts"]) else None,
            "comment": clean(ch["comments"][x["n"]]) if x["n"] in ch["comments"] else None,
        })
pathlib.Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
print("total", len(result), "with answer", sum(r["answer"] is not None for r in result))

"""Parse the OCR'd FlightSafety '737 Study Guide' (Banco de Perguntas B737) text."""
import re, json, sys, pathlib

src, out = sys.argv[1], sys.argv[2]
text = pathlib.Path(src).read_text(encoding="utf-8")
pages = re.split(r"^=== PAGE (\d+) ===$", text, flags=re.M)
pages = {int(pages[i]): pages[i + 1] for i in range(1, len(pages), 2)}

SECTIONS = [  # first page where each section starts (from page headers)
    (1, "Airplane General, Emergency Equipment, Doors, Windows"), (5, "Air Systems"), (10, "Anti-Ice, Rain"),
    (13, "Automatic Flight"), (16, "Communications"), (17, "Electrical"), (22, "Engines, APU"), (26, "Fire Protection"),
    (28, "Flight Controls"), (33, "Flight Instruments, Displays"), (38, "Flight Management, Navigation"), (48, "Fuel"),
    (54, "Hydraulics"), (59, "Landing Gear"), (62, "Limitations"), (72, "Non-Normal Procedures"),
    (76, "Performance and Flight Planning"), (85, "Warning Systems"),
]

junk_line = re.compile(r"Copyright|FlightSa|Fl ?igh|737 Study Guide|All rights|Training|page ?\d+\s*$|^\W{0,6}$")

lines = []  # (page, text)
for p in sorted(pages):
    if p >= 88:
        break
    body = pages[p]
    # split merged single-line pages
    body = re.sub(r"\s(\d{3})\s?\.\s", r"\n\1. ", body)
    body = re.sub(r"(?<=[\.:?\)])\s+([a-dA-D])\s?\.\s", r"\n\1. ", body)
    for ln in body.splitlines():
        mq = re.search(r"(?:^|\s)(\d{1,3})\s?\.\s+(?=[A-Z\"'(])", ln)
        if mq and mq.start() > 0:
            ln = ln[mq.start():]          # drop junk before a question number
        if junk_line.search(ln) and not mq:
            continue
        letters = sum(ch.isascii() and (ch.isalnum() or ch == ' ') for ch in ln)
        if len(ln) > 8 and letters / len(ln) < 0.75:
            continue
        lines.append((p, ln.rstrip()))

opt_pat = lambda L: re.compile(r"^[^A-Za-z0-9]{0,6}(?:[^\sA-Za-z0-9]|[il~•'\")]){0,4}\s*(?:%s)\s?[\.,]\s*(.*)$" % L)
qnum = re.compile(r"^\W{0,8}(?:\S{1,3}\s+)?(\d{1,3}|[\d:;=c~\-'\.]{2,6})\s?[\.,]\s+(?=[A-Z\"'(\\])(.*)$")
tf = re.compile(r"^\W{0,8}(\d{1,3})\s?\.\s*T\s*F\s+(.*)$")

def section_for(p):
    s = SECTIONS[0][1]
    for start, name in SECTIONS:
        if p >= start: s = name
    return s

qs = []
cur = None
for p, ln in lines:
    t = ln.strip()
    if not t:
        continue
    m = tf.match(t)
    if m:
        cur = {"page": p, "ocr_n": m.group(1), "stem": [m.group(2)], "opts": [], "tf": True}
        qs.append(cur); continue
    if cur is not None and not cur["tf"] and len(cur["opts"]) < 5:
        want = "abcde"[len(cur["opts"])]
        mo = opt_pat("%s|%s" % (want, want.upper())).match(t)
        if mo:
            cur["opts"].append(mo.group(1)); continue
    mq = qnum.match(t)
    done = cur is None or cur["tf"] or len(cur["opts"]) >= 2
    if mq and done:
        cur = {"page": p, "ocr_n": mq.group(1), "stem": [mq.group(2)], "opts": [], "tf": False}
        qs.append(cur); continue
    if cur is None:
        continue
    if len(cur["opts"]) >= 4 and re.search(r"[\.?)]\s*$", cur["opts"][-1]) and re.match(r"^\W*[A-Z0-9]", t) and not re.match(r"^\W*[a-z]", t):
        cur = {"page": p, "ocr_n": None, "stem": [t], "opts": [], "tf": False}
        qs.append(cur); continue
    if cur["opts"]:
        cur["opts"][-1] += " " + t
    else:
        cur["stem"].append(t)

# cut junk before an embedded question number inside the stem
for q in qs:
    st = " ".join(q["stem"])
    m = None
    for m in re.finditer(r"(?:^|\s)(\d{1,3})\s?\.\s+(?=[A-Z\"'(])", st):
        pass
    if m and (q["ocr_n"] is None or not str(q["ocr_n"]).isdigit()):
        q["ocr_n"] = m.group(1); q["stem"] = [st[m.end():]]

# assign sequential numbers, resyncing on clean OCR numbers
n = 0
for q in qs:
    o = q["ocr_n"]
    if o and o.isdigit() and int(o) == n + 1:
        n = int(o)
    elif o and o.isdigit() and n + 1 < int(o) <= n + 40 and len(o) >= 2:
        n = int(o)
    else:
        n += 1
    q["n"] = n

def clean(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([\.,:;?])", r"\1", s)
    return s

res = []
for q in qs:
    opts = ["True", "False"] if q["tf"] else [clean(o) for o in q["opts"]]
    res.append({"src": "banco", "n": q["n"], "ocr_n": q["ocr_n"], "page": q["page"], "chapter": section_for(q["page"]),
                "q": clean(" ".join(q["stem"])), "opts": opts})
pathlib.Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("questions", len(res), "last n", res[-1]["n"])
from collections import Counter
print(Counter(len(r["opts"]) for r in res))

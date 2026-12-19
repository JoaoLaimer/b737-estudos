"""Parse 'QUESTIONÁRIO ORAL 2 Cheque' extracted text into questions JSON."""
import re, json, sys, pathlib

src, out = sys.argv[1], sys.argv[2]
raw = pathlib.Path(src).read_text(encoding="utf-8").splitlines()
noise = re.compile(r"DATA BASE|ORAL TEST|Maio 2023|^Rev\. 00|Page  \d|EVA-ORAL|Limitations/Recall|Items/Sistemas|^\s*operacionais\s*$|^=== PAGE|^\s*\d{1,2}\s*$")
lines = [l.rstrip() for l in raw if l.strip() and not noise.search(l)]

def clean(s):
    return re.sub(r"\s+", " ", s).strip()

section = None
items = []
cur = None
sub = None
for ln in lines:
    t = ln.strip()
    if t.startswith("Questionário de"):
        cur = None; continue
    if t in ("LIMITATIONS",):
        section = "limitations"; continue
    if t.startswith("QRH") :
        section = "recall"; cur = None; continue
    if t.startswith("SISTEMAS"):
        section = "systems"; continue
    if t.startswith("ASSUNTOS OPERACIONAIS"):
        section = "oper"; continue
    if t.startswith("SIMULADOR"):
        if section == "oper": sub = "Simulador"
        continue
    if t == "ROTA":
        sub = "Rota"; continue
    if section is None:
        continue
    if section == "systems":
        m = re.match(r"^(\d{2}) –\s+(.+)$", t)
        if m:
            sub = m.group(2).strip(); continue
    if section in ("limitations", "recall", "systems"):
        m = re.match(r"^(\d{1,2})\)\s*(.*)", t)
        if m:
            cur = {"section": section, "sub": sub, "n": int(m.group(1)), "q": m.group(2), "opts": [], "answer_lines": [], "starred": []}
            items.append(cur); continue
        if cur is None: continue
        m = re.match(r"^([a-e])\)\s*(.*)", t)
        if m:
            txt = m.group(2)
            star = txt.rstrip().endswith("*")
            cur["opts"].append(txt.rstrip().rstrip("*"))
            if star: cur["starred"].append(len(cur["opts"]) - 1)
            continue
        if section == "recall":
            if cur["answer_lines"] or re.match(r"^\d+\.", t):
                cur["answer_lines"].append(ln)
            else:
                cur["q"] += " " + t
            continue
        if cur["opts"]:
            o = cur["opts"][-1] + " " + t
            if o.rstrip().endswith("*"):
                o = o.rstrip().rstrip("*"); cur["starred"].append(len(cur["opts"]) - 1)
            cur["opts"][-1] = o
        else:
            cur["q"] += " " + t
        continue
    if section == "oper":
        m = re.match(r"^(\d{2})\.\s*(.*)", t)
        if m:
            cur = {"section": "oper", "sub": sub, "n": int(m.group(1)), "q": m.group(2), "answer_lines": [], "inans": False}
            items.append(cur); continue
        if cur is None: continue
        if t.startswith("Resposta:"):
            cur["inans"] = True; cur["answer_lines"].append(t[len("Resposta:"):].strip()); continue
        if cur["inans"] or t.startswith("•"):
            cur["inans"] = True; cur["answer_lines"].append(t)
        else:
            cur["q"] += " " + t

res = []
for it in items:
    q = clean(it["q"])
    ref = None
    m = re.search(r"\((?:REF|Fonte)?\s*([^()]*(?:FCOM|QRH|FCTM|OM|OFP|Dispatch|Performance)[^()]*)\)\s*\.?\s*$", q)
    if m:
        ref = m.group(1).strip().rstrip(".")
        q = q[:m.start()].strip()
    d = {"src": "oral2", "section": it["section"], "sub": it.get("sub"), "n": it["n"], "q": q, "ref": ref}
    if it["section"] == "limitations":
        d.update(type="mc", opts=[clean(o) for o in it["opts"]], answer=None)
    elif it["section"] == "systems":
        ans = [clean(it["opts"][i]) for i in it["starred"]] or [clean(o) for o in it["opts"]]
        d.update(type="open", answer_text="\n".join(re.sub(r"^\s*", "", a) for a in ans))
    else:
        txt = "\n".join(l.strip() for l in it["answer_lines"])
        d.update(type="open", answer_text=txt.strip())
    res.append(d)
pathlib.Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
from collections import Counter
print(Counter((r["section"], r.get("sub") if r["section"]=="oper" else "") for r in res))
for r in res:
    bad = (r["type"]=="mc" and len(r["opts"])<2) or (r["type"]=="open" and not r["answer_text"])
    if bad: print("BAD", r)

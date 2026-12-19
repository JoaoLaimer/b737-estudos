"""Build app/questions.js from the parsed sources.

usage: python build_data.py <scratch_dir> <app_dir>
expects in scratch_dir: ng.json, oral2.json, banco2.json,
  chunks/oral2_limitations_research.json, chunks/banco_performance_research.json
"""
import json, re, sys, hashlib, pathlib
from difflib import SequenceMatcher

S, APP = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
load = lambda p: json.loads((S / p).read_text(encoding="utf-8"))

TOPICS = [
    ("general", "Airplane General / Emergency Equip."), ("air", "Air Systems"), ("antiice", "Anti-Ice & Rain"),
    ("autoflight", "Automatic Flight"), ("comms", "Communications"), ("elec", "Electrical"),
    ("engines", "Engines & APU"), ("fire", "Fire Protection"), ("flightctl", "Flight Controls"),
    ("instruments", "Flight Instruments & Displays"), ("fms", "FMS & Navigation"), ("fuel", "Fuel"),
    ("hyd", "Hydraulics"), ("gear", "Landing Gear"), ("warning", "Warning Systems"),
    ("limitations", "Limitations"), ("recall", "Recall Items (QRH)"), ("nonnormal", "Non-Normal Procedures"),
    ("lowvis", "Low Visibility Ops"), ("perf", "Performance"), ("loadbal", "Load, Balance & Servicing"),
    ("oper", "Assuntos Operacionais"),
]
SOURCES = [
    {"id": "ng", "label": "737 NG Questionnaire", "short": "NG Questionnaire"},
    {"id": "banco", "label": "FlightSafety Study Guide", "short": "FlightSafety"},
    {"id": "oral2", "label": "Questionário Oral 2", "short": "Oral 2"},
]

def topic_of(name):
    n = (name or "").lower()
    table = [("airplane general", "general"), ("emergency", "general"), ("air system", "air"), ("anti-ice", "antiice"),
             ("ice & rain", "antiice"), ("automatic flight", "autoflight"), ("communication", "comms"),
             ("electrical", "elec"), ("engine", "engines"), ("apu", "engines"), ("fire", "fire"),
             ("flight control", "flightctl"), ("instrument", "instruments"), ("management", "fms"),
             ("navigation", "fms"), ("fuel", "fuel"), ("hydraulic", "hyd"), ("landing gear", "gear"),
             ("warning", "warning"), ("limitation", "limitations"), ("non-normal", "nonnormal"),
             ("low visibility", "lowvis"), ("performance", "perf"), ("load", "loadbal")]
    for k, v in table:
        if k in n:
            return v
    raise ValueError("topic? " + name)

def tidy(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s.replace("Electrically – Electrically", "Electrically – Electrically")

def tidy_block(text):
    """Join wrapped lines of an answer block, keep list items on their own line."""
    out = []
    for raw in (text or "").splitlines():
        ln = re.sub(r"\.{4,}", " ..... ", raw.strip())
        ln = re.sub(r"\s{2,}", " ", ln)
        if not ln:
            continue
        item = re.match(r"^(\d+[.)]|[•▪\-–]|[A-Z]\s+–)", ln) or " ..... " in ln
        prose_cont = " ..... " not in out[-1] and not re.search(r"[.:;)!?”\"]$", out[-1]) if out else False
        if out and not item and (ln[0].islower() or prose_cont):
            out[-1] += " " + ln
        else:
            out.append(ln)
    return "\n".join(out)

items = []

# ---- 737 NG Questionnaire
for r in load("ng.json"):
    items.append({"id": f"ng-{topic_of(r['chapter'])}-{r['chapter'][:3].lower()}{r['n']}", "type": "mc",
                  "topic": topic_of(r["chapter"]), "q": tidy(r["q"]), "opts": [tidy(o) for o in r["opts"]],
                  "answer": r["answer"], "answerFrom": "pdf" if r["answer"] is not None else None,
                  "note": tidy(r["comment"]) if r.get("comment") else None, "ref": None, "ctx": None,
                  "src": [{"pdf": "ng", "label": f"{r['chapter'].title()} #{r['n']}"}]})

# ---- FlightSafety study guide
perf_res = {x["n"]: x for x in load("chunks/banco_performance_research.json")}
SKIP_CHARTS = set(range(439, 445))  # dependem de tabelas do QRH que não estão no PDF
for r in load("banco2.json"):
    n = r["n"]
    if n in SKIP_CHARTS:
        continue
    q, ctx, ans, frm, note = r["q"], r.get("ctx"), r["answer"], "pdf", None
    q = re.sub(r"^T\s*F\s+", "", q)
    if n == 455:
        ans = 0  # gabarito impresso "TRUE"
    if n == 408:
        ctx = None
    if n == 391:
        q = "Cat II approaches may be conducted using:"
        note = "O final do enunciado está cortado no scan; o texto foi completado."
    if ans is None and n in perf_res:
        x = perf_res[n]
        ans, frm = "abcd".index(x["answer"]), "web"
        note = ((note + "\n") if note else "") + f"Pesquisa (confiança {x['confidence']}): {x['note']}"
    elif ans is None:
        frm = None
    if n == 391 and n in perf_res:
        ans, frm = "abcd".index(perf_res[n]["answer"]), "web"
    items.append({"id": f"fs-{n}", "type": "mc", "topic": topic_of(r["chapter"]), "q": tidy(q),
                  "opts": [tidy(o) for o in r["opts"]], "answer": ans, "answerFrom": frm, "note": note,
                  "ref": None, "ctx": ctx, "src": [{"pdf": "banco", "label": f"#{n}"}]})

# ---- Questionário Oral 2
lim_res = {x["n"]: x for x in load("chunks/oral2_limitations_research.json")}
for r in load("oral2.json"):
    sec, n = r["section"], r["n"]
    base = {"ref": r.get("ref"), "ctx": None, "note": None}
    if sec == "limitations":
        x = lim_res.get(n)
        items.append(dict(base, id=f"o2-lim-{n}", type="mc", topic="limitations", q=tidy(r["q"]),
                          opts=[tidy(o) for o in r["opts"]], answer="abcd".index(x["answer"]) if x else None,
                          answerFrom="web" if x else None, note=f"Pesquisa (confiança {x['confidence']}): {x['note']}" if x else None,
                          src=[{"pdf": "oral2", "label": f"Limitations #{n}"}]))
    elif sec == "recall":
        q = tidy(r["q"]).replace("The correct sequence of ", "Recall items: ").replace(" Non-normal checklist is:", "")
        items.append(dict(base, id=f"o2-rec-{n}", type="open", topic="recall", q=q, answerText=tidy_block(r["answer_text"]),
                          src=[{"pdf": "oral2", "label": f"QRH Recall #{n}"}]))
    elif sec == "systems":
        items.append(dict(base, id=f"o2-sys-{n}", type="open", topic=topic_of(r["sub"]), q=tidy(r["q"]),
                          answerText=tidy_block(r["answer_text"]), src=[{"pdf": "oral2", "label": f"Sistemas #{n}"}]))
    else:
        items.append(dict(base, id=f"o2-op{r['sub'][0].lower()}-{n}", type="open", topic="oper", q=tidy(r["q"]),
                          answerText=tidy_block(r["answer_text"]), src=[{"pdf": "oral2", "label": f"Operacional {r['sub']} #{n}"}]))

# fix oral2 systems refs embedded in the stem, e.g. "(REF CHECKLIST) (N.P ..."
for it in items:
    m = re.search(r"\s*\(REF ([^)]*)\)?\s*(\(.*)?$", it["q"])
    if m and it["id"].startswith("o2-"):
        it["ref"] = it["ref"] or ("REF " + m.group(1)).strip()
        it["q"] = it["q"][:m.start()].strip()

# ---------------- dedupe ----------------
STOP = set("the a an of is are to in on and or what which when with for by be at this does".split())
UNITS = [(r"\bft\b", "feet"), (r"\bkts?\b", "knots"), (r"\bkias\b", "knots"), (r"\bnm\b", "nautical miles")]
def ntext(s):
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())
    for a, b in UNITS:
        s = re.sub(a, b, s)
    return s
def toks(s): return {w for w in ntext(s).split() if w not in STOP}
def sim(a, b): return SequenceMatcher(None, " ".join(ntext(a).split()), " ".join(ntext(b).split())).ratio()
def best_opt(text, opts):
    scores = [sim(text, o) for o in opts]
    i = max(range(len(opts)), key=lambda k: scores[k])
    return i, scores[i]

PRIO = {"ng": 0, "banco": 1, "oral2": 2}
items.sort(key=lambda it: (it["type"] != "mc", PRIO[it["src"][0]["pdf"]]))
merged, log = [], []
for it in items:
    tk = toks(it["q"])
    target = None
    for m in merged:
        if m["type"] != "mc":
            continue
        mt = m["_tk"]
        if not tk or len(tk & mt) / len(tk | mt) < 0.6:
            continue
        if sim(it["q"], m["q"]) < 0.85:
            continue
        if it["type"] == "mc":
            # options must correspond
            pairs = [best_opt(o, m["opts"]) for o in it["opts"]]
            if len(it["opts"]) != len(m["opts"]) or min(s for _, s in pairs) < 0.75 or len({i for i, _ in pairs}) != len(pairs):
                continue
            mapped = pairs[it["answer"]][0] if it["answer"] is not None else None
            if m["answer"] is not None and mapped is not None and mapped != m["answer"]:
                if m["answerFrom"] == "pdf" and it["answerFrom"] == "pdf":
                    log.append(f"CONFLITO pdf×pdf {m['id']} vs {it['id']}: {m['opts'][m['answer']]!r} x {m['opts'][mapped]!r}")
                    continue
                if m["answerFrom"] == "web" and it["answerFrom"] == "pdf":
                    log.append(f"web corrigida pelo pdf {m['id']} <- {it['id']}")
                    m["answer"], m["answerFrom"] = mapped, "pdf"
                elif m["answerFrom"] == "pdf" and it["answerFrom"] == "web":
                    log.append(f"web descartada (pdf vale) {it['id']} -> {m['id']}")
            elif m["answer"] is not None and mapped is not None and m["answerFrom"] == "web" and it["answerFrom"] == "pdf":
                m["answerFrom"] = "pdf"; log.append(f"web confirmada pelo pdf {m['id']} <- {it['id']}")
            elif m["answer"] is None and mapped is not None:
                m["answer"], m["answerFrom"] = mapped, it["answerFrom"]
        else:  # open item (oral2 systems) vs MC: answer text must match the correct option
            if m["answer"] is None:
                continue
            i, s = best_opt(it["answerText"].split("\n")[0], m["opts"])
            if s < 0.7:
                continue
            if i != m["answer"]:
                log.append(f"CONFLITO oral×{m['answerFrom']} {m['id']} vs {it['id']}: {m['opts'][m['answer']]!r} x {it['answerText'][:60]!r}")
                if m["answerFrom"] == "web":
                    m["answer"], m["answerFrom"] = i, "pdf"
                else:
                    continue
            elif m["answerFrom"] == "web":
                m["answerFrom"] = "pdf"; log.append(f"web confirmada pelo oral {m['id']} <- {it['id']}")
        target = m
        break
    if target is None:
        it["_tk"] = tk
        merged.append(it)
        continue
    target["src"] += it["src"]
    target["ref"] = target["ref"] or it.get("ref")
    if it.get("note") and it["note"] not in (target["note"] or "") and it.get("answerFrom") != "web":
        target["note"] = ((target["note"] + "\n") if target["note"] else "") + it["note"]

# research notes only make sense while the answer still comes from the web
for m in merged:
    m.pop("_tk", None)
    if m.get("answerFrom") == "pdf" and m.get("note"):
        m["note"] = "\n".join(l for l in m["note"].split("\n") if not l.startswith("Pesquisa:")) or None
    for k in ("note", "ref", "ctx"):
        if not m.get(k):
            m.pop(k, None)

order = {t: i for i, (t, _) in enumerate(TOPICS)}
merged.sort(key=lambda m: (order[m["topic"]], PRIO[m["src"][0]["pdf"]]))
data = {"topics": [{"id": i, "label": l} for i, l in TOPICS], "sources": SOURCES, "questions": merged}
js = "window.QDATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
(APP / "questions.js").write_text(js, encoding="utf-8")

# service worker cache version = hash of app files
h = hashlib.sha1()
for f in ["index.html", "styles.css", "app.js", "questions.js", "manifest.webmanifest"]:
    h.update((APP / f).read_bytes())
sw = (APP / "sw.template.js").read_text(encoding="utf-8").replace("__VERSION__", h.hexdigest()[:10])
(APP / "sw.js").write_text(sw, encoding="utf-8")

from collections import Counter
print("itens:", len(items), "-> após juntar:", len(merged))
print("por tipo:", Counter(m["type"] for m in merged))
print("origem do gabarito:", Counter(m.get("answerFrom") for m in merged if m["type"] == "mc"))
print("multi-fonte:", sum(len(m["src"]) > 1 for m in merged))
print("por tema:", Counter(m["topic"] for m in merged))
print("sem gabarito:", [m["id"] for m in merged if m["type"] == "mc" and m["answer"] is None])
(S / "merge_log.txt").write_text("\n".join(log), encoding="utf-8")
print(len(log), "eventos no log")

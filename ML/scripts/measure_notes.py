"""How good is the note reader? Runs it once on a set of notes and compares it with a person's answers and with keywords.

    .venv\\Scripts\\python.exe ML\\scripts\\measure_notes.py run  <set> <run name>     # needs the GPU; never overwrites a run
    .venv\\Scripts\\python.exe ML\\scripts\\measure_notes.py show <set> <run name> [--mistakes] [--rules-now]

--rules-now: the model's saved answers with today's rules, without the model.

Sets: check (the 30 notes with a person's answers), practice (40, for improving), final (20, for one test).

Scoring, fixed before the first run:
- Reason, contact person, other need: right = the same words (case and punctuation do not count); partly = at least half of
  the words shared (F1 >= 0.5). Partly is not counted as right.
- What is needed: right = exactly the same list. Missed and extra needs are counted one by one too.
- Made up: a value where the answer is "unknown", or a need that is not in the answer.
- Dangerous: a missed ventilator, oxygen, ICU bed or blood; or an ambulance type that is not the right one (also when it is missed).
- A note the AI could not read counts as "unknown" everywhere.
"""
import csv
import hashlib
import json
import re
import sys
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from note_reader import NEEDS, UNKNOWN, NoteReader, age_group, clean, marks  # noqa: E402
from road_match import normal  # noqa: E402

DATA, OUT = ROOT / "data", ROOT / "results" / "notes"
FIELDS = {"Reason": "reason", "What is needed": "needs", "Other need": "other_need", "Ambulance type": "ambulance_type",
          "Age group": "age_group", "Contact person": "contact_person"}
COPIED = ("reason", "other_need", "contact_person")
VITAL = ("ventilator", "oxygen", "icu_bed", "blood")
LANGUAGES = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish"}


def notes_of(name):
    """[{"id", "lang", "text", "expected"}]; for "check", the person's corrections are the answers."""
    if name != "check":
        lines = (DATA / f"{name}_notes.jsonl").read_text(encoding="utf-8").splitlines()
        return [{**(n := json.loads(line)), "lang": LANGUAGES[n["lang"]]} for line in lines if line.strip()]
    out = {}
    with (DATA / "check_notes.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            said, better = r["correct? (yes/no)"].strip().lower(), r["my correction"].strip()
            if said not in ("yes", "no") or said == "no" and not better:
                sys.exit(f"no answer yet: {r['note number']} {r['field']}")
            value = better if said == "no" else r["expected answer"].strip()
            key = FIELDS[r["field"]]
            if key == "needs":
                value = [] if value == UNKNOWN else [v.strip().replace(" ", "_") for v in value.split(",")]
                assert set(value) <= set(NEEDS), value
            out.setdefault(r["note number"], {"id": r["note number"], "lang": r["language"], "text": r["note"], "expected": {}})["expected"][key] = value
    return list(out.values())


# the keyword method: word lists and simple cuts, no model
# frozen as they were in the reader before the first test, so that the keyword method never changes
SAYS = {
    "icu_bed": r"\bicu\b|\bi c u\b|intensive|आईसीयू|आइसीयू|आई सी यू", "ventilator": r"ventil|\bvent\b|वेंटि|वेन्टि",
    "oxygen": r"oxygen|\bo2\b|ऑक्सी|आक्सी", "blood": r"\bblood\b(?! (?:pressure|sugar))|khoon|\bprbc\b|platelet|खून|ख़ून|रक्त(?!चाप)",
    "specialist": r"specialist|surgeon|surgery|\w+ologist|doctor|\bdr\b|विशेषज्ञ|सर्जन|डॉक्टर|डाक्टर",
    "cath_lab": r"\bcath\b|कैथ", "operation_theatre": r"\bot\b|\bo t\b|operat|theatre|surgery|ऑपरेशन|आपरेशन|सर्जरी|थिएटर",
}
NOT_AFTER = r"(?:\W+\w+){0,3}?\W+(?:nahi|nahin|not|no longer|नहीं)\b"
BEFORE_NOT = r"\b(?:no|not|without|bina|बिना)(?:\s+\w+){0,2}\s+$"
TYPES = {"advanced": r"\bals\b|advanced|cardiac ambulance|एडवांस", "basic": r"\bbls\b|\bbasic\b|बेसिक"}
ILLS = (r"\bpain|dard|fever|bukhar|injur|chot|accident|fractur|toot|bleed|burn|breath|saans|vomit|ulti\b|stroke|unconscious|behosh|faint|"
        r"seizure|\bfall\b|\bfell\b|gir ga|swell|weak|infection|\bbp\b|sugar|दर्द|बुखार|चोट|दुर्घटना|टूट|खून बह|जल|सांस|साँस|उल्टी|बेहोश|दौरे|गिर|पीलिया")
OTHERS = r"dialysis|ct scan|\bmri\b|\bnicu\b|x-?ray|incubator|burn (?:unit|ward)|isolation|डायलिसिस|सीटी स्कैन|एमआरआई|एनआईसीयू"
AFTER = r"\b(?:contact|call|speak to|ask for)\s+(?:the\s+)?([^.;।\n]+)"
AHEAD = r"([^.;।\n]+?)\s+(?:se|को|से)\s+(?:baat|contact|sampark|बात|संपर्क|सम्पर्क)"


def asked_for(need, text):
    """The note names this need, at least once without saying it is not needed."""
    for found in re.finditer(SAYS[need], text):
        clause = re.split(r"[.,;।\n]", text[found.end():])[0]
        before = re.split(r"[.,;।\n]", text[:found.start()])[-1]
        if not re.match(NOT_AFTER, clause) and not re.search(BEFORE_NOT, before):
            return True
    return False


def keywords(text):
    low = text.lower()
    pieces = [p.strip() for p in re.split(r"[.,;।\n]", text) if p.strip()]
    ill = next((p for p in pieces if re.search(ILLS, p.lower())), UNKNOWN)
    other = re.search(OTHERS, low)
    who = re.search(AFTER, text, re.IGNORECASE) or re.search(AHEAD, text, re.IGNORECASE)
    kinds = [k for k, words in TYPES.items() if re.search(words, low)]
    return {"reason": ill, "needs": [n for n in NEEDS if n != "other" and asked_for(n, low)] + (["other"] if other else []),
            "other_need": text[other.start():other.end()] if other else UNKNOWN, "ambulance_type": kinds[0] if len(kinds) == 1 else UNKNOWN,
            "age_group": age_group(text), "contact_person": who.group(1).strip() if who else UNKNOWN}


def run(name, label):
    import psutil
    import torch
    from report_reader import LocalModel

    out = OUT / f"{name}_{label}.json"
    if out.exists():
        sys.exit(f"{out} exists: this run was made already")
    me, peak, done = psutil.Process(), [0], threading.Event()

    def watch():
        while not done.wait(0.2):
            peak[0] = max(peak[0], me.memory_info().rss)

    threading.Thread(target=watch, daemon=True).start()
    model, began = LocalModel(), time.perf_counter()
    model.load()
    if model.state != "ready":
        sys.exit(f"the model is not ready: {model.state}")
    loaded, raws, fill = time.perf_counter() - began, [], model.fill
    model.fill = lambda *a, **k: raws.append(fill(*a, **k)) or raws[-1]
    reader = NoteReader(model, {"max_note": 600, "notes_per_minute": 10 ** 6}, lambda: datetime.now(timezone.utc))
    rows = []
    for n in notes_of(name):
        raws.clear()
        start = time.perf_counter()
        got = reader.read("measure", n["text"])
        rows.append({"id": n["id"], "seconds": round(time.perf_counter() - start, 2), "ai": got["ai"], "raw": raws[0] if raws else None,
                     "fields": got["fields"], "keywords": keywords(n["text"])})
    done.set()
    OUT.mkdir(parents=True, exist_ok=True)
    code = hashlib.sha256((ROOT / "src" / "note_reader.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]
    out.write_text(json.dumps({
        "set": name, "run": label, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": model.name, "note_reader_sha256": code,
        "load_seconds": round(loaded, 1), "gpu_peak_gb": round(torch.cuda.max_memory_reserved() / 2 ** 30, 2), "ram_peak_gb": round(peak[0] / 2 ** 30, 2),
        "notes": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} notes read -> {out.relative_to(ROOT)}")


def judge(field, want, got):
    """right, partly, missed, made_up or wrong"""
    if field == "needs":
        return "right" if set(want) == set(got) else "missed" if not got else "made_up" if not want else "wrong"
    if field not in COPIED:
        return "right" if want == got else "missed" if got == UNKNOWN else "made_up" if want == UNKNOWN else "wrong"
    if want == UNKNOWN or got == UNKNOWN:
        return "right" if want == got else "made_up" if want == UNKNOWN else "missed"
    a, b = Counter(normal(want).split()), Counter(normal(got).split())
    shared = sum((a & b).values())
    return "right" if a == b else "partly" if 2 * shared / (sum(a.values()) + sum(b.values())) >= 0.5 else "wrong"


def answers(name, label, rules_now=False):
    """[(note, AI answer, marks, keyword answer)]"""
    kept = json.loads((OUT / f"{name}_{label}.json").read_text(encoding="utf-8"))
    out = []
    for n, r in zip(notes_of(name), kept["notes"], strict=True):
        assert n["id"] == r["id"]
        f = r["fields"] or {}
        if rules_now and f:
            found = clean(r["raw"], n["text"])
            check = marks(r["raw"], found, n["text"])
            f = {k: {"value": v, "check": check[k][0], "why": check[k][1]} for k, v in found.items()}
        value = {k: f[k]["value"] if f else UNKNOWN for k in FIELDS.values()}
        value["needs"] = [] if value["needs"] == UNKNOWN else value["needs"]
        out.append((n, value, {k: (f[k]["check"], f[k]["why"]) if f else ("please_check", "not read") for k in FIELDS.values()}, r["keywords"]))
    return kept, out


def dangers(n, got):
    want = n["expected"]
    out = [(f"missed {v}", "needs") for v in VITAL if v in want["needs"] and v not in got["needs"]]
    if want["ambulance_type"] != got["ambulance_type"]:
        out.append((f"ambulance type: {got['ambulance_type']}, should be {want['ambulance_type']}", "ambulance_type"))
    return out


def show(name, label, mistakes, rules_now):
    kept, rows = answers(name, label, rules_now)
    whole = len(rows)
    for who, at in (("AI", 1), ("keywords", 3)):
        print(f"\n== {who}: right answers ({whole} notes)")
        for field in FIELDS.values():
            by = {lang: [judge(field, r[0]["expected"][field], r[at][field]) for r in rows if r[0]["lang"] == lang] for lang in LANGUAGES.values()}
            every = [j for js in by.values() for j in js]
            print(f"{field:15}", " ".join(f"{lang} {js.count('right')}/{len(js)}" for lang, js in by.items()), f"all {every.count('right')}/{whole}", dict(Counter(every)))
        js = [(r[0]["expected"][f], r[at][f], judge(f, r[0]["expected"][f], r[at][f])) for r in rows for f in FIELDS.values()]
        empty = [j for w, _, j in js if w in (UNKNOWN, [])]
        print("all fields", sum(j == "right" for *_, j in js), "of", len(js), "| unknown said correctly", empty.count("right"), "of", len(empty), "| made up instead", empty.count("made_up"))
        need = Counter()
        for r in rows:
            w, g = set(r[0]["expected"]["needs"]), set(r[at]["needs"])
            need.update([("found", v) for v in w & g] + [("missed", v) for v in w - g] + [("extra", v) for v in g - w])
        for what in ("found", "missed", "extra"):
            print("needs", what, sum(c for (k, _), c in need.items() if k == what), {v: c for (k, v), c in need.items() if k == what})
        found = [(r[0]["id"], d, r[2][f]) for r in rows for d, f in dangers(r[0], r[at])]
        print("dangerous", len(found), Counter(d.split(":")[0] for _, d, _ in found))
        if at == 1:
            print("  marked please check", sum(m[0] == "please_check" for *_, m in found), "of", len(found))
            sure = [(r[0]["id"], f, judge(f, r[0]["expected"][f], r[1][f])) for r in rows for f in FIELDS.values() if r[2][f][0] == "sure"]
            for f in FIELDS.values():
                mine = [j for _, g, j in sure if g == f]
                print("  sure", f, len(mine), dict(Counter(mine)))
            print("  sure in all", len(sure), "not right", sum(j != "right" for *_, j in sure), "of these partly", sum(j == "partly" for *_, j in sure))
        if mistakes:
            for r in rows:
                for f in FIELDS.values():
                    j = judge(f, r[0]["expected"][f], r[at][f])
                    if j != "right":
                        print("  ", r[0]["id"], f, j, "| want", r[0]["expected"][f], "| got", r[at][f], *(["|", *r[2][f]] if at == 1 else []))
            for d in found:
                print("   DANGEROUS", *d)
    t = sorted(n["seconds"] for n in kept["notes"])
    print(f"\ntime per note: middle {t[len(t) // 2]} s, slowest {t[-1]} s, first {kept['notes'][0]['seconds']} s | loading {kept['load_seconds']} s | "
          f"GPU {kept['gpu_peak_gb']} GB, RAM {kept['ram_peak_gb']} GB | not read: {sum(n['ai'] != 'ready' for n in kept['notes'])}")


if __name__ == "__main__":
    {"run": lambda: run(*sys.argv[2:4]), "show": lambda: show(*sys.argv[2:4], "--mistakes" in sys.argv, "--rules-now" in sys.argv)}[sys.argv[1]]()

"""Score the AI reader and the keyword baseline on the fictional reports in ML/tests/report_cases.yaml.

    python ML/src/report_eval.py dev                 # the 40 used for tuning
    python ML/src/report_eval.py test --final        # the 40 held back: run once, at the end

Also scores ML/tests/my_reports.csv if a person has filled it in. Writes ML/results/report_reader/.
"""
import argparse
import csv
import json
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from report_baseline import Keywords
from report_form import Gazetteer
from report_reader import ROOT, LocalModel, clean

FIELDS = ("type", "road", "place", "direction", "passability")
LANGS = ("en", "hi", "mix")
OUT = ROOT / "results" / "report_reader"


def cases(split):
    if split == "mine":
        rows = csv.DictReader((ROOT / "tests" / "my_reports.csv").read_text(encoding="utf-8-sig").splitlines())
        return [{**{k: v for k, v in r.items() if v and v != "unknown"}, "id": f"m{n:02}", "lang": r["language"]}
                for n, r in enumerate(rows, 1) if r.get("text")]
    all_cases = yaml.safe_load((ROOT / "tests" / "report_cases.yaml").read_text(encoding="utf-8"))
    return [c for c in all_cases if c["split"] == split]


def answer(raw, gazetteer, text, checked):
    """Raw reader output -> {field: value}, names matched to the map the same way for every reader."""
    got = clean(raw, text) if checked else raw
    out = {k: got.get(k, "unknown") for k in ("type", "direction", "passability")}
    out["note"] = got.get("note", "")
    for field, names, key in (("road", gazetteer.roads, "road_words"), ("place", gazetteer.places, "place_words")):
        words = got.get(key, "")
        state, found = names.match("" if words == "unknown" else words)
        out[field] = found[0] if state == "one" else state
    return out


def score(rows, answers):
    total = {"n": len(rows), "right": {}, "by_language": {}, "invented": {}, "false_closed": [], "wrong_name": [],
             "missed": []}
    for field in FIELDS:
        ok = [a[field] == c.get(field, "unknown") for c, a in zip(rows, answers)]
        total["right"][field] = sum(ok)
        total["invented"][field] = sum(1 for c, a in zip(rows, answers)
                                       if c.get(field, "unknown") == "unknown" and a[field] != "unknown")
        total["missed"] += [f"{c['id']} {field}: expected {c.get(field, 'unknown')}, got {a[field]}"
                            for c, a, good in zip(rows, answers, ok) if not good]
    for lang in LANGS:
        picked = [(c, a) for c, a in zip(rows, answers) if c["lang"] == lang]
        total["by_language"][lang] = {"n": len(picked),
                                      **{f: sum(a[f] == c.get(f, "unknown") for c, a in picked) for f in FIELDS}}
    for c, a in zip(rows, answers):
        if a["passability"] == "closed" and c.get("passability") != "closed":
            total["false_closed"].append(f"{c['id']}: {c['text']}")
        for field in ("road", "place"):
            if a[field] not in ("unknown", "ask", c.get(field, "unknown")):
                total["wrong_name"].append(f"{c['id']} {field}: {a[field]}")
    noted = [(c, a) for c, a in zip(rows, answers) if c.get("note")]
    total["note"] = [sum(c["note"].lower() in a["note"].lower() for c, a in noted), len(noted)]
    total["all_fields_right"] = sum(all(a[f] == c.get(f, "unknown") for f in FIELDS) for c, a in zip(rows, answers))
    return total


def gpu_used_mb():
    try:
        return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                  capture_output=True, text=True, timeout=10).stdout.split()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("split", choices=["dev", "test", "mine"])
    parser.add_argument("--final", action="store_true", help="required for the held-back reports")
    parser.add_argument("--model", help="folder of another model to try")
    args = parser.parse_args()
    if args.split == "test" and not args.final:
        sys.exit("the test reports are held back until the end; add --final")
    rows = cases(args.split)
    if not rows:
        sys.exit(f"no reports in the {args.split} set")

    from datetime import datetime, timezone  # noqa: F811

    sys.path.append(str(Path(__file__).resolve().parents[2] / "backend" / "src"))
    from api_run import PilotEnvironment

    gazetteer = Gazetteer(PilotEnvironment(datetime.now(timezone.utc)))
    before = gpu_used_mb()
    model = LocalModel(args.model) if args.model else LocalModel()
    started = time.perf_counter()
    model.load()
    if model.state != "ready":
        sys.exit(f"the model is {model.state}")
    load_s = time.perf_counter() - started
    model.extract("warm up")

    import torch

    keywords, raws, times = Keywords(gazetteer), [], []
    for c in rows:
        start = time.perf_counter()
        try:
            raws.append(model.extract(c["text"]))
        except Exception as error:  # counts as nothing read
            raws.append({})
            print(f"{c['id']}: {type(error).__name__}")
        times.append(time.perf_counter() - start)
    result = {
        "model": model.name, "split": args.split, "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ai": score(rows, [answer(r, gazetteer, c["text"], True) for c, r in zip(rows, raws)]),
        "ai_without_checks": score(rows, [answer(r, gazetteer, c["text"], False) for c, r in zip(rows, raws)]),
        "keywords": score(rows, [answer(keywords.extract(c["text"]), gazetteer, c["text"], False) for c in rows]),
        "seconds": {"load": round(load_s, 1), "median": round(statistics.median(times), 2),
                    "slowest": round(max(times), 2)},
        "gpu_mb": {"model_peak_allocated": round(torch.cuda.max_memory_allocated() / 2 ** 20),
                   "model_peak_reserved": round(torch.cuda.max_memory_reserved() / 2 ** 20),
                   "card_used_before": before, "card_used_after": gpu_used_mb()},
        "raw": {c["id"]: r for c, r in zip(rows, raws)},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    name = args.split if not args.model else f"{args.split}_{model.name}"
    (OUT / f"{name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    for reader in ("ai", "ai_without_checks", "keywords"):
        s = result[reader]
        print(f"{reader:18} " + " ".join(f"{f}={s['right'][f]}/{s['n']}" for f in FIELDS)
              + f" all={s['all_fields_right']} invented={sum(s['invented'].values())}"
              + f" false_closed={len(s['false_closed'])} wrong_name={len(s['wrong_name'])} note={s['note']}")
    print("seconds", result["seconds"], "gpu_mb", result["gpu_mb"])
    if args.split != "test":
        print("\n".join(result["ai"]["missed"]))


if __name__ == "__main__":
    main()

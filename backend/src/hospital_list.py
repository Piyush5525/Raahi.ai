"""How mapped hospital entries are listed (backend/config/hospitals.yaml). The map data itself is not changed."""
import yaml

from eta_network import ROOT

CONFIG = ROOT / "config" / "hospitals.yaml"


def same(entry, rule):
    """Same name and, when the rule gives a position, within about 20 m of it."""
    at = rule.get("at")
    return entry["name"] == rule["name"] and (not at or (abs(entry["lat"] - at[0]) < 2e-4 and abs(entry["lon"] - at[1]) < 2e-4))


def curate(listed, config=None):
    config = config or yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    out, gone = [], set()
    also = {}
    for group in config["join"]:
        main = next((i for i, h in enumerate(listed) if same(h, group)), None)
        if main is None:
            continue
        for rule in group["also"]:
            found = next((i for i, h in enumerate(listed) if i != main and i not in gone and same(h, rule)), None)
            if found is not None:
                gone.add(found)
                also.setdefault(main, []).append(listed[found]["name"])
    for i, h in enumerate(listed):
        if i in gone:
            continue
        why = next((r["why"] for r in config["check"] if same(h, r)), None)
        main = next((n for n, r in enumerate(config.get("main", [])) if same(h, r)), None)
        out.append({**h, **({} if main is None else {"main": main}), **({"also": also[i]} if i in also else {}), **({"check": why} if why else {})})
    return out

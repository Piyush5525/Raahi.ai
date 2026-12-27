"""SIMULATED: 200 fictional reports about known incidents, to count wrong and missed merges.

    python backend/src/reports_sim.py        # writes backend/results/reports_simulated.md

The noise below is made up by hand, so the counts show how the rules behave under these assumptions only.
They say nothing about accuracy on real reports.
"""
import itertools
import math
import random
from datetime import datetime, timedelta, timezone

from incidents import ROOT, Desk, metres
from operator_view import cards

SEED, REPORTS = 7, 200
START = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
AT_ROAD, UNKNOWN_DIRECTION = 0.6, 0.2  # share of reports naming the road / not knowing the direction
METRE = 1 / 111_320


def offset(lat, lon, north_m, east_m):
    return lat + north_m * METRE, lon + east_m * METRE / math.cos(math.radians(lat))


def true_incidents(rng):
    """Random incidents plus hard neighbours: close by, other level of a flyover, other direction."""
    def one(lat=None, lon=None, minute=None, road=None, direction=None):
        number = len(out)
        out.append({"lat": lat or rng.uniform(28.55, 28.70), "lon": lon or rng.uniform(77.15, 77.30),
                    "minute": rng.uniform(0, 600) if minute is None else minute, "road": road or f"road{number}",
                    "direction": direction or rng.choice("NESW"), "kind": "random"})
        return out[-1]

    out = []
    for _ in range(8):  # two separate events 30-300 m apart on one road
        a = one()
        gap = rng.uniform(30, 300)
        b = one(*offset(a["lat"], a["lon"], gap, 0), a["minute"] + rng.uniform(0, 15), a["road"], a["direction"])
        a["kind"] = b["kind"] = "close pair"
    for _ in range(5):
        a = one(road=f"flyover{len(out)}")
        b = one(a["lat"], a["lon"], a["minute"] + rng.uniform(0, 15), a["road"].replace("flyover", "below"),
                a["direction"])
        a["kind"] = b["kind"] = "flyover pair"
    for _ in range(5):
        a = one()
        b = one(a["lat"], a["lon"], a["minute"] + rng.uniform(0, 15), a["road"],
                {"N": "S", "S": "N", "E": "W", "W": "E"}[a["direction"]])
        a["kind"] = b["kind"] = "opposite pair"
    for _ in range(40):
        one()
    return out


def make(gps_m, seed=SEED):
    """[(raw report dict, true incident number)] and the incidents."""
    rng = random.Random(seed)
    truth = true_incidents(rng)
    owners = list(range(len(truth)))  # every incident gets one report, the rest are spread at random
    weights = [rng.choice((1, 1, 2, 4, 8)) for _ in truth]
    owners += rng.choices(owners, weights, k=REPORTS - len(owners))
    out = []
    for n, owner in enumerate(owners):
        event = truth[owner]
        lat, lon = offset(event["lat"], event["lon"], rng.gauss(0, gps_m), rng.gauss(0, gps_m))
        observed = START + timedelta(minutes=event["minute"] + min(rng.expovariate(1 / 6), 45))
        out.append(({
            "report_id": f"r{n:03d}", "source_type": "app_user", "source_id": f"user{n}",
            "observed_at": observed, "received_at": observed + timedelta(minutes=rng.uniform(0, 10)),
            "lat": lat, "lon": lon, "type": "accident" if rng.random() < 0.8 else rng.choice(["breakdown", "blockage"]),
            "passability": rng.choice(["closed", "partial", "unsure"]),
            "road_id": event["road"] if rng.random() < AT_ROAD else None,
            "direction": "unknown" if rng.random() < UNKNOWN_DIRECTION else event["direction"],
        }, owner))
    rng.shuffle(out)
    return out, truth


def score(gps_m, seed=SEED):
    made, truth = make(gps_m, seed)
    desk = Desk()
    for data, _ in made:
        state, reason = desk.submit(data)
        if state != "accepted":
            raise SystemExit(f"simulated report refused: {reason}")
    incidents = desk.incidents(START + timedelta(hours=12))
    owner = {data["report_id"]: who for data, who in made}
    group = {r.report_id: i.incident_id for i in incidents for r in i.reports}
    links = {i.incident_id: set(i.possible_matches) for i in incidents}
    wrong, missed, reasons = [], [], {}
    for a, b in itertools.combinations(sorted(owner), 2):
        same_event, same_group = owner[a] == owner[b], group[a] == group[b]
        if same_group and not same_event:
            wrong.append((a, b, truth[owner[a]]["kind"]))
        elif same_event and not same_group:
            x, y = desk.reports[a], desk.reports[b]
            if "unknown" in (x.direction, y.direction):
                why = "a direction is unknown"
            elif metres(x, y) > desk.config["distance_m"]:
                why = "over the distance limit (GPS noise)"
            elif not x.road_id or not y.road_id:
                why = "a road is unknown"
            elif abs(x.observed_at - y.observed_at) > timedelta(minutes=desk.config["time_window_min"]):
                why = "over the time window"
            else:
                why = "other (distance to the first report)"
            reasons[why] = reasons.get(why, 0) + 1
            missed.append((a, b, group[b] in links[group[a]]))
    grouped = cards(incidents, desk.config)
    events_on = [{owner[r.report_id] for i in card for r in i.reports} for card in grouped]
    true_pairs = sum(owner[a] == owner[b] for a, b in itertools.combinations(owner, 2))
    mixed = sum(len({owner[r.report_id] for r in i.reports}) > 1 for i in incidents)
    split = sum(len({group[r] for r in owner if owner[r] == n}) > 1 for n in range(len(truth)))
    return {"cards": len(grouped), "mixed_cards": sum(len(x) > 1 for x in events_on),
            "events_on_two_cards": sum(sum(n in x for x in events_on) > 1 for n in range(len(truth))),
            "incidents": len(truth), "found": len(incidents), "true_pairs": true_pairs, "wrong": wrong,
            "missed": missed, "reasons": reasons, "mixed": mixed, "split": split}


def main():
    lines = ["# System 5 on SIMULATED reports (not real accuracy)", "",
             f"{REPORTS} fictional reports, seed {SEED}. Known incidents include 8 close pairs (30-300 m apart), "
             "5 flyover / road-below pairs and 5 opposite-direction pairs.",
             f"Made-up noise: {AT_ROAD:.0%} of reports name the road, {UNKNOWN_DIRECTION:.0%} do not know the "
             "direction, 80% give the type accident, delays up to 45 minutes.", "",
             "| GPS noise (m) | true incidents | found | wrong-merge pairs | mixed incidents | missed-merge pairs "
             "| of those linked as possible | split incidents |", "|---|---|---|---|---|---|---|---|"]
    results = {gps: score(gps) for gps in (10, 30, 60)}
    for gps, r in results.items():
        lines.append(f"| {gps} | {r['incidents']} | {r['found']} | {len(r['wrong'])} | {r['mixed']} | "
                     f"{len(r['missed'])} of {r['true_pairs']} | {sum(x for *_, x in r['missed'])} | {r['split']} |")
    base = results[30]
    lines += ["", "## Why merges were missed (GPS noise 30 m)", "", "| first reason that applies | pairs |", "|---|---|"]
    lines += [f"| {why} | {n} |" for why, n in sorted(base["reasons"].items(), key=lambda x: -x[1])]
    kinds = {}
    for *_, kind in base["wrong"]:
        kinds[kind] = kinds.get(kind, 0) + 1
    lines += ["", "## Wrong merges by the kind of incident (GPS noise 30 m)", "", "| kind | pairs |", "|---|---|"]
    lines += [f"| {kind} | {n} |" for kind, n in sorted(kinds.items(), key=lambda x: -x[1])] or ["| none | 0 |"]
    many = [score(30, seed) for seed in range(20)]
    lines.append("")
    for key, label in (("wrong", "wrong-merge pairs"), ("missed", "missed-merge pairs")):
        values = sorted(len(r[key]) for r in many)
        lines.append(f"Over 20 other seeds (GPS 30 m), {label}: median {values[10]}, range {values[0]}-{values[-1]}.")
    lines += ["", "## Operator cards (possible matches shown together, nothing merged)", "",
              "| GPS noise (m) | true events | incidents | cards | cards mixing events | events on more than one card |",
              "|---|---|---|---|---|---|"]
    lines += [f"| {gps} | {r['incidents']} | {r['found']} | {r['cards']} | {r['mixed_cards']} | "
              f"{r['events_on_two_cards']} |" for gps, r in results.items()]
    lines.append("")
    for key, label in (("cards", "cards"), ("mixed_cards", "cards mixing events")):
        values = sorted(r[key] for r in many)
        lines.append(f"Over 20 other seeds (GPS 30 m), {label}: median {values[10]}, range {values[0]}-{values[-1]}.")
    text = "\n".join(lines) + "\n"
    (ROOT / "results" / "reports_simulated.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()

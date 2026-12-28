"""What the traffic providers really answer for Gurugram, now. Run it in the morning peak, at noon and in the evening peak, and compare.

    python backend/scripts/check_providers.py               # about 55 requests, two minutes: the limits for one minute set the pace
    python backend/scripts/check_providers.py --corridors   # only the main roads: 12 requests to Mapbox

It asks each provider for all 20 directed pairs of the five hospitals, and Mapbox for both directions of the main roads. It prints numbers and
keeps nothing: the providers' terms do not allow a store of their times. It stays inside the limits of config/gurugram.yaml, shared with the server.

"Traffic known" is the share of the LENGTH of that way for which Mapbox gives any traffic level, in that direction. It is not a share of all roads,
and it says nothing about whether the level is right.
"""
import argparse
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from v1.api import Hub
from v1.hospitals import read_hospitals
from v1.roads import CFG
from v1.settings import OFF

ROADS = {"NH 48, Kherki Daula to Sirhaul": ((28.3960, 76.9830), (28.5030, 77.0890)), "NH 48, Rajiv Chowk to IFFCO Chowk": ((28.4460, 77.0330), (28.4722, 77.0720)),
         "Golf Course Road": ((28.4210, 77.1050), (28.4780, 77.0930)), "Sohna Road": ((28.4440, 77.0360), (28.3890, 77.0430)),
         "Cyber City": ((28.4880, 77.0800), (28.5010, 77.0930)), "Millennium City Centre to IFFCO Chowk": ((28.4590, 77.0725), (28.4722, 77.0720))}


def slowly(source, pairs, name):
    """The answers in order, no faster than our own limit for one minute allows."""
    gap, out = 60 / CFG["limits"][name]["per_minute"] + 0.4, []
    for n, (label, a, b) in enumerate(pairs):
        if n:
            time.sleep(gap)
        out.append((label, source.plan(a, b)))
    return out


def line(label, answer):
    if not answer.ok:
        return f"  {label:42} {answer.state}: {answer.why}"
    best = min(answer.data, key=lambda r: r["seconds"])
    calm = f"calm {best['calm_seconds'] / 60:5.1f}" if best["calm_seconds"] else "calm    ?"
    known = "" if best["unknown_share"] is None else f"  traffic known {1 - best['unknown_share']:4.0%}  heavy {best['jam_share']:4.0%}"
    shortest = min(answer.data, key=lambda r: r["metres"])
    return f"  {label:42} {best['seconds'] / 60:5.1f} min  {calm}  {best['metres'] / 1000:5.1f} km  ways {len(answer.data)}{known}{'' if shortest is best else '  (not the shortest in distance)'}"


def summary(name, answers):
    good = [a.data for _, a in answers if a.ok]
    print(f"  {name}: {len(good)} of {len(answers)} answered, {sum(len(d) > 1 for d in good)} with more than one way")
    known = [1 - min(d, key=lambda r: r["seconds"])["unknown_share"] for d in good if d[0]["unknown_share"] is not None]
    if known:
        print(f"  traffic known on the quickest way: lowest {min(known):.0%}, middle {statistics.median(known):.0%}, highest {max(known):.0%}")


def main():
    asked = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument("--corridors", action="store_true", help="only the main roads")
    only = asked.parse_args().corridors
    hub = Hub()
    if not any(hub.config.permits(p) for p in ("google", "mapbox", "mappls")):
        raise SystemExit(f"Nothing was asked. Google, Mapbox and Mappls are {OFF}.")
    print(f"{datetime.now():%A %d %B %Y, %H:%M}. Ordinary cars, not ambulances.")
    ways = [(f"{name}, {word}", *ends) for name, (a, b) in ROADS.items() for word, ends in (("out", (a, b)), ("back", (b, a)))]
    if not only:
        homes = {h["hospital_id"]: (h["lat"], h["lon"]) for h in read_hospitals()}
        pairs = [(f"{a} to {b}", homes[a], homes[b]) for a, b in permutations(sorted(homes), 2)]
        with ThreadPoolExecutor(2) as pool:
            jobs = {name: pool.submit(slowly, source, asks, name) for name, source, asks in (("google", hub.google, pairs), ("mapbox", hub.mapbox, pairs + ways))}
        for name, job in jobs.items():
            print(f"\n{name.capitalize()}, {len(pairs)} directed pairs")
            print("\n".join(line(*x) for x in job.result()[:len(pairs)]))
            summary(name, job.result()[:len(pairs)])
        print("\nMappls, one try each (no repeats: it refuses computers whose address is not allowed in its console)")
        points = [homes[h] for h in sorted(homes)]
        table = hub.mappls.matrix(points)
        print("  table of all pairs without traffic:", f"{len(points) * (len(points) - 1)} pairs" if table.ok else f"{table.state}: {table.why}")
        both = hub.mappls.compare(points[0], points[1])
        print("  first pair:", f"calm {both['calm']['seconds']} s, traffic {both['traffic']['seconds']} s, comparable {both['comparable']}" if both["calm"] and both["traffic"]
              else f"calm {both['calm_state']}, with traffic {both['traffic_state']}")
    print("\nMain roads, both directions, Mapbox")
    found = jobs["mapbox"].result()[len(pairs):] if not only else slowly(hub.mapbox, ways, "mapbox")
    print("\n".join(line(*x) for x in found))
    summary("mapbox", found)


if __name__ == "__main__":
    main()

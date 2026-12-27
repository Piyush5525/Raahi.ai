"""How often the wrong-way check is wrong, and how soon it notices, under SIMULATED GPS noise.

    python backend/src/wrong_way_check.py     # -> backend/results/app/wrong_way_report.md

A straight road, one position a second, independent Gaussian noise. Real GPS errors are correlated and worse
between tall buildings, so these numbers compare settings; they are not a measurement of any vehicle.
"""
import random
from types import SimpleNamespace

from shapely.geometry import LineString

from api_service import Service
from eta_network import ROOT, Edge, Network
from route_engine import CFG

OUT = ROOT / "results" / "app" / "wrong_way_report.md"
NETWORK = Network([Edge("A", "B", LineString([(0, 0), (1_000_000, 0)]), "primary", "Straight")])
SERVICE = Service.__new__(Service)  # only the judging function is used
SERVICE.env = SimpleNamespace(engine=SimpleNamespace(router=SimpleNamespace(net=NETWORK), cfg=CFG))


def judge(speed, sigma, seed, fixes, start=500_000.0):
    """Fixes until the vehicle is called wrong-way, or None. speed: m/s along the road, negative is against it."""
    rng = random.Random(seed)
    record = {"trip": SimpleNamespace(route=SimpleNamespace(path=[0]), at=0, offset=start, version=1)}
    for n in range(fixes):
        xy = (start + speed * n + rng.gauss(0, sigma), rng.gauss(0, sigma))
        if SERVICE._against(record, xy, 0, start) is not None:
            return n + 1
    return None


def false_calls(speed, sigma, hours=10):
    """Wrong calls per hour of driving or standing."""
    calls, seed, left = 0, 0, hours * 3600
    while left > 0:
        n = judge(speed, sigma, seed, min(left, 3600))
        seed += 1
        calls += n is not None
        left -= n if n is not None else min(left, 3600)
    return calls / hours


def main():
    lines = ["# Wrong-way check under SIMULATED GPS noise", "",
             f"Settings (backend/config/route.yaml, ASSUMPTION): {CFG['wrong_way']}. One position a second.", "",
             "## False calls per hour (vehicle not going the wrong way; 10 simulated hours each)", "",
             "| speed | noise 5 m | noise 8 m | noise 10 m | noise 15 m |", "|---|---|---|---|---|"]
    for name, speed in (("standing", 0), ("forward 2 m/s", 2), ("forward 8 m/s", 8)):
        lines.append(f"| {name} | " + " | ".join(f"{false_calls(speed, s):.1f}" for s in (5, 8, 10, 15)) + " |")
    lines += ["", "## Going the wrong way: noticed within 60 positions, and after how many (median of 200 runs)", "",
              "| speed | noise 5 m | noise 10 m |", "|---|---|---|"]
    for speed in (1, 2, 3, 4, 8):
        cells = []
        for sigma in (5, 10):
            found = sorted(n for n in (judge(-speed, sigma, seed, 60) for seed in range(200)) if n)
            cells.append(f"{len(found) / 2:.0f}% after {found[len(found) // 2]}" if found else "not noticed")
        lines.append(f"| {speed} m/s | " + " | ".join(cells) + " |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

"""SIMULATED scenarios for System 2. Not a measure of real accuracy.

    python ML/src/access_sim.py

Vehicles are scripted boxes on a textured synthetic picture, so the real camera
health, evidence and rule code all run. Expected results were written first, in
ML/tests/access_scenarios.yaml.
"""
import cv2
import numpy as np
import yaml

from access_monitor import Monitor
from track import ROOT

WIDTH = HEIGHT = 640
FPS = 5
EXPECTED = ROOT / "tests" / "access_scenarios.yaml"
NEW_EXPECTED = ROOT / "tests" / "access_new_cases.yaml"
SIZES = {"car": (0.10, 0.08), "two_wheeler": (0.04, 0.07)}


def zones(edges, heading):
    """A direction with side by side zones between the x edges, travelling up (-1) or down (+1)."""
    entry, exit_ = (0.80, 0.30) if heading < 0 else (0.30, 0.80)
    return {"heading": [0, heading],
            "entry_line": [[edges[0], entry], [edges[-1], entry]],
            "exit_line": [[edges[0], exit_], [edges[-1], exit_]],
            "zones": {f"zone{i + 1}": [[a, 0.05], [b, 0.05], [b, 0.99], [a, 0.99]]
                      for i, (a, b) in enumerate(zip(edges, edges[1:]))}}


THREE = {"view": "clear", "directions": {"north": zones([0, 0.333, 0.667, 1.0], -1)}}
TWO_WAY = {"view": "clear", "directions": {"north": zones([0, 0.25, 0.5], -1),
                                           "south": zones([0.5, 0.75, 1.0], 1)}}
LANES = [0.167, 0.5, 0.833]


def drive(x, start, speed=0.15, group="car", south=False, stop_at=None, release=None):
    """A vehicle: {time: (group, x, y)}. It may stop at stop_at and drive on after release."""
    def position(t):
        if t < start:
            return None
        sign = 1 if south else -1
        y = (0.02 if south else 0.98) + sign * speed * (t - start)
        if stop_at is not None and (y - stop_at) * sign > 0:
            y = stop_at
            if release is not None and t > release:
                y += sign * speed * (t - release)
        return (group, x, y) if 0.0 < y < 1.0 else None
    return position


def parked(x, y, group="car", until=1e9):
    return lambda t: (group, x, y) if t < until else None


def stream(xs, every, seconds, **how):
    return [drive(x, start + i * every / len(xs), **how)
            for i, x in enumerate(xs) for start in np.arange(0, seconds, every)]


def queue(x, first_stop=0.34, count=6, every=25, offset=0.0):
    """Vehicles that arrive one by one and stop behind each other."""
    return [drive(x, offset + i * every, stop_at=first_stop + 0.10 * i) for i in range(count)]


def scenarios():
    """name -> (zone layout, vehicles, seconds, signal, freeze from this time, direction)."""
    flow = stream(LANES, 6, 150)
    all_queued = [v for i, x in enumerate(LANES) for v in queue(x, offset=i * 1.0)]
    north_wrong_way = stream([0.125, 0.375], 8, 150, south=True)
    two_way = north_wrong_way + stream([0.625, 0.875], 6, 150, south=True)
    others_flow = stream([LANES[0], LANES[2]], 6, 150)
    # The middle zone carries traffic before the car stops there: a zone nothing has used cannot be
    # called blocked, only reported as holding a parked vehicle.
    used = [drive(LANES[1], s) for s in range(0, 30, 6)]
    after = [drive(LANES[1], s) for s in range(96, 150, 6)]
    return {
        "free_flow": (THREE, flow, 150, "unknown", None, "north"),
        "heavy_slow": (THREE, stream(LANES, 7, 150, speed=0.025), 150, "unknown", None, "north"),
        "red_light_queue": (THREE, all_queued, 150, "red", None, "north"),
        "queue_unknown_signal": (THREE, all_queued, 150, "unknown", None, "north"),
        "one_zone_blocked": (THREE, others_flow + used + [drive(LANES[1], 30, stop_at=0.45)], 150, "unknown",
                             None, "north"),
        "all_blocked_green": (THREE, all_queued, 150, "green", None, "north"),
        "only_bikes": (THREE, stream(LANES, 4, 150, group="two_wheeler"), 150, "unknown", None, "north"),
        "empty_road": (THREE, [], 150, "unknown", None, "north"),
        "frozen_camera": (THREE, flow, 130, "unknown", 100, "north"),
        "parked_at_edge": (THREE, flow + [parked(0.05, 0.55)], 150, "unknown", None, "north"),
        "blockage_clears": (THREE, others_flow + used + [drive(LANES[1], 30, stop_at=0.45, release=90)] + after,
                            150, "unknown", None, "north"),
        "opposite_north": (TWO_WAY, two_way, 150, "unknown", None, "north"),
        "opposite_south": (TWO_WAY, two_way, 150, "unknown", None, "south"),
    }


def new_cases():
    """Cases added in Part A; expectations in ML/tests/access_new_cases.yaml."""
    others = stream([LANES[0], LANES[2]], 6, 150)
    free_left = stream([LANES[0]], 6, 150) + [v for i, x in enumerate(LANES[1:]) for v in queue(x, offset=i * 1.0)]
    backed_up = [drive(x, i * 3 + j, stop_at=0.34 + 0.12 * i) for j, x in enumerate(LANES) for i in range(5)]
    jam = [v for i, x in enumerate(LANES) for v in queue(x, offset=i * 1.0)]
    before = [drive(LANES[1], s) for s in range(0, 30, 6)]  # middle zone in use, then one car stops
    stalled = drive(LANES[1], 30, stop_at=0.45)
    released = drive(LANES[1], 30, stop_at=0.45, release=90)
    after = [drive(LANES[1], s) for s in range(96, 150, 6)]
    return {
        "free_left_beside_red": (THREE, free_left, 150, "unknown", None, "north"),
        "parked_in_unused_zone": (THREE, others + [parked(LANES[1], 0.45)], 150, "unknown", None, "north"),
        "queue_past_entry_on_green": (THREE, backed_up, 150, "green", None, "north"),
        "long_gridlock_on_green": (THREE, jam, 150, "green", None, "north"),
        "blocked_after_traffic": (THREE, others + before + [stalled], 150, "unknown", None, "north"),
        "clears_after_traffic": (THREE, others + before + [released] + after, 150, "unknown", None, "north"),
    }


def picture(background, vehicles, noise):
    frame = background.copy()
    for o in vehicles:
        x1, y1, x2, y2 = (int(v) for v in o["box"])
        cv2.rectangle(frame, (x1, y1), (x2, y2), (60, 60, 200), -1)
    return cv2.add(frame, noise)


def run(layout, vehicles, seconds, signal, freeze, direction, profile="normal"):
    """Returns the list of once-a-second results for the chosen direction."""
    rng = np.random.default_rng(1)
    coarse = rng.integers(60, 200, (80, 80), np.uint8)
    background = cv2.cvtColor(cv2.resize(coarse, (WIDTH, HEIGHT), interpolation=cv2.INTER_NEAREST),
                              cv2.COLOR_GRAY2BGR)
    noises = [rng.integers(0, 6, background.shape, np.uint8) for _ in range(7)]
    monitor = Monitor(layout, WIDTH, HEIGHT, profile)
    out, last = [], None
    for index in range(int(seconds * FPS)):
        t = index / FPS
        if freeze is None or t < freeze:
            observations = []
            for track_id, vehicle in enumerate(vehicles, 1):
                state = vehicle(t)
                if state:
                    group, x, y = state
                    w, h = SIZES[group]
                    box = [(x - w / 2) * WIDTH, (y - h) * HEIGHT, (x + w / 2) * WIDTH, y * HEIGHT]
                    observations.append({"track_id": track_id, "group": group, "box": box})
            last = picture(background, observations, noises[index % len(noises)]), observations
        results = monitor.update(t, *last, signal)
        if results:
            out.append(results[direction])
    return out


def compare(setups=None, expected_file=EXPECTED):
    """[(name, expected, actual results, passed)] for every scenario."""
    expected = yaml.safe_load(expected_file.read_text(encoding="utf-8"))
    table = []
    for name, setup in (setups or scenarios()).items():
        results = run(*setup)
        want, final = expected[name], results[-1]
        seen = {r["status"] for r in results}
        passed = (final["status"] == want["status"] and final["ambulance_access"] == want["ambulance"]
                  and want.get("via", final["status"]) in seen and want.get("reason", "") in final["reason"]
                  and (want["status"] == "suspected_closed" or "suspected_closed" not in seen))
        table.append((name, want, results, passed))
    return table


def main():
    lines = ["# System 2 on SIMULATED scenarios (not real accuracy)"]
    for title, table in (("Original 13 scenarios", compare()), ("New cases", compare(new_cases(), NEW_EXPECTED))):
        lines += ["", f"## {title}", "",
                  "| scenario | expected | actual | ambulance expected / actual | match | reason |",
                  "|---|---|---|---|---|---|"]
        for name, want, results, passed in table:
            final = results[-1]
            expected = want["status"] + (f" (via {want['via']})" if "via" in want else "")
            lines.append(f"| {name} | {expected} | {final['status']} | {want['ambulance']} / "
                         f"{final['ambulance_access']} | {'yes' if passed else 'NO'} | {final['reason']} |")
        lines += ["", f"{sum(p for *_, p in table)} of {len(table)} match."]
    text = "\n".join(lines)
    (ROOT / "results" / "access_simulated.md").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()

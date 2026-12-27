"""How often SIMULATED public alerts start and stop in the same trips, with the old rule and with the new one.

    .venv\\Scripts\\python.exe backend\\scripts\\compare_alerts.py          # writes backend/results/alerts/before_after.md

Old rule: the code of commit 3b93999, which followed our estimated route. New rule: the code in this folder.
Both get exactly the same positions: SIMULATED trips on the real road map, one every 4 seconds with GPS noise and stops,
half of them on the route we would estimate, half on another way, as when Google Maps chooses differently.
No real ambulance has been driven, so this compares the rules. It does not say how they do on a real road.
"""
import argparse
import dataclasses
import json
import math
import random
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = "3b93999"
MODULES = ("workflow", "arrival", "alert_sender", "workflow_text", "workflow_store")
TRIPS = [("sender", "demo-south"), ("sender", "demo-east"), ("sender", "demo-southeast"), ("sender2", "demo-east"),
         ("sender2", "demo-southeast"), ("sender", "demo-southwest")]
STEP_S, KMH, NOISE_M, LIGHT_M, LIGHT_S = 4, 28, 6, 800, 32


def drives(env, demo, half):
    """[(name, sender, hospital, positions)]"""
    import arrival

    router, at, out = env.engine.router, {h["id"]: h for h in demo["hospitals"]}, []
    normal = router.speeds
    for n, (sender, goal) in enumerate(TRIPS):
        if n % 2 != half:
            continue
        a, b = at[demo["users"][sender]], at[goal]
        ends = [env.engine.snap(env.xy(h["lat"], h["lon"])) for h in (a, b)]
        for other in (False, True):
            rng = random.Random(100 * n + other)
            if other:  # other speeds for each road, so that another way looks best
                factor = {}
                router.speeds = [dataclasses.replace(s, kmh=s.kmh * factor.setdefault(e.name or i, rng.uniform(.35, 1)))
                                 for i, (s, e) in enumerate(zip(normal, router.net.edges))]
            plan = env.engine.route(ends[1], origin=ends[0], alternatives=False)
            router.speeds = normal
            lines, path = [router.net.edges[i].line for i in plan.path], []
            for line in lines:
                path += [env.latlon(*p) for p in line.coords]
            fixes, gone, long, light = [], 0.0, arrival.length(path), LIGHT_M
            while gone < long:
                for _ in range(1 if gone < light else LIGHT_S // STEP_S):  # standing at a signal
                    lat, lon = arrival.along(path, gone)
                    fixes.append((lat + rng.gauss(0, NOISE_M) / arrival.M_PER_DEG,
                                  lon + rng.gauss(0, NOISE_M) / arrival.M_PER_DEG / math.cos(math.radians(lat))))
                light += LIGHT_M if gone >= light else 0
                gone += KMH / 3.6 * STEP_S
            out.append((f"{a['name'].split(' (')[0]} to {b['name'].split(' (')[0]}, {'another way' if other else 'our route'}, {long / 1000:.1f} km",
                        sender, goal, fixes))
    return out


def run(which, half):
    sys.path.insert(0, str(ROOT / "src"))
    folder = Path(tempfile.mkdtemp())
    config = (ROOT / "config" / "workflow.yaml").read_text(encoding="utf-8")
    if which == "old":
        for name in MODULES:
            (folder / f"{name}.py").write_bytes(subprocess.check_output(["git", "show", f"{OLD}:src/{name}.py"], cwd=ROOT))
        config = subprocess.check_output(["git", "show", f"{OLD}:config/workflow.yaml"], cwd=ROOT).decode()
        sys.path.insert(0, str(folder))
    import yaml

    import api_run
    import arrival
    import workflow
    from api_service import Service
    from api_store import Store
    from workflow_store import WorkflowStore

    assert (Path(workflow.__file__).parent == folder) == (which == "old"), "the wrong code was loaded"
    clock = [datetime(2026, 12, 27, 6, 0, tzinfo=timezone.utc)]
    env, demo = api_run.PilotEnvironment(clock[0]), api_run.read_yaml("demo_transfer.yaml")
    service = Service(env, Store(folder / "trip.db"), clock=lambda: clock[0])
    flow = workflow.Workflow(service, WorkflowStore(folder / "trip.db"), {**yaml.safe_load(config), "eta_refresh_s": 120}, demo)
    rows = []
    for name, sender, goal, fixes in drives(env, demo, half):
        case = flow.create(sender, "sending_hospital", {
            "priority": "critical", "reason": "SIMULATED", "needs": ["oxygen"], "other_need": None, "age_group": "adult", "ambulance_type": "advanced",
            "receiving_hospital": goal, "contact_person": "Desk", "note": None, "ai_filled": [], "staff_confirmed": True, "request_id": None})["id"]
        flow.assign("dispatcher", "ambulance_service", case, "AMB-01")
        for step in ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way"):
            flow.step("driver", "driver", case, step)
        alert = flow.store.case(case)["alert_id"]
        flow.alert_action("authority", "authority", alert, "approve_public")
        areas, running = [], 0  # every place an area was at, and the fixes after it
        for k, (lat, lon) in enumerate(fixes):
            clock[0] += timedelta(seconds=STEP_S)
            flow.position("driver", "driver", case, lat, lon)
            flow.tick()
            now = next((p for p in flow.store.alert(alert)["public"] if p["state"] == "active"), None)
            running += bool(now)
            if now and (not areas or areas[-1][0] != now["area"]):
                areas.append((now["area"], k))
        flow.step("driver", "driver", case, "reached_hospital")
        flow.step("driver", "driver", case, "handover_done")
        kinds = [e["type"] for e in flow.store.events("authority", 0, 100000) if e["data"].get("alert_id") == alert]
        reached = lambda area, k: any(arrival.metres((area["lat"], area["lon"]), f) <= area["radius_m"] for f in fixes[k:])
        jumps = [arrival.metres((a["lat"], a["lon"]), (b["lat"], b["lon"])) for (a, _), (b, _) in zip(areas, areas[1:])]
        again = sum(any(arrival.metres((a["lat"], a["lon"]), (b["lat"], b["lon"])) < 100 for b, _ in areas[:i]) for i, (a, _) in enumerate(areas))
        ends = {}
        for p in flow.store.alert(alert)["public"]:
            ends[p["end_reason"]] = ends.get(p["end_reason"], 0) + 1
        rows.append({"trip": name, "starts": kinds.count("public_alert_started"), "stops": kinds.count("public_alert_ended"),
                     "moves": kinds.count("public_alert_moved"), "places": len(areas), "missed": sum(not reached(*a) for a in areas),
                     "again": again, "far": sum(j > 610 for j in jumps), "running": round(100 * running / len(fixes)), "ends": ends})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=["old", "new"])
    parser.add_argument("--half", type=int, default=0)
    args = parser.parse_args()
    if args.only:
        print("ROWS" + json.dumps(run(args.only, args.half)))
        return
    jobs = {(w, h): subprocess.Popen([sys.executable, __file__, "--only", w, "--half", str(h)], stdout=subprocess.PIPE, text=True, encoding="utf-8") for w in ("old", "new") for h in (0, 1)}
    found = {k: json.loads(j.communicate()[0].split("ROWS")[1]) for k, j in jobs.items()}
    old, new = found["old", 0] + found["old", 1], found["new", 0] + found["new", 1]
    lines = ["# Public alerts in the same trips, before and after (all SIMULATED)", "",
             "Made by `backend/scripts/compare_alerts.py`. Its first lines say how the trips are made and what this does not show.", "",
             "| trip | starts before | starts after | stops before | stops after | moves after |", "|---|---|---|---|---|---|"]
    lines += [f"| {a['trip']} | {a['starts']} | {b['starts']} | {a['stops']} | {b['stops']} | {b['moves']} |" for a, b in zip(old, new)]
    total = lambda rows, key: sum(r[key] for r in rows)
    lines += [f"| **all {len(old)} trips** | **{total(old, 'starts')}** | **{total(new, 'starts')}** | **{total(old, 'stops')}** | **{total(new, 'stops')}** | {total(new, 'moves')} |", "",
              "| | before | after |", "|---|---|---|"]
    lines += [f"| {what} | {total(old, key)} | {total(new, key)} |" for what, key in (
        ("places an area was put", "places"), ("... that the ambulance then never drove through", "missed"), ("... put within 100 m of an earlier one", "again"),
        ("steps from one place to the next so long that the two circles do not touch", "far"))]
    lines.append(f"| share of the trip with an area running, average | {total(old, 'running') / len(old):.0f}% | {total(new, 'running') / len(new):.0f}% |")
    why = lambda rows: "; ".join(f"{k} {sum(r['ends'].get(k, 0) for r in rows)}" for k in sorted({k for r in rows for k in r["ends"]}))
    lines += ["", f"Why alerts ended before: {why(old)}.", "", f"Why alerts ended after: {why(new)}."]
    out = ROOT / "results" / "alerts" / "before_after.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

"""A SIMULATED ambulance trip to AIIMS: an app report (warning only), then an operator closure (new route).

    python backend/src/route_demo.py     # -> backend/results/route/demo.html

The ambulance, the report and the closure are invented. The roads are real (OpenStreetMap) and the speeds are
from recorded bus data (Delhi Transport Stack) or assumptions. Nothing here is validated for ambulances.
"""
import json
import math
from datetime import timedelta

from eta_network import turn
from incidents import BEARING, Desk
from route_engine import CLOSED, ETA_LABEL, Trip
from route_map import HOSPITAL_NOTE, IST, OUT, PilotMap

REPORT_AT_S, CLOSE_AT_S, FRAME_S = 60, 150, 5
MIN_AHEAD_M = 600  # the closure must still be at least this far ahead when the operator closes the road
SOURCES = ("a recent bus", "b usual bus", "c road-type median", "d assumption")


def points(net, path):
    out = []
    for i in path:
        out += list(net.edges[i].line.coords)
    return out


def speed_at(engine, trip):
    edge = trip.driven[-1] if trip.driven else trip.route.path[0]
    return engine.router.speeds[edge].kmh / 3.6


def drive(engine, trip, seconds):
    for _ in range(seconds):
        trip.advance(speed_at(engine, trip))


def closure_edge(pilot, engine, origin_xy, goal_xy):
    """A segment well ahead on the route whose closure leaves a different legal way."""
    trip = Trip(engine, origin_xy, goal_xy)
    if not trip.route:
        return None
    drive(engine, trip, CLOSE_AT_S)
    path, offset = trip.ahead()
    ahead = -offset
    for i in path:
        if ahead >= MIN_AHEAD_M and pilot.network.edges[i].length >= 60:
            edge = pilot.network.edges[i]
            middle = edge.line.interpolate(edge.length / 2)
            compass = min(BEARING, key=lambda d: turn(BEARING[d], edge.bearing(edge.length / 2)))
            lon, lat = pilot.project(middle.x, middle.y, direction="INVERSE")
            blocked, _ = pilot.segments(lat, lon, compass)
            remaining = engine.costs({b: (CLOSED, None, "") for b in blocked})
            here = trip.driven[-1]
            found = engine.router.search([(0.0, here, engine.router.state_after(tuple(trip.driven)))],
                                         trip.goal, remaining)
            if here not in blocked and found:
                return lat, lon, str(compass)
        ahead += pilot.network.edges[i].length
    return None


def choose(pilot, engine, goal):
    """An origin 3.5-4.5 km out, preferring routes that use the most recent bus speeds. Chosen for display."""
    goal_xy = engine.router.node_xy[goal]
    ring = [n for n in engine.places if 3500 <= math.dist(engine.router.node_xy[n], pilot.centre) <= 4500]
    scored = []
    for node in ring[::max(len(ring) // 120, 1)]:
        plan = engine.route(goal, origin=node, alternatives=False)
        if plan.ok:
            scored.append((plan.shares.get("a recent bus", 0), str(node), node))
    for _, _, node in sorted(scored, reverse=True):
        found = closure_edge(pilot, engine, engine.router.node_xy[node], goal_xy)
        engine.board.latest.clear()
        if found:
            return engine.router.node_xy[node], goal_xy, found
    raise SystemExit("no suitable demo route found")


def simulate(pilot):
    now = pilot.latest_time().to_pydatetime()
    engine = pilot.engine(pilot.latest_time())
    hospital = next(h for h in pilot.hospitals(engine) if h["name"] == "AIIMS Emergency")
    goal = engine.snap(pilot.xy(hospital["lat"], hospital["lon"]))
    origin_xy, goal_xy, (lat, lon, compass) = choose(pilot, engine, goal)

    trip, desk = Trip(engine, origin_xy, goal_xy), Desk()
    routes, frames, events, closed = {}, [], [], []
    report_id = "demo-report-1"
    net = pilot.network

    def keep_route():
        if trip.route and trip.version not in routes:
            routes[trip.version] = trip.route

    def tell(t):
        at = now + timedelta(seconds=t)
        incident = desk.incidents(at)[0]
        update = pilot.from_incident(desk, incident, at)
        trip.update(update)
        keep_route()
        return update

    keep_route()
    events.append((0, "Trip starts. Route version 1."))
    for t in range(3600):
        at = now + timedelta(seconds=t)
        if t == REPORT_AT_S:
            stamp = at.isoformat()
            desk.submit({"report_id": report_id, "source_type": "app_user", "source_id": "demo-user",
                         "observed_at": stamp, "received_at": stamp, "lat": lat, "lon": lon, "type": "accident",
                         "passability": "closed", "direction": compass})
            before = trip.version
            tell(t)
            assert trip.version == before and trip.route.warnings, "an unverified report must only warn"
            events.append((t, "App user reports the road ahead closed. Unverified: warning only, route unchanged."))
        if t == CLOSE_AT_S:
            desk.verify(report_id, "demo-operator", "operator", at, "SIMULATED: confirmed by phone")
            desk.close(report_id, "demo-operator", "operator", at, "SIMULATED: road blocked")
            before = trip.version
            update = tell(t)
            closed = list(update.edges)
            assert trip.version == before + 1 and trip.route, "a verified closure must give a new route"
            events.append((t, f"Operator verifies and closes the road. Route version {trip.version}."))
        if closed:
            assert not set(closed) & set(trip.ahead()[0]), "guided through a closure"
        path, offset = trip.ahead()
        edge = net.edges[path[0]]
        here = edge.line.interpolate(offset)
        eta = engine.time_of(path, offset, engine.board.state())[0]
        arrived = len(path) == 1 and offset >= edge.length - 1
        if t % FRAME_S == 0 or t in (REPORT_AT_S, CLOSE_AT_S) or arrived:
            instruction = next((f"in {d} m {text}" for d, text in engine.turns(path, offset) if d >= 0),
                               "continue to destination")
            frames.append({"t": t, "clock": f"{at + IST:%H:%M:%S}", "x": here.x, "y": here.y,
                           "version": trip.version, "eta_s": 0 if arrived else round(eta),
                           "warnings": trip.route.warnings, "next": "arrived" if arrived else instruction,
                           "closed": bool(closed), "reported": t >= REPORT_AT_S})
        if arrived:
            events.append((t, "Arrived at the mapped road point nearest AIIMS Emergency."))
            break
        trip.advance(speed_at(engine, trip))
    point = pilot.xy(lat, lon)
    return dict(routes=routes, frames=frames, events=events, closed=closed, incident=point,
                goal=engine.router.node_xy[goal])


def page(pilot, result):
    net, routes, frames = pilot.network, result["routes"], result["frames"]
    everything = [p for plan in routes.values() for p in points(net, plan.path)]
    xs, ys = [p[0] for p in everything], [p[1] for p in everything]
    side = max(max(xs) - min(xs), max(ys) - min(ys)) + 600
    left, top = (min(xs) + max(xs) - side) / 2, (min(ys) + max(ys) + side) / 2
    flat = lambda line: " ".join(f"{x - left:.0f},{top - y:.0f}" for x, y in line)

    ground, raised, seen = [], [], set()
    for edge in net.edges:
        a, b, c, d = edge.line.bounds
        if c < left or a > left + side or d < top - side or b > top:
            continue
        coords = list(edge.line.coords)
        mark = frozenset(coords)
        if mark not in seen:
            seen.add(mark)
            (raised if edge.level else ground).append(flat(coords))

    data = {"side": round(side), "ground": ground, "raised": raised,
            "routes": {v: flat(points(net, p.path)) for v, p in routes.items()},
            "closed": [flat(net.edges[i].line.coords) for i in result["closed"]],
            "incident": [result["incident"][0] - left, top - result["incident"][1]],
            "goal": [result["goal"][0] - left, top - result["goal"][1]],
            "frames": [{**f, "x": round(f["x"] - left, 1), "y": round(top - f["y"], 1)} for f in frames],
            "events": result["events"]}
    rows = "".join(
        f"<tr><td>{v}</td><td>{p.metres / 1000:.2f} km</td><td>{p.eta_s / 60:.1f} min "
        f"({p.eta_low_s / 60:.1f}-{p.eta_high_s / 60:.1f})</td>"
        + "".join(f"<td>{p.shares.get(s, 0):.0%}</td>" for s in SOURCES) + "</tr>" for v, p in routes.items())
    return TEMPLATE.replace("__ROWS__", rows).replace("__ETA__", ETA_LABEL).replace("__HOSPITAL__", HOSPITAL_NOTE) \
        .replace("__DATE__", f"{pilot.latest_time() + IST:%d %b %Y, %H:%M} IST") \
        .replace("__DATA__", json.dumps(data).replace("</", "<\\/"))


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><title>Raahi.ai routing demo (SIMULATED)</title>
<style>
body{font:15px system-ui,sans-serif;margin:0;padding:16px;max-width:1100px;margin:auto;color:#1a1a1a;background:#fff}
.sim{background:#b00020;color:#fff;font-weight:700;padding:8px 12px;border-radius:6px}
svg{width:100%;max-height:70vh;border:1px solid #ccc;border-radius:6px;background:#fafafa}
polyline{fill:none;vector-effect:non-scaling-stroke;stroke-linecap:round;stroke-linejoin:round}
input[type=range]{width:100%} table{border-collapse:collapse;margin:8px 0} td,th{border:1px solid #ccc;padding:3px 8px}
.warn{color:#8a5300;font-weight:600} small{color:#555}
</style>
<div class="sim">SIMULATED: invented ambulance, report and closure. ETA is an __ETA__.</div>
<p><button id="play">Play</button> <span id="clock"></span></p>
<input type="range" id="slider" min="0" value="0">
<div id="status"></div>
<svg id="map"></svg>
<p><small>Blue: route now. Grey dashed: route before the change. Orange: flyover or tunnel. Red: closed road.
Yellow ring: reported place. Black dot: ambulance. Green square: destination.</small></p>
<table><tr><th>version</th><th>distance from where announced</th><th>time (range)</th><th>a recent bus</th><th>b usual bus</th>
<th>c road type</th><th>d assumption</th></tr>__ROWS__</table>
<ul id="events"></ul>
<p><small>Road map (c) OpenStreetMap contributors, ODbL. Bus speed data: Delhi Transport Stack (Delhi Buses
GTFS-RT, DTC and DoT), as of __DATE__. __HOSPITAL__</small></p>
<script>
const D = __DATA__, svg = document.getElementById("map"), NS = "http://www.w3.org/2000/svg";
svg.setAttribute("viewBox", `0 0 ${D.side} ${D.side}`);
function add(tag, attrs){const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]); svg.appendChild(e); return e;}
const line = (points, color, width, extra) =>
  add("polyline", Object.assign({points, stroke: color, "stroke-width": width}, extra || {}));
D.ground.forEach(p => line(p, "#cfcfcf", 1));
D.raised.forEach(p => line(p, "#e0a84a", 3));
const old = line("", "#777", 3, {"stroke-dasharray": "6 6"}), route = line("", "#1f5fd0", 5, {opacity: .8});
const shut = D.closed.map(p => line(p, "#d00020", 8));
const r = D.side / 90;
const ring = add("circle", {cx: D.incident[0], cy: D.incident[1], r: r * 1.6, fill: "none", stroke: "#e8b000",
  "stroke-width": r / 2});
add("rect", {x: D.goal[0] - r, y: D.goal[1] - r, width: 2 * r, height: 2 * r, fill: "#0a7d32"});
const van = add("circle", {r, fill: "#000"});
const slider = document.getElementById("slider"), status = document.getElementById("status");
slider.max = D.frames.length - 1;
function say(text, cls){const p = document.createElement("div"); p.textContent = text; if (cls) p.className = cls;
  status.appendChild(p);}
function show(i){
  const f = D.frames[i];
  van.setAttribute("cx", f.x); van.setAttribute("cy", f.y);
  route.setAttribute("points", D.routes[f.version]);
  old.setAttribute("points", f.version > 1 ? D.routes[f.version - 1] : "");
  shut.forEach(e => e.style.display = f.closed ? "" : "none");
  ring.style.display = f.reported ? "" : "none";
  document.getElementById("clock").textContent = `SIMULATED time ${f.clock} IST (+${f.t} s)`;
  status.textContent = "";
  say(`Route version ${f.version}. About ${(f.eta_s / 60).toFixed(1)} min left (estimate). Next: ${f.next}.`);
  f.warnings.forEach(w => say("WARNING: " + w, "warn"));
  const last = D.events.filter(e => e[0] <= f.t).pop(); say(last[1]);
}
D.events.forEach(e => {const li = document.createElement("li"); li.textContent = `+${e[0]} s: ${e[1]}`;
  document.getElementById("events").appendChild(li);});
slider.oninput = () => show(+slider.value);
let timer = null;
document.getElementById("play").onclick = function(){
  if (timer){clearInterval(timer); timer = null; this.textContent = "Play"; return;}
  if (+slider.value >= +slider.max) slider.value = 0;
  this.textContent = "Pause";
  timer = setInterval(() => {if (+slider.value >= +slider.max){clearInterval(timer); timer = null;
    document.getElementById("play").textContent = "Play"; return;} slider.value = +slider.value + 1;
    show(+slider.value);}, 150);
};
const q = new URLSearchParams(location.search).get("frame");
if (q) slider.value = q;
show(+slider.value);
</script>
</html>
"""


def main():
    pilot = PilotMap()
    result = simulate(pilot)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "demo.html").write_text(page(pilot, result), encoding="utf-8")
    for t, text in result["events"]:
        print(f"+{t} s: {text}")
    for version, plan in result["routes"].items():
        print(f"version {version}: {plan.metres:.0f} m, {plan.eta_s / 60:.1f} min "
              f"({plan.eta_low_s / 60:.1f}-{plan.eta_high_s / 60:.1f}), "
              + ", ".join(f"{k} {v:.0%}" for k, v in plan.shares.items())
              + f", alternatives {len(plan.alternatives)}, turns {len(plan.turns)}")
    print("closed segments:", [(pilot.network.edges[i].name or "unnamed", pilot.network.edges[i].level or "ground")
                               for i in result["closed"]])
    gates = {v: sum(p in pilot.gates for i in plan.path for p in pilot.shapes[i])
             for v, plan in result["routes"].items()}
    print("gate points on each route:", gates)


if __name__ == "__main__":
    main()

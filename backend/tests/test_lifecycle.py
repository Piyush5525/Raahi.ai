"""A road report from the first word to the end, on the real roads of Gurugram, in a throw-away database: what each step changes and, as important, what it does
not change. The reports and the provider replies are MADE UP for the test."""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from test_gurugram_app import pytestmark, way, world  # noqa: F401
from v1 import plan as P
from v1.providers import Answer


@pytest.fixture
def clean(world):  # noqa: F811
    """Every report of a test is out of the way of the next one: decided, and a day old. A day later everybody signs in again."""
    service, real, tokens = world.service, world.service.clock, {}

    def ask(user, method, path, **more):
        if user not in tokens:
            tokens[user] = world.client.post("/login", json={"username": user, "password": f"pw-of-{user}"}).json()["token"]
        return world.client.request(method, path, headers={"Authorization": f"Bearer {tokens[user]}"}, **more)

    ask.service = service
    yield ask
    for i in ask("operator", "GET", "/incidents?full=true").json()["incidents"]:
        if i["road_state"] != "clear":
            assert decide(ask, i["id"], "reopen" if i["road_state"] == "closed" else "open").status_code == 200
    service.clock = lambda: real() + timedelta(days=1)
    with service.lock:
        service.sync(force=True)


def middle(coords, part=0.5):
    k = int((len(coords) - 1) * part)
    return [(coords[k][n] + coords[k + 1][n]) / 2 for n in (0, 1)]


def tell(world, at, passability="unsure", kind="accident", user="driver", **more):  # noqa: F811
    return world(user, "POST", "/reports", json={"lat": at[0], "lon": at[1], "type": kind, "passability": passability, "stopped_or_passenger": True, **more})


def case_of(world, name, user="operator"):  # noqa: F811
    return next(i for i in world(user, "GET", "/incidents?full=true").json()["incidents"] if i["id"] == name)


def decide(world, name, action, user="operator", **more):  # noqa: F811
    return world(user, "POST", f"/incidents/{name}/status", json={"action": action, "reason": "seen on the spot (made up)", "expected_version": case_of(world, name)["version"], **more})


def on_the_way(world, name, first, action):  # noqa: F811
    """Decide it for the direction that the way uses."""
    for c in case_of(world, name)["choices"]:
        for d in c["directions"]:
            if any(P.runs_along(first["coords"], s["coords"]) for s in d["segments"] if len(s["coords"]) > 1):
                done = decide(world, name, action, road=c["road"], direction=d["key"])
                assert done.status_code == 200, done.text
                return c, d
    pytest.fail("the report is not on the way")


def status(world):  # noqa: F811
    return plans(world).road_status()


def plans(world, *answers):  # noqa: F811
    left = list(answers)
    source = SimpleNamespace(plan=lambda a, b, around=(): left.pop(0) if len(left) > 1 else left[0])
    return P.Plans(SimpleNamespace(google=source, mapbox=source), SimpleNamespace(service=world.service, store=SimpleNamespace(
        hospitals=lambda: {h: {"lat": 28.44 + n / 100, "lon": 77.04} for n, h in enumerate(("H001", "H002"))})), 60)


def theirs(coords, seconds=700, **more):
    return {"by": ["a made-up road"], "metres": 5000, "seconds": seconds, "calm_seconds": 650, "path": [list(c) for c in coords], "warnings": [], "traffic": [], "unknown_share": 0.0, "jam_share": 0.0, "incidents": [], **more}


def test_a_complete_closure_from_report_to_reopening(clean):
    first = way(clean)["routes"][0]
    before = status(clean)["mark"]
    sent = tell(clean, middle(first["coords"]), "closed").json()  # 1 reported
    assert sent["incident_id"] in [i["id"] for i in clean("operator", "GET", "/incidents").json()["incidents"]]  # 2 the operator has it
    case = case_of(clean, sent["incident_id"])
    assert case["road_state"] == "warning" and case["choices"], "3 the operator is asked for the road and the direction"
    assert way(clean)["routes"][0]["coords"] == first["coords"], "a report alone closes nothing"
    for who in ("sender", "receiver", "dispatcher", "driver"):
        assert decide_as(clean, sent["incident_id"], who) == 403
    on_the_way(clean, sent["incident_id"], first, "close")  # 4 and 5
    now = status(clean)
    assert now["mark"] != before and [m["kind"] for m in now["obstructions"]] == ["closed"] or "closed" in [m["kind"] for m in now["obstructions"]]
    found = plans(clean, Answer("google", "ok", [theirs(first["coords"]), theirs([[c[0] + 0.02, c[1]] for c in first["coords"]], 900)])).plan("google", "H001", "H002")
    assert found["routes"][-1]["blocked_by"] and found["advice"][0]["kind"] == "blocked"  # 6 the way over it is known
    other = way(clean)  # 7 another one is given
    assert other["routes"][0]["coords"] != first["coords"] and other["advice"][0]["kind"] == "closure_avoided"
    assert {r["road_state"] for r in now["reports"] if r["id"] == sent["incident_id"]} == {"closed"}  # 8 the same words for every dashboard
    assert decide(clean, sent["incident_id"], "open").status_code == 422, "a closure ends only by reopening"
    assert decide(clean, sent["incident_id"], "reopen").status_code == 200  # 9
    assert way(clean)["routes"][0]["coords"] == first["coords"] and status(clean)["mark"] != now["mark"]  # 10 judged again


def decide_as(world, name, user):  # noqa: F811
    return world(user, "POST", f"/incidents/{name}/status", json={"action": "close", "reason": "x", "expected_version": case_of(world, name)["version"]}).status_code


def test_a_minor_accident_with_the_road_open_keeps_the_way(clean):
    first = way(clean)["routes"][0]
    tell(clean, middle(first["coords"]), "open")
    now = way(clean)
    assert now["routes"][0]["coords"] == first["coords"] and now["closed"] == [] and "closed" not in [m["kind"] for m in status(clean)["obstructions"]]


def test_a_partial_blockage_is_slower_but_never_a_closure(clean):
    """A partly blocked road is driven at an assumed lower speed (route.yaml, partial_speed_factor). Another way may then be faster, but the road may still be used."""
    first = way(clean)["routes"][0]
    sent = tell(clean, middle(first["coords"]), "partial").json()
    on_the_way(clean, sent["incident_id"], first, "partial")
    now, marks = way(clean), status(clean)["obstructions"]
    assert now["closed"] == [] and [m["kind"] for m in marks] == ["partial"] * len(marks) and marks and case_of(clean, sent["incident_id"])["road_state"] == "partial"
    found = plans(clean, Answer("google", "ok", [theirs(first["coords"])])).plan("google", "H001", "H002")
    assert found["routes"][0]["blocked_by"] == [] and found["routes"][0]["doubtful"] and [a["kind"] for a in found["advice"]] == ["verify"]


def test_the_opposite_carriageway_stays_open(clean):
    first = way(clean)["routes"][0]
    sent = tell(clean, middle(first["coords"]), "closed").json()
    on_the_way(clean, sent["incident_id"], first, "close")
    engine = clean.service.env.engine
    net, shut = engine.router.net, [i for i, s in engine.board.state().items() if s[0] == "closed"]
    twins = [j for i in shut for j in map(int, net.tree.query(net.edges[i].line.interpolate(0.5, normalized=True), predicate="dwithin", distance=60)) if net.reverse_of(i, j)]
    assert shut and all(engine.board.state().get(j, ("clear",))[0] != "closed" for j in twins)
    for i in shut:
        line = [[lat, lon] for lon, lat in clean.service.env.pilot.lonlat[i]]
        assert P.runs_along(line, line) and not P.runs_along(line[::-1], line)


def test_a_flyover_and_the_road_under_it_are_two_roads(clean):
    """Closing one never closes the other here; of a provider's line, which has no height, it is said that it may be the other one."""
    env = clean.service.env
    net, bad = env.engine.router.net, env.engine.router.unusable
    found = None
    for i, e in enumerate(net.edges):
        if e.level and e.name and i not in bad and e.length > 60:
            mark = P.Plans._mark(env, net, bad, i, ("closed", None, ""))
            if not mark["sure"]:
                found = i, mark
                break
    assert found, "the map has a flyover beside a road of the same direction"
    i, mark = found
    beside = [j for j in map(int, net.tree.query(net.edges[i].line.interpolate(0.5, normalized=True), predicate="dwithin", distance=P.RULE["touch_m"])) if j != i and net.edges[j].level != net.edges[i].level]
    judged = P.Plans._judge({**theirs(mark["line"]), "calm_seconds": 650}, [mark])
    assert judged["blocked_by"] and judged["blocked_sure"] is False
    assert "beside, above or below" in P.advise([judged], 60, "Google")[2][0]["text"]
    assert all(clean.service.env.engine.board.state().get(j, ("clear",))[0] != "closed" for j in beside)


def test_a_blocked_service_lane_does_not_block_the_main_road(clean):
    env = clean.service.env
    net, bad = env.engine.router.net, env.engine.router.unusable
    big = {"trunk", "primary", "secondary", "motorway"}
    for i, e in enumerate(net.edges):
        if i in bad or e.highway not in ("service", "residential", "unclassified") or e.length < 60:
            continue
        middle_ = e.line.interpolate(0.5, normalized=True)
        for j in map(int, net.tree.query(middle_, predicate="dwithin", distance=45)):
            main = net.edges[j]
            if main.highway in big and main.line.distance(middle_) > P.RULE["touch_m"] + 5 and abs((main.bearing(main.length / 2) - e.bearing(e.length / 2) + 180) % 360 - 180) < 20:
                mark = P.Plans._mark(env, net, bad, i, ("closed", None, ""))
                line = [[lat, lon] for lon, lat in env.pilot.lonlat[j]]
                assert not P.runs_along(line, mark["line"])
                return
    pytest.fail("no service lane beside a main road was found on the map")


def test_an_old_report_expires_and_is_not_called_clear(clean):
    first, service = way(clean)["routes"][0], clean.service
    sent = tell(clean, middle(first["coords"]), "closed").json()
    now = service.clock()
    service.clock = lambda: now + timedelta(minutes=61)
    with service.lock:
        service.sync(force=True)
    case = case_of(clean, sent["incident_id"])
    assert case["status"] == "expired" and sent["incident_id"] not in [r["id"] for r in status(clean)["reports"]] and way(clean)["routes"][0]["coords"] == first["coords"]


def test_the_same_report_twice_is_one(clean):
    at = middle(way(clean)["routes"][0]["coords"])
    one, two = (tell(clean, at, "closed", report_id="made-up-report-1") for _ in range(2))
    assert one.json()["incident_id"] == two.json()["incident_id"] and two.json()["status"] == "duplicate" and len(case_of(clean, one.json()["incident_id"])["reports"]) == 1


def test_a_wrong_report_is_rejected_and_leaves_nothing_on_the_map(clean):
    first = way(clean)["routes"][0]
    sent = tell(clean, middle(first["coords"]), "closed").json()
    assert decide(clean, sent["incident_id"], "open").status_code == 200
    case = case_of(clean, sent["incident_id"])
    assert case["road_state"] == "clear" and [d["action"] for d in case["audit"]][-1:] == ["open"] or case["road_state"] == "clear"
    now = way(clean)
    assert now["advice"] == [] and now["routes"][0]["coords"] == first["coords"] and not status(clean)["obstructions"]


def test_heavy_traffic_is_neither_an_accident_nor_a_closure(clean):
    first = way(clean)["routes"][0]
    sent = tell(clean, middle(first["coords"]), "partial", "congestion").json()
    case = case_of(clean, sent["incident_id"])
    assert case["type"] == "congestion" and case["road_state"] != "closed" and way(clean)["routes"][0]["coords"] == first["coords"]


def test_a_provider_that_disagrees_is_named_and_decides_nothing(clean):
    first = way(clean)["routes"][0]
    shut = theirs(first["coords"], incidents=[{"closed": True, "description": "Road closed (made up)", "category": "road_closed"}])
    found = plans(clean, Answer("mapbox", "ok", [shut])).plan("mapbox", "H001", "H002")
    assert [a["kind"] for a in found["advice"]] == ["verify"] and "Nobody here has checked it" in found["advice"][0]["text"] and found["obstructions"] == []
    assert not status(clean)["obstructions"], "what a provider says never becomes our own closure"


def test_no_other_way_and_a_provider_that_fails_are_said(clean):
    first = way(clean)["routes"][0]
    sent = tell(clean, middle(first["coords"]), "closed").json()
    on_the_way(clean, sent["incident_id"], first, "close")
    only = plans(clean, Answer("google", "ok", [theirs(first["coords"])])).plan("google", "H001", "H002")
    assert only["advice"][0]["kind"] == "no_route" and only["routes"][0]["blocked_by"]
    gone = plans(clean, Answer("google", "unavailable", why="made up")).plan("google", "H001", "H002")
    assert gone["routes"] == [] and [a["kind"] for a in gone["advice"]] == ["unavailable"]


def test_ways_of_our_own_engine_are_listed_by_time(clean):
    for a, b in (("H001", "H002"), ("H002", "H001"), ("H003", "H001"), ("H005", "H003"), ("H004", "H002")):
        routes = way(clean, a, b)["routes"]
        assert [r["eta_s"] for r in routes] == sorted(r["eta_s"] for r in routes) and [r["id"] for r in routes] == list(range(len(routes))) and sum(r["chosen"] for r in routes) == 1

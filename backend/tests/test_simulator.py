"""The simulator is cut off from everything real, and its traffic changes the ways, not only the colours."""
import itertools
import json
import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import api_run
import simulator
from api_app import create_app
from test_gurugram_app import IDS, drive, plan, way, world  # noqa: F401  the same city, with its real road graph


def test_only_the_map_the_hospitals_and_the_simulation_answer():
    app = FastAPI()
    touched = []

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def anything(path: str):
        touched.append(path)
        return {}

    @app.websocket("/{path:path}")
    async def live(socket, path: str):
        touched.append("socket")

    app.add_middleware(simulator.OnlySimulation)
    with TestClient(app) as c:
        for path in ("/api/cases", "/api/cases/1/status", "/api/ambulances", "/reports", "/incidents", "/incidents/1/status", "/trips", "/v1/driver/position", "/v1/cases/1/route",
                     "/v1/hospital/capacity", "/v1/journeys", "/v1/overview", "/v1/routes/plan", "/v1/simulator", "/api/login/x", "/map/roads", "/", "/v1/map/city", "/v1/hospitals/H001/access"):
            for method in ("post", "put", "patch", "delete"):
                said = getattr(c, method)(path)
                assert said.status_code == 403, (method, path)
        for path in ("/api/cases", "/api/events", "/incidents", "/trips", "/reports", "/v1/overview", "/v1/journeys", "/v1/driver/position", "/v1/cases/1/route", "/ops/", "/drive/", "/classic/"):
            assert c.get(path).status_code == 403, path
        assert touched == []
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/api/live") as socket:
                socket.receive_text()
        assert touched == []
        for path in ("/", "/assets/index-1.js", "/v1/map/roads", "/v1/hospitals", "/v1/simulation/road", "/v1/simulator/hello", "/api/me"):
            assert c.get(path).status_code == 200, path
        for path in simulator.WRITE:
            assert c.post(path).status_code == 200


def test_every_address_of_the_real_server_that_writes_is_refused(world):  # noqa: F811
    writes = {(m, re.sub(r"{[^}]*}", "1", p)) for p, ms in _openapi(world).items() for m in ms if m not in ("get", "head", "options")}
    assert len(writes) > 15
    assert {p for m, p in writes if simulator.allowed(m.upper(), p)} <= set(simulator.WRITE)


def _openapi(world):  # noqa: F811
    from fastapi.openapi.utils import get_openapi
    app = world.app
    return get_openapi(title="x", version="1", routes=app.routes)["paths"]


def test_the_database_itself_refuses_to_write(monkeypatch):
    monkeypatch.setenv("PGOPTIONS", "")
    simulator.read_only()
    import os
    assert "default_transaction_read_only=on" in os.environ["PGOPTIONS"]
    from v1.settings import settings
    address = settings().database()
    if not address:
        pytest.skip("no database")
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import OperationalError, ProgrammingError, InternalError
    engine = create_engine(address)
    try:
        with engine.connect() as c:
            assert c.execute(text("show transaction_read_only")).scalar() == "on"
            with pytest.raises((InternalError, ProgrammingError, OperationalError), match="read-only"):
                c.execute(text("create table not_allowed (a int)"))
    except OperationalError:
        pytest.skip("the database does not run")
    finally:
        engine.dispose()


def test_the_page_says_simulation_before_anybody_signs_in(tmp_path):
    (tmp_path / "index.html").write_text('<!doctype html><html lang="en"><body></body></html>', encoding="utf-8")
    app = FastAPI()
    simulator.add(app, tmp_path)
    with TestClient(app) as c:
        assert 'data-simulation="yes"' in c.get("/").text and c.get("/v1/simulator/hello").json() == {"app": simulator.NAME}


def test_the_door_only_believes_the_simulator(monkeypatch):
    assert simulator.Door(port=9).running() is False
    state = simulator.Door(port=9).state()
    assert state == {"running": False, "port": 9, "command": simulator.COMMAND}
    import io
    for said, right in ((json.dumps({"app": simulator.NAME}), True), (json.dumps({"app": "other"}), False), ("<html>", False), ("[]", False)):
        class Opener:
            def open(self, url, timeout):
                assert url.startswith("http://127.0.0.1:")
                return io.BytesIO(said.encode())
        monkeypatch.setattr(simulator.urllib.request, "build_opener", lambda *a: Opener())
        assert simulator.Door().running() is right, said


# ---- the rules of the simulated drive ----

def middle(drive):  # noqa: F811
    return drive["current"][len(drive["current"]) // 2]


def ask(world, drive, *events, **more):  # noqa: F811
    r = plan(world, [{"id": n, "edge": middle(drive), **e} for n, e in enumerate(events)], **drive, **more)
    assert r.status_code == 200, r.text
    return r.json()


def test_worse_traffic_takes_longer(world, drive):  # noqa: F811
    times = [ask(world, drive, {"kind": "congestion", "level": l, "reach_m": 1000})["present"] for l in ("free", "moderate", "heavy", "severe")]
    calm = ask(world, drive)["present"]
    assert times[0]["eta_s"] == calm["eta_s"] and times[0]["delay_s"] == calm["delay_s"] == 0
    assert times[0]["eta_s"] < times[1]["eta_s"] < times[2]["eta_s"] < times[3]["eta_s"]
    for t in times:
        assert abs(t["eta_s"] - calm["eta_s"] - t["delay_s"]) <= 2


def test_a_longer_slow_road_costs_more_and_other_roads_stay_unknown(world, drive):  # noqa: F811
    short, long = (ask(world, drive, {"kind": "congestion", "level": "heavy", "reach_m": m}) for m in (100, 2000))
    assert len(short["events"][0]["edges"]) < len(long["events"][0]["edges"]) and short["present"]["delay_s"] < long["present"]["delay_s"]
    named = {leg["edge"] for leg in long["present"]["legs"] if leg["level"]}
    assert named and named <= set(long["events"][0]["edges"]) and any(leg["level"] is None for leg in long["present"]["legs"])


def test_two_events_on_one_road_are_not_added_up(world, drive):  # noqa: F811
    one, two = {"kind": "congestion", "level": "severe", "reach_m": 400}, {"kind": "works", "reach_m": 400}
    assert ask(world, drive, one, two)["present"]["eta_s"] == ask(world, drive, two, one)["present"]["eta_s"] == ask(world, drive, one)["present"]["eta_s"]


def test_scenario_1_a_small_accident_keeps_the_way_unless_another_saves_enough(world, drive):  # noqa: F811
    d = ask(world, drive, {"kind": "accident"})
    said = d["decision"]
    assert [a["kind"] for a in d["advice"]] == ["warn"] and d["present"]["passable"] and "road is open" in said["text"]
    assert said["choice"] == ("offer" if said["saving_s"] >= said["needed_s"] else "keep") and said["needed_s"] >= 60


@pytest.mark.parametrize("kind", ["closed", "accident_closed"])
def test_scenario_2_a_closed_road_is_left_out(world, drive, kind):  # noqa: F811
    d = ask(world, drive, {"kind": kind})
    assert d["decision"]["choice"] == "must" and d["present"]["passable"] is False and d["advice"][0]["kind"] == "reroute"
    assert d["routes"] and all(middle(drive) not in {leg["edge"] for leg in r["legs"]} for r in d["routes"])


def test_scenario_3_heavy_traffic_is_compared_by_time(world, drive):  # noqa: F811
    d = ask(world, drive, {"kind": "congestion", "level": "severe", "reach_m": 2000})
    said = d["decision"]
    assert said["present_s"] - said["best_s"] == pytest.approx(said["saving_s"], abs=2)
    assert said["choice"] == ("offer" if said["saving_s"] >= said["needed_s"] else "keep")
    assert re.search(r"\d+\.\d min", said["text"])


def test_scenario_4_after_reopening_the_way_does_not_jump(world, drive):  # noqa: F811
    round_it = ask(world, drive, {"kind": "closed"})["routes"][0]
    now = {"at": {**drive["at"], "edge": round_it["legs"][0]["edge"], "offset": round_it["legs"][0]["from"]}, "current": [leg["edge"] for leg in round_it["legs"]]}
    soon = plan(world, [], **{**drive, **now}, since_change_s=20).json()
    assert soon["decision"]["choice"] == "keep"
    later = plan(world, [], **{**drive, **now}, since_change_s=500).json()["decision"]
    assert later["choice"] == ("offer" if later["saving_s"] >= later["needed_s"] else "keep")


def test_scenario_5_an_unverified_report_closes_nothing(world, drive):  # noqa: F811
    d = ask(world, drive, {"kind": "unverified"})
    assert d["present"]["passable"] and d["present"]["delay_s"] == 0 and d["decision"]["choice"] == "keep" and "not treated as closed" in d["decision"]["text"]


def test_soon_after_a_change_only_a_closure_changes_the_way_again(world, drive):  # noqa: F811
    slow = {"kind": "congestion", "level": "severe", "reach_m": 3000}
    if ask(world, drive, slow)["decision"]["choice"] == "offer":
        assert ask(world, drive, slow, since_change_s=30)["decision"]["choice"] == "keep"
    assert ask(world, drive, {"kind": "closed"}, since_change_s=1)["decision"]["choice"] == "must"


def test_both_directions(world, drive):  # noqa: F811
    net = world.service.env.engine.router.net
    edge = next(i for i in drive["current"][5:] if any(net.reverse_of(i, j) for j in net.out.get(net.edges[i].v, ())))
    one, two = (plan(world, [{"id": 1, "kind": "closed", "edge": edge, "both": b}], **drive).json()["events"][0]["edges"] for b in (False, True))
    assert one == [edge] and len(two) == 2 and net.reverse_of(edge, two[1])


def test_wrong_levels_and_lengths_are_refused(world, drive):  # noqa: F811
    for bad in ({"kind": "congestion", "level": "jammed"}, {"kind": "congestion", "reach_m": 99999}, {"kind": "congestion", "reach_m": -1}):
        assert plan(world, [{"id": 1, "edge": middle(drive), **bad}], **drive).status_code == 422
    assert plan(world, [], **drive, since_change_s=-1).status_code == 422


@pytest.mark.parametrize("a,b", list(itertools.permutations(IDS, 2)))
def test_every_pair_goes_round_a_closed_road(world, a, b):  # noqa: F811
    free = plan(world, [], origin=a, destination=b).json()["routes"][0]
    edge = free["legs"][len(free["legs"]) // 2]["edge"]
    there = plan(world, [{"id": 1, "kind": "closed", "edge": edge}], origin=a, destination=b).json()
    if there["routes"]:
        assert all(edge not in {leg["edge"] for leg in r["legs"]} for r in there["routes"]) and there["routes"][0]["eta_s"] >= free["eta_s"] - 1
    else:
        assert there["advice"][0]["kind"] == "no_route"

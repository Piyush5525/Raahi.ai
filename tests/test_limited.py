"""When most of a route has no bus speed, the driver is told. FICTIONAL map. Expected results written first."""
from route_engine import Speed
from test_api import world  # noqa: F401  (a fixture)


def give(world, share_of_edges):
    """A recent bus speed on the first so-many of the map's road segments."""
    net = world.service.env.engine.router.net
    count = int(len(net.edges) * share_of_edges)
    found = {i: (Speed(36, 36, 36, "a recent bus"), world.clock()) for i in range(count)}
    world.service.env.recent = lambda: found


def test_a_route_with_no_bus_speed_is_marked_as_limited(world):
    trip = world.trip()
    state = world.at(trip["id"], 100)
    assert state["route"]["limited_data"]


def test_a_route_with_bus_speeds_all_along_is_not(world):
    give(world, 1.0)
    trip = world.trip()
    state = world.at(trip["id"], 100)
    assert not state["route"]["limited_data"]


def test_simulated_traffic_is_not_counted_as_data(world):
    trip = world.trip()
    world.at(trip["id"], 100)
    reply = world.post("driver1", f"/trips/{trip['id']}/demo-traffic", {"road_id": "B-C", "level": "heavy"})
    assert reply.json()["route"]["limited_data"]

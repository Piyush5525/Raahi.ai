"""What the reader found, turned into choices on our own map. Every name and point here comes from the map."""
import math

from shapely.geometry import Point

from report_reader import clean
from road_match import Names, Places

NEARBY = 8  # roads offered when the words match none
END_M = 30  # keep a report this far from the ends of a segment, so that a junction does not claim it


class Gazetteer:
    def __init__(self, env):
        self.env, self.net = env, env.engine.router.net
        self.edges = {}
        for edge in self.net.edges:
            if edge.name and not edge.name.startswith("["):  # a few map entries carry a list of names
                self.edges.setdefault(edge.name, []).append(edge)
        self.roads, self.places = Names(self.edges), Places(env.places())

    def point(self, xy, here, name):
        lat, lon = self.env.latlon(*xy)
        return {"name": name, "lat": round(float(lat), 6), "lon": round(float(lon), 6),
                "metres": round(math.dist(xy, here))}

    def on_road(self, name, ref, here):
        """The point of a named road nearest to `ref`."""
        edge = min(self.edges[name], key=lambda e: e.line.distance(Point(ref)))
        keep = min(END_M, edge.line.length / 2)
        at = edge.line.interpolate(min(max(edge.line.project(Point(ref)), keep), edge.line.length - keep))
        return self.point((at.x, at.y), here, name)

    def nearby(self, here):
        order = sorted(self.edges, key=lambda n: min(e.line.distance(Point(here)) for e in self.edges[n]))
        return [self.on_road(name, here, here) for name in order[:NEARBY]]


def read(reader, gazetteer, text, here):
    """Text -> {fields, road, place, nearby}. `here` is the person's position in map metres."""
    fields = clean(reader.extract(text), text)
    road_words, place_words = fields.pop("road_words"), fields.pop("place_words")
    place_state, place_names = gazetteer.places.match(place_words)
    places = [gazetteer.point(gazetteer.places.at[n], here, n) for n in place_names]
    road_state, road_names = gazetteer.roads.match(road_words)
    ref = gazetteer.places.at[place_names[0]] if place_state == "one" else here
    return {"fields": fields,
            "road": {"words": road_words, "state": road_state,
                     "choices": [gazetteer.on_road(n, ref, here) for n in road_names]},
            "place": {"words": place_words, "state": place_state, "choices": places},
            "nearby": gazetteer.nearby(here)}

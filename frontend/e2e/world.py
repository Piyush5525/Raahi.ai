"""What the browser tests stand on: the real server with the built screens, a cable that can be pulled out, and a browser.

Three kinds of server, as in real use:
  demo       SIMULATED vehicles and patients, an empty file of its own for each test
  live       real operation, on a PostgreSQL database that is made for the tests and thrown away
  simulator  only made-up drives

Nothing here asks an outside service: zero-cost mode is on, Python may only talk to this computer, and the browser
gets no answer from any other address. A test fails if a screen tries one.
"""
import math
import re
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import uvicorn
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT.parent / "backend"
SHOTS = ROOT / "results" / "browser"
PHONE, SMALL, TABLET, DESK = (390, 844), (360, 640), (820, 1180), (1440, 900)
ROLES = {"sender": "sending_hospital", "receiver": "receiving_hospital", "dispatcher": "ambulance_service",
         "driver": "driver", "operator": "operator", "authority": "authority"}
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
HERE = re.compile(r"(https?|wss?)://(localhost|127\.0\.0\.1)[:/]|data:|blob:|about:")
# every sentence that is spoken is written down instead; what the voices sound like cannot be tested here
EARS = """window.__spoken = [];
const speak = u => { window.__spoken.push({ text: u.text, lang: u.lang }); };
Object.defineProperty(SpeechSynthesis.prototype, 'speak', { value: speak });"""


def password(user):
    return f"pw-of-{user}"


class Wire:
    """A cable between the browser and the server that can be pulled out and put back."""

    def __init__(self, target):
        self.target, self.up, self.open = target, True, []
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(64)
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            if not self.up:
                client.close()
                continue
            try:
                server = socket.create_connection(("127.0.0.1", self.target))
            except OSError:
                client.close()
                continue
            self.open += [client, server]
            for a, b in ((client, server), (server, client)):
                threading.Thread(target=self._pipe, args=(a, b), daemon=True).start()

    def _pipe(self, a, b):
        try:
            while data := a.recv(65536):
                b.sendall(data)
        except OSError:
            pass
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def cut(self):
        self.up = False
        for s in self.open:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.open = []

    def restore(self):
        self.up = True

    def close(self):
        self.cut()
        self.listener.close()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Site:
    """One running server, its cable, and the browser windows of the people who use it."""

    def __init__(self, browser, build):
        self.browser, self.build = browser, build
        self.contexts, self.clients, self.problems, self.expected = [], {}, [], []
        self.port = free_port()
        self.serve()
        self.wire = Wire(self.port)
        self.base = f"http://127.0.0.1:{self.wire.port}"

    # ---- the server ---------------------------------------------------------

    def serve(self):
        self.app, self.service, self.flow = self.build()
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        while not self.server.started:
            assert self.thread.is_alive(), "the server did not start"
            time.sleep(0.05)

    def stop_server(self):
        self.wire.cut()
        self.server.should_exit = True
        self.thread.join(20)
        assert not self.thread.is_alive(), "the server did not stop"

    def start_server_again(self):
        """A new process as far as the backend knows: nothing is left but the records."""
        self.clients = {}
        self.serve()
        self.wire.restore()

    def close(self):
        for c in self.contexts:
            c.close()
        self.wire.close()
        self.server.should_exit = True
        self.thread.join(10)

    def api(self, user):
        if user not in self.clients:
            client = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", timeout=60)
            token = client.post("/api/login", json={"username": user, "password": password(user)}).json()["token"]
            client.headers["Authorization"] = f"Bearer {token}"
            self.clients[user] = client
        return self.clients[user]

    def ask(self, user, method, path, want=200, **more):
        reply = self.api(user).request(method, path, **more)
        assert reply.status_code == want, f"{user} {method} {path}: {reply.status_code} {reply.text[:300]}"
        return reply.json() if reply.content else None

    # ---- the screens --------------------------------------------------------

    def window(self, size=DESK, night=False, lang="en", muted=False, at=None):
        """An empty browser window. at: (lat, lon) of the device, if it may tell its place."""
        phone = size[0] < 700
        more = {"has_touch": True, "is_mobile": True, "device_scale_factor": 2} if phone else {}
        if at:
            more |= {"permissions": ["geolocation"], "geolocation": {"latitude": at[0], "longitude": at[1], "accuracy": 8}}
        context = self.browser.new_context(viewport={"width": size[0], "height": size[1]},
                                           color_scheme="dark" if night else "light", **more)
        context.set_default_timeout(20_000)
        context.add_init_script(EARS)
        context.add_init_script(f"localStorage.getItem('raahi.language') || localStorage.setItem('raahi.language', "
                                f"JSON.stringify({{lang: '{lang}', muted: {str(muted).lower()}}}))")
        context.route(lambda url: not HERE.match(url), self._outside)
        self.contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda e: self.problems.append(f"error on the page: {e}"))
        page.on("console", lambda m: m.type == "error" and self.problems.append(f"console: {m.text[:300]}"))
        return page

    def _outside(self, route):
        self.problems.append(f"asked another address: {route.request.url[:120]}")
        route.abort()

    def sign_in(self, page, user, word=None):
        page.goto(self.base)
        page.get_by_label("User name").fill(user)
        page.get_by_label("Password", exact=True).fill(word or password(user))
        page.get_by_role("button", name="Sign in").click()

    def page(self, user, tab=None, size=DESK, **more):
        page = self.window(size, **more)
        self.sign_in(page, user)
        expect(page.locator(".dock")).to_be_visible()
        if tab:
            go(page, tab)
        return page

    def allow(self, *words):
        """Problems with these words belong to the test, for example a line that was cut on purpose."""
        self.expected += words

    def check(self):
        left = [p for p in self.problems if not any(w in p for w in self.expected)]
        assert not left, "\n".join(dict.fromkeys(left))


class Demo(Site):
    """The demonstration server, with helpers for its guided SIMULATED drives."""

    @property
    def env(self):
        return self.service.env

    def practice(self, start=1, goal=3, go_on=True, speed=None, **window):
        """A driver who has planned a practice drive between two hospitals of the lists, and has started it."""
        page = self.page("driver", "practice", **{"size": PHONE, **window})
        choose_ends(page, start, goal)
        phase(page, "preview")
        if go_on:
            start_drive(page, speed)
        return page

    def record(self):
        return next(r for r in self.service.trips.values() if r["status"] == "active")

    def trip(self):
        trip_id = next(k for k, r in self.service.trips.items() if r["status"] == "active")
        return self.service.state(self.service.trips[trip_id]["owner"], trip_id)

    def route_point(self, fraction):
        """(lat, lon, compass heading) part of the way along the current route."""
        coords = self.trip()["route"]["coords"]
        steps = [metres(a, b) for a, b in zip(coords, coords[1:])]
        left = sum(steps) * fraction
        for (a, b), length in zip(zip(coords, coords[1:]), steps):
            if left <= length and length > 0:
                part = left / length
                bearing = math.degrees(math.atan2((b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0])) % 360
                return (a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part, COMPASS[int((bearing + 22.5) // 45) % 8])
            left -= length
        raise ValueError("fraction beyond the route")

    def report(self, lat, lon, direction, passability="closed", user="driver2", **extra):
        reply = self.api(user).post("/reports", json={"lat": lat, "lon": lon, "type": "accident", "passability": passability,
                                                      "direction": direction, "stopped_or_passenger": True, **extra})
        assert reply.status_code in (200, 201), reply.text
        return reply.json()["incident_id"]

    def decide(self, incident, action, user="operator", reason="SIMULATED: confirmed by phone"):
        """The decision of an operator, sent past the screens."""
        shown = self.ask(user, "GET", f"/incidents/{incident}")
        choice = self.choice(shown) if action in ("close", "partial") else {}
        return self.api(user).post(f"/incidents/{incident}/status",
                                   json={"action": action, "reason": reason, "expected_version": shown["version"], **choice})

    def choice(self, shown):
        """The road and direction an operator has to pick: what the report is about, on the route if it can be."""
        route = self.trip()["route"] if any(r["status"] == "active" for r in self.service.trips.values()) else None
        on = {tuple(p) for p in route["coords"]} if route else set()
        about = max(shown["segments"], key=lambda s: sum(tuple(p) in on for p in s["coords"]))
        road = next(r for r in shown["choices"] if r["road"] == about["road"])
        way = next(d for d in road["directions"] if d["key"] != "both" and about["coords"] in [s["coords"] for s in d["segments"]])
        return {"road": about["road"], "direction": way["key"]}

    def close_road(self, fraction=0.5):
        incident = self.report(*self.route_point(fraction))
        assert self.decide(incident, "close").status_code == 200
        return incident

    def close_every_way_in(self):
        """Every road into the destination is closed by the operator. Returns the incidents."""
        net, found = self.env.engine.router.net, []
        for i in net.into[self.record()["trip"].goal]:
            edge = net.edges[i]
            middle = edge.line.interpolate(edge.length / 2)
            lat, lon = self.env.latlon(middle.x, middle.y)
            found.append(self.report(lat, lon, "unknown", road_id=f"{edge.u}-{edge.v}"))
        found = list(dict.fromkeys(found))
        for incident in found:
            assert self.decide(incident, "close").status_code == 200
        return found

    def uses_closed(self):
        state = self.trip()
        if not state["route"]:
            return False
        on = set(zip(map(tuple, state["route"]["coords"]), map(tuple, state["route"]["coords"][1:])))
        return any((tuple(a), tuple(b)) in on for line in state["closed"] for a, b in zip(line, line[1:]))

    def quick(self, heavy=0.2):
        """Looks for a better way every 2 s. heavy: the share of the normal speed on a road with SIMULATED heavy traffic."""
        self.env.engine.cfg["reroute"] = {**self.env.engine.cfg["reroute"], "check_s": 2}
        self.service.traffic.cfg = {**self.service.traffic.cfg,
                                    "simulated_share": {**self.service.traffic.cfg["simulated_share"], "heavy": heavy}}


def metres(a, b):
    return math.hypot((b[0] - a[0]) * 111_320, (b[1] - a[1]) * 111_320 * math.cos(math.radians(a[0])))


# ---- what a person does and sees ----------------------------------------------

def go(page, tab):
    """Opens a page by its address, as its button does."""
    page.evaluate("h => { location.hash = '/' + h; }", tab)
    page.wait_for_function("h => document.querySelector('.ui')?.dataset.page === h", arg=tab)


def choose_ends(page, start, goal):
    ends = page.locator("section.practice select")
    page.wait_for_function("() => document.querySelectorAll('section.practice option').length > 8")
    ends.nth(0).select_option(index=start)
    ends.nth(1).select_option(index=goal)
    page.locator("section.practice button.main").click()


def phase(page, name, timeout=30_000):
    expect(page.locator(f"[data-phase={name}]")).to_be_attached(timeout=timeout)


def start_drive(page, speed=None):
    page.locator("section.practice button.main").click()
    phase(page, "drive")
    if speed:
        page.locator(".pick.three").last.locator("button").nth({1: 0, 5: 1, 10: 2}[speed]).click()


def version(page, n, timeout=20_000):
    expect(page.locator(f"[data-version='{n}']")).to_be_attached(timeout=timeout)


def warning(page, kind):
    return page.locator(f"[data-warning={kind}]")


def spoken(page, words):
    return sum(words in s["text"] for s in page.evaluate("window.__spoken"))


def said(page, words, timeout=20_000):
    page.wait_for_function("w => window.__spoken.some(s => s.text.includes(w))", arg=words, timeout=timeout)


def shot(page, name):
    """A picture for a person to look at. No password is ever on it."""
    expect(page.locator("input[type=password]")).to_have_count(0)
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.wait_for_timeout(700)
    page.screenshot(path=str(SHOTS / f"{name}.png"))

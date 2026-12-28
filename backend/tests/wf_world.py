"""The patient transfer workflow on a FICTIONAL grid of roads, with a clock the test controls. Expected results: other/docs/backend_test_plan.md."""
import contextlib
import functools
import hashlib
import json
import os
import secrets
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
import yaml
from fastapi.testclient import TestClient
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import api_service  # noqa: E402
import workflow_api  # noqa: E402
from api_app import create_app  # noqa: E402
from api_run import ACCOUNTS  # noqa: E402
from api_service import Environment, Service  # noqa: E402
from api_store import Store  # noqa: E402
from arrival import M_PER_DEG  # noqa: E402
from eta_network import Edge, Network  # noqa: E402
from note_reader import NoteReader  # noqa: E402
from report_reader import Off  # noqa: E402
from roads import PILOT  # noqa: E402
from route_engine import Engine, Router, Speed  # noqa: E402
from workflow import Workflow  # noqa: E402
from workflow_store import WorkflowStore  # noqa: E402
import math  # noqa: E402

LAT, LON = PILOT["centre"]["lat"], PILOT["centre"]["lon"]
EAST = M_PER_DEG * math.cos(math.radians(LAT))
STEPS = ["accepted", "started", "reached_patient", "patient_on_board", "on_the_way", "reached_hospital", "handover_done"]
DEMO = yaml.safe_load((ROOT / "config" / "demo_transfer.yaml").read_text(encoding="utf-8"))
RULES = yaml.safe_load((ROOT / "config" / "workflow.yaml").read_text(encoding="utf-8"))
START = datetime(2026, 12, 28, 6, 0, tzinfo=timezone.utc)
MARK = "Zebramarker"  # put into every free text; must not turn up where it should not


def at(x, y):
    """A position, metres east and north of the centre. Roads run every 500 m."""
    return {"lat": LAT + y / M_PER_DEG, "lon": LON + x / EAST}


@functools.lru_cache(None)
def network():
    edges, n = [], 10
    for i in range(-n, n + 1):
        for j in range(-n, n):
            for (a, b), name in ((((j, i), (j + 1, i)), f"East Road {i}"), (((i, j), (i, j + 1)), f"North Road {i}")):
                for u, v in ((a, b), (b, a)):
                    edges.append(Edge(u, v, LineString([(u[0] * 500, u[1] * 500), (v[0] * 500, v[1] * 500)]), "primary", name))
    return Network(edges)


class Grid(Environment):
    city = PILOT["city"]

    def __init__(self):
        self.engine = Engine(Router(network(), [Speed(30, 25, 36, "d assumption")] * len(network().edges)), centre=(0, 0), radius_m=9000)

    def xy(self, lat, lon):
        return (lon - LON) * EAST, (lat - LAT) * M_PER_DEG

    def latlon(self, x, y):
        return LAT + y / M_PER_DEG, LON + x / EAST

    def hospitals(self):
        return []


class Clock:
    def __init__(self, now=START):
        self.now = now

    def __call__(self):
        return self.now


quick_scrypt = functools.lru_cache(None)(lambda password, salt: hashlib.sha256(salt + password.encode()).digest())


class World:
    """Sends calls as any user. `tick` moves the clock and lets the server do its every-second work."""
    where = None  # an address of PostgreSQL, else the file `db`

    def __init__(self, folder, reader=None, sender=None, rules=None):
        # RAAHI_TEST_POSTGRES=postgresql://... runs the same tests on PostgreSQL, each world in a schema of its own (scripts/test_postgres.py)
        address = os.environ.get("RAAHI_TEST_POSTGRES")
        self.where = address and f"{address}#t_{secrets.token_hex(6)}"
        self.db, self.clock, self.reader, self.sender, self.rules = Path(folder) / "wf.db", Clock(), reader or Off(), sender, {**RULES, **(rules or {})}
        self.tokens, self.seq = {}, 0
        self.start()

    def start(self):
        store = Store(self.where or self.db)
        self.service = Service(Grid(), store, self.clock, reader=self.reader)
        for name, role in ACCOUNTS.items():
            self.service.create_user(name, f"secret-{name}", role)
        self.flow = Workflow(self.service, WorkflowStore(self.where or self.db), self.rules, DEMO, self.sender)
        self.flow.notes = NoteReader(self.reader, self.rules["ai"], self.clock)
        self.app = create_app(self.service, lambda app, user: workflow_api.add(app, self.flow, user))
        self.client = TestClient(self.app, raise_server_exceptions=False)

    def restart(self, away=0):
        """The server stops, some seconds pass, and it starts again on the same database."""
        self.close()
        self.clock.now += timedelta(seconds=away)
        self.start()

    def close(self):
        self.flow.store.db.close()
        self.service.store.db.close()

    def tables(self):
        """Everything in the database, by table: {name: all its rows as text}."""
        if self.where:
            schema = self.where.partition("#")[2]
            with psycopg.connect(self.where.partition("#")[0].replace("postgresql+psycopg:", "postgresql:")) as db:
                names = [r[0] for r in db.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=%s", (schema,))]
                return {n: json.dumps(db.execute(f'SELECT * FROM {schema}."{n}"').fetchall(), default=str) for n in names}
        db = sqlite3.connect(self.db)
        names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        out = {n: json.dumps(db.execute(f"SELECT * FROM {n}").fetchall(), default=str) for n in names}
        db.close()
        return out

    def token(self, user):
        if user not in self.tokens:
            reply = self.client.post("/api/login", json={"username": user, "password": f"secret-{user}"})
            assert reply.status_code == 200, reply.text
            self.tokens[user] = reply.json()["token"]
        return self.tokens[user]

    def raw(self, user, method, path, body=None, **more):
        headers = {"Authorization": f"Bearer {self.token(user)}"} if user else {}
        if "content" in more:
            headers["Content-Type"] = "application/json"
        if method == "POST" and body is None and "content" not in more:
            body = {}
        return self.client.request(method, "/api" + path, json=body, headers=headers, **more)

    def get(self, user, path, code=200):
        reply = self.raw(user, "GET", path)
        assert reply.status_code == code, f"{user} GET {path}: {reply.status_code} {reply.text[:300]}"
        return reply.json()

    def post(self, user, path, body=None, code=200):
        reply = self.raw(user, "POST", path, body)
        assert reply.status_code == code, f"{user} POST {path} {body}: {reply.status_code} {reply.text[:300]}"
        return reply.json()

    def tick(self, seconds=1, every=None):
        """every: do the server's work that often on the way, as it really does; else once at the end."""
        left = seconds
        while left > 0:
            now = min(left, every or seconds)
            self.clock.now += timedelta(seconds=now)
            self.flow.tick()
            left -= now

    # ---- shortcuts ------------------------------------------------------------

    def form(self, **more):
        return {"priority": "critical", "reason": f"{MARK} heart attack", "needs": ["icu_bed", "oxygen"], "age_group": "senior", "ambulance_type": "advanced",
                "receiving_hospital": "demo-south", "contact_person": f"{MARK} desk", "note": f"{MARK} note", "staff_confirmed": True, **more}

    def case(self, upto=None, amb="AMB-01", answer="accepted", sender="sender", receiver="receiver", **more):
        """A new case, taken as far as the driver step given ("assigned" for only an ambulance). Returns its id."""
        case = self.post(sender, "/cases", self.form(**more), 201)["id"]
        if answer:
            self.post(receiver, f"/cases/{case}/answer", {"answer": answer})
        if upto:
            self.post("dispatcher", f"/cases/{case}/assign", {"ambulance_id": amb, "basic_reason": "none other free"})
            if upto != "assigned":
                self.steps(case, upto, amb)
        return case

    def steps(self, case, upto, amb="AMB-01"):
        driver, done = self.driver(amb), self.flow.store.case(case)["driver_step"]
        for step in STEPS[STEPS.index(done) + 1 if done else 0:STEPS.index(upto) + 1]:
            self.clock.now += timedelta(seconds=1)
            self.post(driver, f"/cases/{case}/steps", {"step": step})

    @staticmethod
    def driver(amb):
        return next(a["driver"] for a in DEMO["ambulances"] if a["id"] == amb)

    def drive(self, case, points, seconds=5, user="driver"):
        """Real positions, one every few seconds, given as (x, y) metres."""
        for x, y in points:
            self.tick(seconds)
            self.seq += 1
            last = self.post(user, f"/cases/{case}/position", {**at(x, y), "seq": self.seq})
        return last

    def alert(self, case):
        return self.flow.store.alert(self.flow.store.case(case)["alert_id"])

    def act(self, case, action, code=200):
        return self.post("authority", f"/alerts/{self.flow.store.case(case)['alert_id']}/action", {"action": action}, code)

    def events(self, box, kind=None):
        """Everything that was sent to an inbox (sending:demo-north, service, driver:driver, authority ...)."""
        out, after = [], 0
        while found := self.flow.store.events(box, after):
            out, after = out + found, found[-1]["id"]
        return [e for e in out if kind in (None, e["type"])]

    def saved(self, case):
        """All that is stored about a case, to see that nothing changed."""
        s = self.flow.store
        return json.dumps([s.case(case), s.steps(case), s.audit(case), s._run("SELECT COUNT(*) AS n FROM wf_events")[0]["n"]], sort_keys=True)

    @contextlib.contextmanager
    def live(self, user, after=None):
        with self.client.websocket_connect("/api/live") as ws:
            ws.send_json({"token": self.token(user)} if after is None else {"token": self.token(user), "after": after})
            yield ws


def until(ws, kind, **data):
    """Messages up to and with the first of this kind."""
    out = []
    while True:
        out.append(ws.receive_json())
        if out[-1]["type"] == kind and all(out[-1].get("data", {}).get(k) == v for k, v in data.items()):
            return out
        assert len(out) < 2000


@pytest.fixture
def w(tmp_path, monkeypatch):
    monkeypatch.setattr(api_service, "scrypt", quick_scrypt)
    world = World(tmp_path)
    yield world
    world.close()


line = lambda x0, y0, x1, y1, step=60: [  # noqa: E731  points along a straight road
    (x0 + (x1 - x0) * k * step / max(math.dist((x0, y0), (x1, y1)), 1), y0 + (y1 - y0) * k * step / max(math.dist((x0, y0), (x1, y1)), 1))
    for k in range(int(math.dist((x0, y0), (x1, y1)) // step) + 1)]

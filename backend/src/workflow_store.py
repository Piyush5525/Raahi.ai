"""Storage of the patient transfer workflow: same database as the rest, on a connection of its own. Every query
is here. A case is one JSON document; what must be unique or searched has its own column."""
import contextlib
import json
import sqlite3
import threading

from pg_ops import connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL,
    role TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wf_members (username TEXT PRIMARY KEY, org TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wf_hospitals (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wf_ambulances (id TEXT PRIMARY KEY, driver TEXT NOT NULL UNIQUE, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wf_cases (id TEXT PRIMARY KEY, status TEXT NOT NULL, created_by TEXT NOT NULL,
    request_id TEXT, sending TEXT NOT NULL, receiving TEXT NOT NULL, ambulance TEXT, driver TEXT,
    created_at TEXT NOT NULL, data TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS wf_one_job ON wf_cases (ambulance) WHERE status='open' AND ambulance IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS wf_one_request ON wf_cases (created_by, request_id) WHERE request_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS wf_steps (seq INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL,
    attempt INTEGER NOT NULL, step TEXT NOT NULL, at TEXT NOT NULL, actor TEXT NOT NULL,
    UNIQUE (case_id, attempt, step));
CREATE TABLE IF NOT EXISTS wf_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wf_inbox (who TEXT NOT NULL, seq INTEGER NOT NULL, PRIMARY KEY (who, seq)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS wf_alerts (id TEXT PRIMARY KEY, case_id TEXT NOT NULL, open INTEGER NOT NULL,
    data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wf_track (seq INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL, at TEXT NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL, simulated INTEGER NOT NULL, phone_seq INTEGER,
    accuracy_m REAL, speed_kmh REAL, heading REAL, received_at TEXT);
CREATE TABLE IF NOT EXISTS wf_duty (driver TEXT PRIMARY KEY, sharing INTEGER NOT NULL, since TEXT NOT NULL, data TEXT);
CREATE TABLE IF NOT EXISTS wf_capacity (hospital TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS wf_track_case ON wf_track (case_id, seq);
CREATE TABLE IF NOT EXISTS wf_step_times (case_ref TEXT PRIMARY KEY, simulated INTEGER NOT NULL, data TEXT NOT NULL);
"""
TABLES = ("wf_members", "wf_hospitals", "wf_ambulances", "wf_cases", "wf_steps", "wf_events", "wf_inbox", "wf_alerts",
          "wf_track", "wf_step_times", "wf_duty", "wf_capacity")


class Taken(Exception):
    """The ambulance already has a job."""


class WorkflowStore:
    def __init__(self, path):
        self.db = connect(path)
        self.lock = threading.RLock()
        self.version = 0  # one more at each change, so that a reader knows whether to look again
        self.places = {}  # case id -> its last position, or None
        self.kept = {}  # rows that hardly ever change but are needed in every answer; thrown away at each write
        self.db.execute("PRAGMA secure_delete = ON")  # deleted positions are overwritten, not only unlinked
        self.db.executescript(SCHEMA)
        have = [r["name"] for r in self._run("PRAGMA table_info(wf_track)")]  # nothing on PostgreSQL, whose tables are always new enough
        for name, kind in (("phone_seq", "INTEGER"), ("accuracy_m", "REAL"), ("speed_kmh", "REAL"), ("heading", "REAL"), ("received_at", "TEXT")):
            if have and name not in have:  # a file from before this column
                self._run(f"ALTER TABLE wf_track ADD COLUMN {name} {kind}")

    def _run(self, sql, *values):
        with self.lock:
            return self.db.execute(sql, values).fetchall()

    def _kept(self, sql):
        with self.lock:
            if sql not in self.kept:
                self.kept[sql] = [tuple(r) for r in self.db.execute(sql)]
            return self.kept[sql]

    @contextlib.contextmanager
    def together(self):
        """All or nothing. Keep it short: nothing slow may run inside."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.db.execute("ROLLBACK")
                self.kept.clear()
                self.places.clear()
                raise
            self.db.execute("COMMIT")
            self.version += 1

    # ---- demo data ------------------------------------------------------------

    def load_demo(self, demo):
        """Throws away every case of the workflow and puts the SIMULATED demo data in. Logins are not touched."""
        with self.together():
            self.db.execute("DELETE FROM audit WHERE target IN (SELECT id FROM wf_cases)")
            self.db.execute("DELETE FROM audit WHERE target IN (SELECT id FROM wf_alerts)")
            for table in TABLES:
                self.db.execute(f"DELETE FROM {table}")
            for h in demo["hospitals"]:
                self._run("INSERT INTO wf_hospitals VALUES (?,?)", h["id"], json.dumps(h))
            for a in demo["ambulances"]:
                self._run("INSERT INTO wf_ambulances VALUES (?,?,?)", a["id"], a["driver"], json.dumps(a))
            for name, org in demo["users"].items():
                self._run("INSERT INTO wf_members VALUES (?,?)", name, org)
            self.kept.clear()
            self.places.clear()

    def set_up(self, places):
        """Live operation: the hospitals and who works where. Transfers, ambulances and positions are never touched."""
        with self.together():
            for h in places["hospitals"]:
                self._run("INSERT INTO wf_hospitals (id, data) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data", h["id"], json.dumps(h))
            for name, org in places["users"].items():
                self._run("INSERT INTO wf_members VALUES (?,?) ON CONFLICT(username) DO UPDATE SET org=excluded.org", name, org)
            self.kept.clear()

    def save_ambulance(self, a, new):
        """A new ambulance, or a change of one. ValueError if the number or the driver is taken."""
        with self.together():
            try:
                if new:
                    self._run("INSERT INTO wf_ambulances VALUES (?,?,?)", a["id"], a["driver"], json.dumps(a))
                else:
                    self._run("UPDATE wf_ambulances SET driver=?, data=? WHERE id=?", a["driver"], json.dumps(a), a["id"])
            except sqlite3.IntegrityError:
                raise ValueError("this number or this driver has an ambulance already") from None
            self.kept.clear()

    def duty(self):
        """{driver: whether the phone shares its place, since when, and the last place}."""
        return {r["driver"]: {"sharing": bool(r["sharing"]), "since": r["since"], "last": json.loads(r["data"]) if r["data"] else None}
                for r in self._run("SELECT * FROM wf_duty")}

    def save_duty(self, driver, sharing, since, last):
        with self.lock:
            self._run("INSERT INTO wf_duty VALUES (?,?,?,?) ON CONFLICT(driver) DO UPDATE SET sharing=excluded.sharing, since=excluded.since, data=excluded.data",
                      driver, int(sharing), since, json.dumps(last) if last else None)
            self.version += 1

    def capacity(self):
        """{hospital: what its own staff last said}."""
        return {r["hospital"]: json.loads(r["data"]) for r in self._run("SELECT * FROM wf_capacity")}

    def save_capacity(self, hospital, data):
        with self.lock:
            self._run("INSERT INTO wf_capacity VALUES (?,?) ON CONFLICT(hospital) DO UPDATE SET data=excluded.data", hospital, json.dumps(data))
            self.version += 1

    def recent_audit(self, limit, targets=None):
        """The newest entries. targets: only these cases."""
        if targets is not None and not targets:
            return []
        where = f" WHERE target IN ({','.join('?' * len(targets))})" if targets is not None else ""
        return [dict(r) for r in self._run(f"SELECT at, role, action, target FROM audit{where} ORDER BY seq DESC LIMIT ?", *(targets or ()), limit)]

    def empty(self):
        return not self._run("SELECT 1 FROM wf_hospitals LIMIT 1")

    def org(self, username):
        return dict(self._kept("SELECT username, org FROM wf_members")).get(username)

    def hospitals(self):
        return {name: json.loads(data) for name, data in self._kept("SELECT id, data FROM wf_hospitals ORDER BY rowid")}

    def ambulances(self):
        return {name: json.loads(data) for name, data in self._kept("SELECT id, data FROM wf_ambulances ORDER BY id")}

    def busy(self):
        """{ambulance: case id} of the ambulances that have a job."""
        return {r["ambulance"]: r["id"] for r in
                self._run("SELECT id, ambulance FROM wf_cases WHERE status='open' AND ambulance IS NOT NULL")}

    # ---- cases ----------------------------------------------------------------

    def save(self, case, steps=(), events=(), audits=(), alerts=(), track="keep", ambulance=None, times=None, forget=None):
        """One change: the case, what happened, who did it and whom to tell. Returns the events as stored."""
        amb = case.get("ambulance") or {}
        told = []
        with self.together():
            try:
                self._run("INSERT INTO wf_cases VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                          "status=excluded.status, receiving=excluded.receiving, ambulance=excluded.ambulance, "
                          "driver=excluded.driver, data=excluded.data",
                          case["id"], case["status"], case["created_by"], case.get("request_id"), case["sending"],
                          case["receiving"], amb.get("id"), amb.get("driver"), case["created_at"], json.dumps(case))
            except sqlite3.IntegrityError as error:
                if "ambulance" in str(error):
                    raise Taken from None
                raise
            for attempt, step, at, actor in steps:
                self._run("INSERT OR IGNORE INTO wf_steps (case_id, attempt, step, at, actor) VALUES (?,?,?,?,?)",
                          case["id"], attempt, step, at, actor)
            for alert in alerts:
                self._run("INSERT INTO wf_alerts VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET open=excluded.open, data=excluded.data", alert["id"], alert["case_id"],
                          int(alert["ended_at"] is None), json.dumps(alert))
            for at, actor, role, action, target, reason in audits:
                self._run("INSERT INTO audit (at, actor, role, action, target, reason) VALUES (?,?,?,?,?,?)",
                          at, actor, role, action, target, reason)
            for event, whom in events:
                seq = self.db.execute("INSERT INTO wf_events (at, data) VALUES (?,?)",
                                      (event["at"], json.dumps(event))).lastrowid
                for who in dict.fromkeys(whom):
                    self._run("INSERT INTO wf_inbox VALUES (?,?)", who, seq)
                told.append({"id": seq, **event})
            if ambulance:
                self._run("UPDATE wf_ambulances SET data=? WHERE id=?", json.dumps(ambulance), ambulance["id"])
                self.kept.clear()
            if times and times.get("drop"):
                self._run("DELETE FROM wf_step_times WHERE case_ref=?", times["case_ref"])
            elif times:
                self._run("INSERT OR REPLACE INTO wf_step_times VALUES (?,?,?)", times["case_ref"],
                          int(times["simulated"]), json.dumps(times))
            if forget:  # the moves of this public alert
                moved = [r["seq"] for r in self._run(  # the authority gets every move, so its own events are enough to look through
                    "SELECT e.seq FROM wf_inbox i JOIN wf_events e ON e.seq=i.seq WHERE i.who='authority' AND json_extract(e.data, '$.type')='public_alert_moved' "
                    "AND json_extract(e.data, '$.data.alert_id')=?", forget)]
                moved += [r["seq"] for r in self._run(
                    "SELECT e.seq FROM wf_inbox i JOIN wf_events e ON e.seq=i.seq WHERE i.who='service' AND json_extract(e.data, '$.type')='public_alert_moved' "
                    "AND json_extract(e.data, '$.case_id')=?", case["id"])]
                for table in ("wf_inbox", "wf_events"):
                    self.db.executemany(f"DELETE FROM {table} WHERE seq=?", [(n,) for n in moved])
            if track == "delete":
                self._run("DELETE FROM wf_track WHERE case_id=?", case["id"])
                self.places.pop(case["id"], None)
        return told

    def case(self, case_id):
        rows = self._run("SELECT data FROM wf_cases WHERE id=?", case_id)
        return json.loads(rows[0]["data"]) if rows else None

    def by_request(self, username, request_id):
        rows = self._run("SELECT data FROM wf_cases WHERE created_by=? AND request_id=?", username, request_id)
        return json.loads(rows[0]["data"]) if rows else None

    def cases(self, column=None, value=None, status=None, limit=200):
        """Newest first: every case that is still running, and of the finished ones the last `limit`."""
        assert column in (None, "sending", "receiving", "driver")
        where, values = ["1=1"], []
        if column:
            where.append(f"{column}=?")
            values.append(value)
        if status:
            wanted = [status] if isinstance(status, str) else list(status)
            where.append(f"status IN ({','.join('?' * len(wanted))})")
            values += wanted
        where, running = " AND ".join(where), "status IN ('open', 'waiting_for_confirmation')"
        rows = self._run(f"SELECT data FROM wf_cases WHERE {where} AND ({running} OR id IN (SELECT id FROM wf_cases WHERE {where} "
                         f"AND NOT {running} ORDER BY created_at DESC LIMIT ?)) ORDER BY created_at DESC", *values, *values, limit)
        return [json.loads(r["data"]) for r in rows]

    def steps(self, case_id):
        return [dict(r) for r in self._run("SELECT attempt, step, at, actor FROM wf_steps WHERE case_id=? ORDER BY seq", case_id)]

    def audit(self, target):
        return [dict(r) for r in self._run("SELECT at, actor, role, action, reason FROM audit WHERE target=? ORDER BY seq", target)]

    # ---- events, alerts, positions --------------------------------------------

    def events(self, who, after, limit=200):
        rows = self._run("SELECT e.seq, e.data FROM wf_inbox i JOIN wf_events e ON e.seq=i.seq "
                         "WHERE i.who=? AND i.seq>? ORDER BY i.seq LIMIT ?", who, after, limit)
        return [{"id": r["seq"], **json.loads(r["data"])} for r in rows]

    def last_event(self, who):
        return self._run("SELECT COALESCE(MAX(seq), 0) AS n FROM wf_inbox WHERE who=?", who)[0]["n"]

    def alert(self, alert_id):
        rows = self._run("SELECT data FROM wf_alerts WHERE id=?", alert_id)
        return json.loads(rows[0]["data"]) if rows else None

    def alerts(self, open_only=False):
        rows = self._run("SELECT data FROM wf_alerts" + (" WHERE open=1" if open_only else "") + " ORDER BY rowid DESC LIMIT 100")
        return [json.loads(r["data"]) for r in rows]

    def add_position(self, case_id, at, lat, lon, simulated, phone_seq=None, accuracy_m=None, speed_kmh=None, heading=None, received_at=None):
        """Kept only while the case is open, also if it closes at this very moment."""
        with self.lock:
            self._run("INSERT INTO wf_track (case_id, at, lat, lon, simulated, phone_seq, accuracy_m, speed_kmh, heading, received_at) "
                      "SELECT ?,?,?,?,?,?,?,?,?,? WHERE EXISTS "
                      "(SELECT 1 FROM wf_cases WHERE id=? AND status='open')", case_id, at, lat, lon, int(simulated), phone_seq, accuracy_m, speed_kmh, heading, received_at, case_id)
            self.places.pop(case_id, None)
            self.version += 1

    def position(self, case_id):
        with self.lock:
            if case_id not in self.places:
                rows = self._run("SELECT seq, at, lat, lon, simulated, phone_seq, accuracy_m, speed_kmh, heading, received_at FROM wf_track WHERE case_id=? ORDER BY seq DESC LIMIT 1", case_id)
                self.places[case_id] = dict(rows[0]) if rows else None
            return self.places[case_id] and dict(self.places[case_id])

    def track(self, case_id, limit=60):
        """The last positions, newest first."""
        return [dict(r) for r in self._run("SELECT at, lat, lon FROM wf_track WHERE case_id=? ORDER BY seq DESC LIMIT ?", case_id, limit)]

    def track_size(self, case_id):
        return self._run("SELECT COUNT(*) AS n FROM wf_track WHERE case_id=?", case_id)[0]["n"]

    def step_times(self):
        return [json.loads(r["data"]) for r in self._run("SELECT data FROM wf_step_times ORDER BY rowid")]

"""Storage of the patient transfer workflow: same SQLite file as the rest, on a connection of its own. Every query
is here. A case is one JSON document; what must be unique or searched has its own column."""
import contextlib
import json
import sqlite3
import threading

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
    lat REAL NOT NULL, lon REAL NOT NULL, simulated INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS wf_track_case ON wf_track (case_id, seq);
CREATE TABLE IF NOT EXISTS wf_step_times (case_ref TEXT PRIMARY KEY, simulated INTEGER NOT NULL, data TEXT NOT NULL);
"""
TABLES = ("wf_members", "wf_hospitals", "wf_ambulances", "wf_cases", "wf_steps", "wf_events", "wf_inbox", "wf_alerts",
          "wf_track", "wf_step_times")


class Taken(Exception):
    """The ambulance already has a job."""


class WorkflowStore:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.execute("PRAGMA secure_delete = ON")  # deleted positions are overwritten, not only unlinked
        self.db.executescript(SCHEMA)

    def _run(self, sql, *values):
        with self.lock:
            return self.db.execute(sql, values).fetchall()

    @contextlib.contextmanager
    def together(self):
        """All or nothing. Keep it short: nothing slow may run inside."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")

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

    def empty(self):
        return not self._run("SELECT 1 FROM wf_hospitals LIMIT 1")

    def org(self, username):
        rows = self._run("SELECT org FROM wf_members WHERE username=?", username)
        return rows[0]["org"] if rows else None

    def hospitals(self):
        return {r["id"]: json.loads(r["data"]) for r in self._run("SELECT * FROM wf_hospitals ORDER BY rowid")}

    def ambulances(self):
        return {r["id"]: json.loads(r["data"]) for r in self._run("SELECT * FROM wf_ambulances ORDER BY id")}

    def busy(self):
        """{ambulance: case id} of the ambulances that have a job."""
        return {r["ambulance"]: r["id"] for r in
                self._run("SELECT id, ambulance FROM wf_cases WHERE status='open' AND ambulance IS NOT NULL")}

    # ---- cases ----------------------------------------------------------------

    def save(self, case, steps=(), events=(), audits=(), alerts=(), track="keep", ambulance=None, times=None):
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
                self._run("INSERT OR REPLACE INTO wf_alerts VALUES (?,?,?,?)", alert["id"], alert["case_id"],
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
            if times and times.get("drop"):
                self._run("DELETE FROM wf_step_times WHERE case_ref=?", times["case_ref"])
            elif times:
                self._run("INSERT OR REPLACE INTO wf_step_times VALUES (?,?,?)", times["case_ref"],
                          int(times["simulated"]), json.dumps(times))
            if track == "delete":
                self._run("DELETE FROM wf_track WHERE case_id=?", case["id"])
        return told

    def case(self, case_id):
        rows = self._run("SELECT data FROM wf_cases WHERE id=?", case_id)
        return json.loads(rows[0]["data"]) if rows else None

    def by_request(self, username, request_id):
        rows = self._run("SELECT data FROM wf_cases WHERE created_by=? AND request_id=?", username, request_id)
        return json.loads(rows[0]["data"]) if rows else None

    def cases(self, column=None, value=None, status=None, limit=200):
        assert column in (None, "sending", "receiving", "driver")
        where, values = ["1=1"], []
        if column:
            where.append(f"{column}=?")
            values.append(value)
        if status:
            wanted = [status] if isinstance(status, str) else list(status)
            where.append(f"status IN ({','.join('?' * len(wanted))})")
            values += wanted
        rows = self._run(f"SELECT data FROM wf_cases WHERE {' AND '.join(where)} ORDER BY created_at DESC LIMIT ?",
                         *values, limit)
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

    def add_position(self, case_id, at, lat, lon, simulated):
        """Kept only while the case is open, also if it closes at this very moment."""
        self._run("INSERT INTO wf_track (case_id, at, lat, lon, simulated) SELECT ?,?,?,?,? WHERE EXISTS "
                  "(SELECT 1 FROM wf_cases WHERE id=? AND status='open')", case_id, at, lat, lon, int(simulated), case_id)

    def position(self, case_id):
        rows = self._run("SELECT seq, at, lat, lon, simulated FROM wf_track WHERE case_id=? ORDER BY seq DESC LIMIT 1", case_id)
        return dict(rows[0]) if rows else None

    def track(self, case_id, limit=60):
        """The last positions, newest first."""
        return [dict(r) for r in self._run("SELECT at, lat, lon FROM wf_track WHERE case_id=? ORDER BY seq DESC LIMIT ?", case_id, limit)]

    def track_size(self, case_id):
        return self._run("SELECT COUNT(*) AS n FROM wf_track WHERE case_id=?", case_id)[0]["n"]

    def step_times(self):
        return [json.loads(r["data"]) for r in self._run("SELECT data FROM wf_step_times ORDER BY rowid")]

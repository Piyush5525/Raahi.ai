"""Storage for the backend. SQLite today; every query is in this file so that PostgreSQL can replace it
(see other/docs/storage.md). Incidents are not stored: System 5 works them out again from the stored events."""
import json
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, role TEXT NOT NULL, salt BLOB NOT NULL,
    hash BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS tokens (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
    payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL,
    role TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (id TEXT PRIMARY KEY, owner TEXT NOT NULL, created TEXT NOT NULL, ended TEXT);
CREATE TABLE IF NOT EXISTS trip_state (id TEXT PRIMARY KEY, saved_at REAL NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS track (trip_id TEXT NOT NULL, at TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.execute("PRAGMA secure_delete = ON")  # deleted tracks are overwritten, not only unlinked
        self.db.executescript(SCHEMA)

    def _run(self, sql, *values):
        with self.lock:
            return self.db.execute(sql, values).fetchall()

    def save_user(self, username, role, salt, digest):
        self._run("INSERT OR REPLACE INTO users VALUES (?,?,?,?)", username, role, salt, digest)

    def user(self, username):
        rows = self._run("SELECT * FROM users WHERE username=?", username)
        return dict(rows[0]) if rows else None

    def dump_users(self):
        return [dict(r) for r in self._run("SELECT * FROM users")]

    def save_token(self, token_hash, username, expires):
        self._run("INSERT INTO tokens VALUES (?,?,?)", token_hash, username, expires)

    def token(self, token_hash):
        rows = self._run("SELECT * FROM tokens WHERE token_hash=?", token_hash)
        return dict(rows[0]) if rows else None

    def add_event(self, kind, payload):
        self._run("INSERT INTO events (kind, payload) VALUES (?,?)", kind, json.dumps(payload))

    def events(self):
        return [(r["kind"], json.loads(r["payload"])) for r in self._run("SELECT * FROM events ORDER BY seq")]

    def add_audit(self, at, actor, role, action, target, reason):
        self._run("INSERT INTO audit (at, actor, role, action, target, reason) VALUES (?,?,?,?,?,?)",
                  at, actor, role, action, target, reason)

    def audit(self, targets):
        marks = ",".join("?" * len(targets))
        return [dict(r) for r in self._run(f"SELECT * FROM audit WHERE target IN ({marks}) ORDER BY seq", *targets)]

    def add_trip(self, trip_id, owner, created):
        self._run("INSERT INTO trips VALUES (?,?,?,NULL)", trip_id, owner, created)

    def end_trip(self, trip_id, at):
        self._run("UPDATE trips SET ended=? WHERE id=?", at, trip_id)
        self._run("DELETE FROM track WHERE trip_id=?", trip_id)
        self._run("DELETE FROM trip_state WHERE id=?", trip_id)

    def save_trip(self, trip_id, saved_at, data):
        """What an active trip needs to carry on after a restart. It holds a position, so it goes at trip end."""
        self._run("INSERT OR REPLACE INTO trip_state VALUES (?,?,?)", trip_id, saved_at, json.dumps(data))

    def saved_trips(self):
        return [(r["id"], r["saved_at"], json.loads(r["data"])) for r in self._run("SELECT * FROM trip_state")]

    def drop_orphan_tracks(self):
        """A track is kept only for a trip that can still be resumed."""
        self._run("DELETE FROM track WHERE trip_id NOT IN (SELECT id FROM trip_state)")

    def add_track(self, trip_id, at, lat, lon):
        self._run("INSERT INTO track VALUES (?,?,?,?)", trip_id, at, lat, lon)

    def track_size(self, trip_id):
        return self._run("SELECT COUNT(*) AS n FROM track WHERE trip_id=?", trip_id)[0]["n"]

"""The stores (api_store.py, workflow_store.py) on PostgreSQL, in the schema "ops" of the V1 database.

Both stores write SQL for SQLite. `Pg` is a connection that takes exactly those statements and says them in PostgreSQL's words, so
that there is one set of queries and one set of rules. Only what the two stores use is translated; anything else fails loudly.
"""
import re
import sqlite3
from functools import lru_cache

import psycopg

SCHEMA = "ops"
KEYS = {"users": ("username",), "trip_state": ("id",), "wf_step_times": ("case_ref",)}  # tables written with INSERT OR REPLACE
SERIAL = ("events", "audit", "wf_steps", "wf_events", "wf_track")  # tables numbered by "seq"
OLD_ORDER = ("wf_hospitals", "wf_alerts", "wf_step_times")  # tables read in the order they were filled


def table(sql):
    """One CREATE TABLE of SQLite in PostgreSQL's words."""
    for old, new in (("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY"), (" BLOB", " BYTEA"), (" REAL", " DOUBLE PRECISION"),
                     (") WITHOUT ROWID", ")"), ("phone_seq INTEGER", "phone_seq BIGINT"), ("seq INTEGER", "seq BIGINT")):
        sql = sql.replace(old, new)
    name = re.search(r"CREATE TABLE IF NOT EXISTS (\w+)", sql)
    if name and name.group(1) in OLD_ORDER:
        sql = sql.rstrip()[:-1] + ", rowid BIGSERIAL)"
    return sql


def said(sql):
    """One statement of the stores in PostgreSQL's words."""
    sql = re.sub(r"json_extract\((\w+\.)?data,\s*'\$\.([\w.]+)'\)", lambda m: f"({m.group(1) or ''}data::jsonb #>> '{{{m.group(2).replace('.', ',')}}}')", sql)
    sql = sql.replace("%", "%%").replace("?", "%s")
    found = re.match(r"INSERT OR (REPLACE|IGNORE) INTO (\w+)", sql)
    if found:
        sql = sql.replace(f"INSERT OR {found.group(1)}", "INSERT", 1)
        if found.group(1) == "IGNORE":
            sql += " ON CONFLICT DO NOTHING"
        else:
            sql += f" ON CONFLICT ({', '.join(KEYS[found.group(2)])}) DO UPDATE SET {{set:{found.group(2)}}}"
    return sql.replace("BEGIN IMMEDIATE", "BEGIN")


class Row(tuple):
    """Like sqlite3.Row: by number, by name, and dict(row) works."""
    names = ()

    def keys(self):
        return list(self.names)

    def __getitem__(self, at):
        return tuple.__getitem__(self, self.names.index(at) if isinstance(at, str) else at)


@lru_cache(500)
def kind_of(names):
    return type("Row", (Row,), {"names": names})


def rows(cursor):
    kind = kind_of(tuple(c.name for c in cursor.description or ()))
    return lambda values: kind(bytes(v) if isinstance(v, memoryview) else v for v in values)


class Done:
    """What sqlite3 gives back from execute()."""

    def __init__(self, found, lastrowid=None):
        self.found, self.lastrowid = found, lastrowid

    def fetchall(self):
        return self.found

    def __iter__(self):
        return iter(self.found)


class Pg:
    """One connection. Lost ones are opened again, but never in the middle of a change: then the whole change fails."""

    def __init__(self, address):
        """address: postgresql://...; with #name at the end for another schema than "ops" (the tests)."""
        address, _, schema = address.partition("#")
        self.schema, self.address, self.words = schema or SCHEMA, re.sub(r"^postgresql\+\w+:", "postgresql:", address), {}
        self.inside = False  # a change of several statements is being made
        self.over = False  # closed on purpose: a late call must not open it again
        self._open()

    def _open(self):
        self.db = psycopg.connect(self.address, autocommit=True, cursor_factory=psycopg.ClientCursor, row_factory=rows, connect_timeout=5,
                                  keepalives_idle=30, options=f"-c search_path={self.schema},public -c idle_in_transaction_session_timeout=30000")

    def _words(self, sql):
        if sql not in self.words:
            text = said(sql)
            for name in re.findall(r"\{set:(\w+)\}", text):
                kept = [r[0] for r in self.db.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                                                      "AND column_name<>'rowid' ORDER BY ordinal_position", (self.schema, name))]
                text = text.replace(f"{{set:{name}}}", ", ".join(f"{c}=excluded.{c}" for c in kept if c not in KEYS[name]))
            if re.match(r"INSERT INTO wf_events ", text):
                text += " RETURNING seq"
            self.words[sql] = text
        return self.words[sql]

    def execute(self, sql, values=()):
        if sql.startswith("PRAGMA"):
            return Done([])
        if self.over:
            raise sqlite3.ProgrammingError("Cannot operate on a closed database.")
        values = tuple(v.replace("\0", "\ufffd") if isinstance(v, str) else v for v in values)  # PostgreSQL has no zero byte in text: nothing is found by one, and none is kept
        inside, self.inside = self.inside, sql.startswith("BEGIN") or self.inside and sql not in ("COMMIT", "ROLLBACK")
        if self.db.closed or self.db.broken:
            self._open()
            if sql == "ROLLBACK":  # the lost connection took the half-made change with it
                return Done([])
            if inside:
                raise sqlite3.OperationalError("the database connection was lost")
        try:
            cursor = self.db.execute(self._words(sql), values)
        except psycopg.errors.IntegrityError as error:
            raise sqlite3.IntegrityError(str(error)) from None
        except psycopg.OperationalError:
            # only a question on its own is asked again: of anything else nobody knows whether it was done, so the caller must hear of it
            if inside or not sql.startswith(("SELECT", "BEGIN")) or not (self.db.closed or self.db.broken):
                raise
            self._open()
            cursor = self.db.execute(self._words(sql), values)
        found = cursor.fetchall() if cursor.description else []
        return Done(found, found[0][0] if found and sql.startswith("INSERT INTO wf_events") else None)

    def executemany(self, sql, many):
        for values in many:
            self.execute(sql, values)

    def executescript(self, script):
        self.db.execute(f"CREATE SCHEMA IF NOT EXISTS {self.schema}")
        for sql in filter(None, (s.strip() for s in script.split(";"))):
            self.db.execute(table(sql))

    def close(self):
        self.over = True
        self.db.close()


def connect(where):
    """where: a file (SQLite), or a postgresql address."""
    if str(where).startswith("postgresql"):
        return Pg(str(where))
    db = sqlite3.connect(str(where), check_same_thread=False, isolation_level=None, timeout=30)
    db.row_factory = sqlite3.Row
    return db

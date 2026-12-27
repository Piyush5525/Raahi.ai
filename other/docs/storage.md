# Storage: SQLite now, PostgreSQL/PostGIS later

**Now.** `backend/src/api_store.py` is the only code that touches the database (`backend/data/app/raahi.db`, not committed).
Stored: users (scrypt hashes), session tokens (hashed), an append-only `events` table (reports and operator
decisions, gate marks), an audit trail, trip records, and for *active* trips only their positions and the state
needed to resume after a restart. Incidents and road status are not stored; they are worked out again from the events.

**Move, when there is more than one server process or real users.**
1. Write `PgStore` with the same methods as `Store`; nothing else changes.
2. `events.payload` becomes `jsonb`; add generated columns for report location and `observed_at`.
3. Add PostGIS: `geometry(Point, 4326)` for reports and `geometry(LineString, 4326)` for road segments, with GiST
   indexes, so matching a report to segments can be a query.
4. Road status and active trips are in memory today. Before running two processes, move them to tables with a
   version column, update with `WHERE version = ...`, and send changes with `LISTEN/NOTIFY`.
5. Raw tracks: a separate table partitioned by day, with a scheduled purge in addition to deletion at trip end.
6. Copy data by replaying `events` and `audit` in `seq` order; compare incident lists from both stores.

**Known limits today.** One process only.

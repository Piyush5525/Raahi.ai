"""Tests on a PostgreSQL database that is made for them and thrown away afterwards. The records of the app are never touched.

    python backend/scripts/test_postgres.py                  # the workflow tests and the tests of live operation
    python backend/scripts/test_postgres.py backend/tests/test_live.py -x
"""
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import psycopg

from v1.settings import settings


def scratch():
    """(address of a new empty database with PostGIS and our tables, how to throw it away)."""
    main = settings().database()
    if not main:
        raise SystemExit("no database: run backend/scripts/dev.ps1 services")
    plain, name = main.replace("postgresql+psycopg:", "postgresql:"), f"raahi_test_{secrets.token_hex(4)}"
    with psycopg.connect(plain, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
    mine = main.rsplit("/", 1)[0] + "/" + name
    with psycopg.connect(mine.replace("postgresql+psycopg:", "postgresql:"), autocommit=True) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    def drop():
        with psycopg.connect(plain, autocommit=True) as admin:
            admin.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")

    return mine, drop


def main():
    address, drop = scratch()
    env = {**os.environ, "DATABASE_URL": address, "RAAHI_TEST_POSTGRES": address, "PYTHONUTF8": "1"}
    try:
        for step in (["-m", "alembic", "-c", str(ROOT / "alembic.ini"), "upgrade", "head"], [str(ROOT / "src" / "v1" / "hospitals.py"), "import"]):
            subprocess.run([sys.executable, *step], env=env, check=True)
        wanted = sys.argv[1:] or [*map(str, sorted((ROOT / "tests").glob("test_wf_*.py"))), str(ROOT / "tests" / "test_live.py")]
        return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *wanted], env=env, cwd=ROOT.parent).returncode
    finally:
        drop()


if __name__ == "__main__":
    raise SystemExit(main())

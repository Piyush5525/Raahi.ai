"""The servers and the browser of the tests in this folder. Run: .venv\\Scripts\\python.exe -m pytest frontend/e2e -q

Build the screens first: npm run web:build in frontend/apps. The live tests need the database in Docker (dev.ps1 services).
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path[:0] = [str(BACKEND / "src"), str(BACKEND.parent / "ML" / "src"), str(BACKEND / "tests"), str(BACKEND / "scripts")]
import no_outside  # noqa: E402

no_outside.on()  # before anything of ours is loaded: a test never asks a service that sends a bill
os.environ.update(RAAHI_ZERO_COST="true", RAAHI_AI="off")

import api_run  # noqa: E402
import isolate  # noqa: E402
import ways_api  # noqa: E402
from v1 import db, settings as v1_settings  # noqa: E402
from world import Demo, Site, password  # noqa: E402

CALM = {}
USERS = {**api_run.ACCOUNTS, "receiver5": "receiving_hospital"}
expect.set_options(timeout=20_000)


def built(*where, **how):
    """(app, service, transfers) of a new server."""
    made = []

    class Kept(api_run.Workflow):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            made.append(self)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(api_run, "Workflow", Kept)
        return *api_run.build(*where, city="gurugram", **how), made[0]


@pytest.fixture(scope="session", autouse=True)
def own_world():
    """Passwords of the tests instead of those in .env, and the road map loaded only once."""
    patch, city = pytest.MonkeyPatch(), {}
    load = api_run.environment

    def once(name):
        if name not in city:
            city[name] = load(name)
        return city[name]

    patch.setattr(api_run, "environment", once)
    patch.setattr(api_run, "demo_passwords", lambda path=None, accounts=None: {n: password(n) for n in USERS})
    patch.setattr(ways_api, "PER_MINUTE", 100_000)
    yield
    patch.undo()


@pytest.fixture(scope="session")
def browser():
    # Playwright and Edge get a console of their own: nothing they send can reach this or another terminal
    with isolate.children(), sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", args=["--enable-unsafe-swiftshader", "--use-angle=d3d11", "--ignore-gpu-blocklist"])
        yield b
        b.close()


@pytest.fixture
def demo(browser, tmp_path, live_records):
    router = api_run.environment("gurugram").engine.router  # loaded once: the traffic of the last test must not stay in it
    calm = CALM.setdefault("speeds", (list(router.speeds), router.vmax))
    router.speeds, router.vmax = list(calm[0]), calm[1]
    site = Demo(browser, lambda: built(tmp_path / "e2e.db"))
    kept = {k: dict(site.env.engine.cfg[k]) for k in ("status", "gps", "reroute")}
    yield site
    site.env.engine.cfg.update(kept)
    site.close()
    site.check()


@pytest.fixture(scope="module")
def simulator(browser, tmp_path_factory, live_records):
    file = tmp_path_factory.mktemp("simulator") / "simulator.db"
    site = Site(browser, lambda: built(file, only_simulation=True))
    yield site
    site.close()


@pytest.fixture(scope="session")
def live_records():
    """The address of an empty database with our tables and the five hospitals. It is thrown away at the end."""
    import psycopg
    from test_postgres import scratch

    try:
        address, drop = scratch()
    except (psycopg.OperationalError, SystemExit):
        pytest.skip("needs the database in Docker: backend\\scripts\\dev.ps1 services")
    patch = pytest.MonkeyPatch()
    patch.setenv("DATABASE_URL", address)
    for step in (["-m", "alembic", "-c", str(BACKEND / "alembic.ini"), "upgrade", "head"], [str(BACKEND / "src" / "v1" / "hospitals.py"), "import"]):
        subprocess.run([sys.executable, *step], check=True, capture_output=True, env={**os.environ, "PYTHONUTF8": "1"})
    v1_settings.settings.cache_clear(), db.engine.cache_clear()
    yield address
    db.engine().dispose()
    patch.undo()
    v1_settings.settings.cache_clear(), db.engine.cache_clear()
    drop()


@pytest.fixture(scope="module")
def live(browser, live_records):
    site = Site(browser, lambda: built(live=True))
    yield site
    site.close()


@pytest.fixture(autouse=True)
def nothing_wrong(request):
    """After each test on a shared server: no error on a page, and no call to another address."""
    yield
    for name in ("live", "simulator"):
        if name in request.fixturenames:
            site = request.getfixturevalue(name)
            for c in site.contexts:
                c.close()
            site.contexts = []
            try:
                site.check()
            finally:
                site.problems, site.expected = [], []

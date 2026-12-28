"""The simulator: a server of its own beside the normal one, only for made-up drives.

    python backend/src/api_run.py --simulator     # http://127.0.0.1:8100, or: backend\\scripts\\dev.ps1 simulator

It cannot touch anything real, for three reasons that do not depend on each other:
  addresses   only the map, the list of hospitals and /v1/simulation answer here. Everything else, also every live connection, is refused
  own file    its sign-ins are in backend/data/app/simulator.db. It has no transfers, ambulances, patients, reports or positions
  database    it reads the hospitals from PostgreSQL with a connection that the database itself keeps read-only

The normal server refuses /v1/simulation. It only says whether the simulator runs, and can start it as a process of its own.
"""
import atexit
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, Field

PORT = 8100
NAME = "raahi-simulator"
ROLES = ("operator", "authority", "ambulance_service")  # who is shown the way to it
READ = ("/v1/map/", "/v1/hospitals", "/v1/simulation/", "/v1/simulator/hello", "/api/me", "/health")
WRITE = ("/api/login", "/api/logout", "/v1/simulation/plan", "/v1/simulator/enter")
COMMAND = r"powershell -ExecutionPolicy Bypass -File backend\scripts\dev.ps1 simulator"
PAGE = ("/", "/index.html", "/logo.svg", "/favicon.ico")
NO = "This is the simulator. It has no real records and keeps none."


def read_only():
    """Every PostgreSQL connection of this process may only read: the database refuses a write, whatever our code does."""
    os.environ["PGOPTIONS"] = (os.environ.get("PGOPTIONS", "") + " -c default_transaction_read_only=on").strip()


def allowed(method, path):
    if method in ("GET", "HEAD"):
        return path in PAGE or path.startswith(("/assets/", "/cesium/", *READ))
    return method == "POST" and path in WRITE or method == "OPTIONS"


class OnlySimulation:
    """Stands before everything else, also before live connections."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await receive()
            return await send({"type": "websocket.close", "code": 1008, "reason": NO})
        if scope["type"] == "http" and not allowed(scope["method"], scope["path"]):
            body = json.dumps({"detail": NO}).encode()
            await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            return await send({"type": "http.response.body", "body": body})
        return await self.app(scope, receive, send)


KEY = Path(__file__).resolve().parents[1] / "data" / "app" / "simulator.key"
PASS_S = 60


def key():
    """Known only to the two servers of this computer. Made once; never in Git."""
    if not KEY.exists():
        KEY.parent.mkdir(parents=True, exist_ok=True)
        try:
            with KEY.open("x", encoding="ascii") as out:
                out.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    return bytes.fromhex(KEY.read_text(encoding="ascii").strip())


def _sign(text):
    return hmac.new(key(), f"raahi-simulator:{text}".encode(), hashlib.sha256).hexdigest()


def make_pass(username, role):
    """For somebody who is signed in to the normal server: good once, for a minute, and only at the simulator."""
    text = json.dumps([username, role, time.time() + PASS_S, secrets.token_hex(8)]).encode().hex()
    return f"{text}.{_sign(text)}"


class Passes:
    def __init__(self):
        self.used, self.lock = {}, threading.Lock()

    def read(self, given):
        """(username, role) of a good pass that was not used before, else None."""
        text, _, sign = given.partition(".")
        if not given.isascii() or not hmac.compare_digest(sign, _sign(text)):
            return None
        username, role, until, one = json.loads(bytes.fromhex(text))
        now = time.time()
        with self.lock:
            self.used = {k: t for k, t in self.used.items() if t > now}
            if until <= now or one in self.used:
                return None
            self.used[one] = until
        return username, role


class PassIn(BaseModel):
    ticket: str = Field(max_length=2000)


def add(app, screens=None, service=None):
    """On the simulator. screens: the folder of the built screens; its page is marked, so that it says SIMULATION ONLY before anybody signs in."""
    if screens and (screens / "index.html").exists():
        from fastapi.responses import HTMLResponse

        @app.get("/", include_in_schema=False)
        @app.get("/index.html", include_in_schema=False)
        def page():
            text = (screens / "index.html").read_text(encoding="utf-8")
            return HTMLResponse(text.replace("<html", '<html data-simulation="yes"', 1), headers={"Cache-Control": "no-cache"})

    @app.get("/v1/simulator/hello")
    def hello():
        return {"app": NAME}

    if service:
        passes = Passes()

        @app.post("/v1/simulator/enter")
        def enter(body: PassIn):
            who = passes.read(body.ticket)
            user = who and who[1] in ROLES and service.store.user(who[0])
            if not user or user["role"] != who[1]:
                raise HTTPException(401, "this pass is not good any more; sign in")
            return service.session(user["role"], who[0])

    app.add_middleware(OnlySimulation)


class Door:
    """On the normal server: does the simulator run on this computer? Asks this computer only."""

    def __init__(self, port=PORT):
        self.port, self.seen, self.process = port, (0.0, False), None

    def running(self):
        at, was = self.seen
        if time.monotonic() - at < 2 and at:
            return was
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}/v1/simulator/hello", timeout=1.5) as reply:
                found = json.loads(reply.read(200)).get("app") == NAME
        except (OSError, ValueError, AttributeError):
            found = False
        self.seen = time.monotonic(), found
        return found

    def start(self):
        """Starts the simulator on this computer: always the same command, nothing from the request. True if it was not running yet."""
        if self.running() or self.process and self.process.poll() is None:
            return False
        root = Path(__file__).resolve().parent
        log = root.parents[1] / "data" / "simulator.txt"
        log.parent.mkdir(exist_ok=True)
        with log.open("w", encoding="utf-8") as out:
            self.process = subprocess.Popen([sys.executable, str(root / "api_run.py"), "--simulator", "--port", str(self.port)], cwd=root.parents[1], stdin=subprocess.DEVNULL, stdout=out,
                                            stderr=subprocess.STDOUT, env={**os.environ, "RAAHI_AI": "off", "PYTHONUTF8": "1"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        atexit.register(self.stop)
        return True

    def stop(self):
        """Only the one that was started here."""
        if self.process and self.process.poll() is None:
            self.process.terminate()

    def state(self):
        return {"running": self.running(), "port": self.port, "command": COMMAND}

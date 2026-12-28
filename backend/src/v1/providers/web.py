"""Asking an outside service: never raises, never lets a key out in an error or a log, keeps to our own limits."""
import logging
import re
import threading
import time
from datetime import datetime, timezone

import httpx

from v1.providers import Answer

logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines hold whole addresses, and TomTom's key is in the address


class Limit:
    """At most so many a minute and a day. The day is counted in the cache too, so that a restart does not begin again."""

    def __init__(self, name, per_minute, per_day, cache=None, clock=time.time):
        self.name, self.per_minute, self.per_day, self.cache, self.clock = name, per_minute, per_day, cache, clock
        self.recent, self.day, self.today, self.lock = [], None, 0, threading.Lock()

    def used(self):
        """Requests today, as far as this computer knows."""
        with self.lock:
            return self.today if self.day == datetime.fromtimestamp(self.clock(), timezone.utc).strftime("%Y%m%d") else 0

    def allows(self):
        with self.lock:
            now = self.clock()
            day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%d")
            if day != self.day:
                self.day, self.today = day, 0
            self.recent = [t for t in self.recent if now - t < 60]
            if len(self.recent) >= self.per_minute or self.today >= self.per_day:
                return False
            self.recent.append(now)
            shared = self.cache.count(f"v1:asked:{self.name}:{day}", 172_800) if self.cache else None
            self.today = max(self.today + 1, shared or 0)
            return self.today <= self.per_day


def may_keep_s(headers):
    """How long the reply itself allows us to keep it. Nothing said, or no-store: not at all."""
    told = headers.get("cache-control", "").lower()
    found = re.search(r"max-age=(\d+)", told)
    return 0 if "no-store" in told or "no-cache" in told or not found else int(found.group(1))


class Web:
    def __init__(self, name, key, limit, cache=None, transport=None, keep_at_most_s=60, told=None, off=""):
        """off: why this provider may not be asked at all; then no request ever leaves. told: called with each Answer that came from outside, to keep a record of what works."""
        self.name, self.key, self.limit, self.cache, self.keep_at_most_s = name, key, limit, cache, keep_at_most_s
        self.told, self.off = told, off
        self.client = httpx.Client(timeout=httpx.Timeout(8, connect=4), transport=transport)

    def ask(self, method, url, keep_as=None, **more):
        answer = self._ask(method, url, keep_as, **more)
        if self.told and not (answer.ok and answer.why):  # not one that was kept
            self.told(answer)
        return answer

    def _ask(self, method, url, keep_as=None, **more):
        """An Answer whose data is the reply's JSON."""
        if self.off:
            return Answer(self.name, "switched_off", why=self.off)
        if not self.key:
            return Answer(self.name, "unconfigured", why="no key is set")
        kept = self.cache.get(keep_as) if self.cache and keep_as else None
        if kept:
            return Answer(self.name, "ok", kept["data"], "kept as the provider allows", datetime.fromisoformat(kept["asked_at"]))
        if not self.limit.allows():
            return Answer(self.name, "busy", why="our own limit on requests is reached")
        try:
            reply = self.client.request(method, url, **more)
            if reply.status_code in (401, 403):
                return Answer(self.name, "refused", why=f"the provider refused the key or this service ({reply.status_code})")
            if reply.status_code != 200:
                return Answer(self.name, "busy" if reply.status_code == 429 else "unavailable", why=f"the provider answered {reply.status_code}")
            answer = Answer(self.name, "ok", reply.json())
        except (httpx.HTTPError, ValueError) as error:  # its text can hold the address with the key: only the kind is told
            return Answer(self.name, "unavailable", why=type(error).__name__)
        seconds = min(may_keep_s(reply.headers), self.keep_at_most_s)
        if self.cache and keep_as and seconds:
            self.cache.put(keep_as, {"data": answer.data, "asked_at": answer.asked_at.isoformat()}, seconds)
        return answer

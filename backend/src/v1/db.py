"""One small pool of database connections and one cache client. Neither being there never stops the rest of the app."""
import json
from functools import lru_cache

import redis
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from v1.settings import settings


@lru_cache
def engine():
    address = settings().database()
    if not address:
        raise LookupError("the V1 database is not set up: run backend/scripts/dev.ps1 services")
    return create_engine(address, pool_size=5, max_overflow=5, pool_pre_ping=True, pool_timeout=5, connect_args={"connect_timeout": 3})


def session():
    return Session(engine(), expire_on_commit=False)


class Cache:
    """Redis for short-lived things. When it is away, everything is simply worked out again."""

    def __init__(self, address=None):
        address = address or settings().cache()
        self.redis = redis.Redis.from_url(address, socket_timeout=1, socket_connect_timeout=1, decode_responses=True) if address else None

    def get(self, key):
        try:
            found = self.redis.get(key) if self.redis else None
            return json.loads(found) if found else None
        except (redis.RedisError, ValueError):
            return None

    def put(self, key, value, seconds):
        try:
            if self.redis:
                self.redis.set(key, json.dumps(value), ex=int(seconds))
                return True
        except redis.RedisError:
            pass
        return False

    def count(self, key, seconds):
        """One more of this; None if there is no cache to count in."""
        try:
            if self.redis:
                with self.redis.pipeline() as pipe:
                    return pipe.incr(key).expire(key, int(seconds), nx=True).execute()[0]
        except redis.RedisError:
            pass
        return None

    def alive(self):
        try:
            return bool(self.redis and self.redis.ping())
        except redis.RedisError:
            return False

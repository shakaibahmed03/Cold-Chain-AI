"""Redis cache for slow or paid tool calls (weather API, SOP search)."""
import functools
import json

import redis

from src import config

# Short timeouts: if Redis is down, skip the cache quickly instead of slowing every tool call
_redis = redis.Redis.from_url(
    config.REDIS_URL, decode_responses=True, socket_timeout=1, socket_connect_timeout=1
)

# Tool results that are errors; never cache these so the next call retries the real service
ERRORS = ("Weather API error", "SOP search error")


# Decorator: reuse a tool's result for `ttl` seconds when it's called with the same arguments
def redis_cache(prefix: str, ttl: int):
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            # The key is the tool name plus its exact inputs, e.g. weather:[[], {"latitude": 33.77, ...}]
            key = f"{prefix}:{json.dumps([args, kwargs], sort_keys=True)}"
            try:
                if (hit := _redis.get(key)) is not None:
                    _redis.incr(f"stats:{prefix}:hits")
                    return hit
                _redis.incr(f"stats:{prefix}:misses")
            except redis.RedisError:
                return fn(*args, **kwargs)  # Redis is down: answer without the cache

            result = fn(*args, **kwargs)
            if not result.startswith(ERRORS):
                _redis.set(key, result, ex=ttl)  # ex = expire after ttl seconds
            return result
        return inner
    return wrap

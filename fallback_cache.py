from functools import wraps
from time import time


class Cache:
    def __init__(self, app=None):
        self._store = {}
        self.app = app

    def cached(self, timeout=300, key_prefix=None):
        def decorator(func):
            cache_key = key_prefix or f"{func.__module__}.{func.__name__}"

            @wraps(func)
            def wrapper(*args, **kwargs):
                now = time()
                entry = self._store.get(cache_key)
                if entry and entry["expires_at"] > now:
                    return entry["value"]

                value = func(*args, **kwargs)
                self._store[cache_key] = {
                    "value": value,
                    "expires_at": now + timeout,
                }
                return value

            return wrapper

        return decorator

    def clear(self):
        self._store.clear()

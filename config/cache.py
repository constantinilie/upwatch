"""Cache service for the business layer (the lab's MemoryCacheService / ICache).

Wraps Django's cache backend (settings.CACHES). Services get it through the DI container and use
`get_or_set` to read from the cache or, on a miss, from the database; every write that changes a
cached entity calls `remove` / `remove_by_prefix`.
"""
import logging

from django.core.cache import cache as default_cache
from django.db import transaction

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 10 * 60  # seconds
_MISSING = object()


class CacheService:
    def __init__(self, backend=default_cache, timeout=DEFAULT_TIMEOUT):
        self.backend = backend
        self.timeout = timeout

    def key(self, prefix, *parts):
        """A key in a group that remove_by_prefix can drop at once: <prefix>:<generation>:<parts>.

        The backend cannot list its keys, so each prefix has a generation number; bumping it makes every
        old key of the group unreachable (they then expire by timeout).
        """
        generation = self.backend.get_or_set(f"generation:{prefix}", 1, None)
        return ":".join([prefix, str(generation), *map(str, parts)])

    def get(self, key, default=None):
        return self.backend.get(key, default)

    def set(self, key, value, timeout=None):
        if value is None:  # None means "not cached" in get_or_set
            return
        self.backend.set(key, value, timeout or self.timeout)

    def is_set(self, key):
        return self.backend.has_key(key)

    def get_or_set(self, key, load, timeout=None):
        """The value from the cache; on a miss, load() reads it (from the database) and it is cached."""
        value = self.backend.get(key, _MISSING)
        if value is not _MISSING:
            logger.debug("Cache hit: %s", key)
            return value
        logger.debug("Cache miss: %s", key)
        value = load()
        self.set(key, value, timeout)
        return value

    def remove(self, key):
        """Drops the key now and again after the current transaction commits, so a request that reads
        before the commit cannot put the old value back."""
        self.backend.delete(key)
        transaction.on_commit(lambda: self.backend.delete(key))
        logger.debug("Cache remove: %s", key)

    def remove_by_prefix(self, prefix):
        def bump():
            try:
                self.backend.incr(f"generation:{prefix}")
            except ValueError:  # the generation key expired or was never set
                self.backend.set(f"generation:{prefix}", 2, None)

        bump()
        transaction.on_commit(bump)
        logger.info("Cache cleared for prefix: %s", prefix)

    def clear(self):
        self.backend.clear()
        logger.info("Cache cleared")

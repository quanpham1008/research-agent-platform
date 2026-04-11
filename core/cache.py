"""Simple TTL cache for HTTP GET deduplication (in-process)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class TTLCache:
    ttl_seconds: int = 3600
    _store: dict[str, tuple[float, str]] = field(default_factory=dict)

    def get(self, key: str) -> str | None:
        now = time.monotonic()
        item = self._store.get(key)
        if not item:
            return None
        exp, val = item
        if exp < now:
            del self._store[key]
            return None
        return val

    def set(self, key: str, value: str) -> None:
        exp = time.monotonic() + self.ttl_seconds
        self._store[key] = (exp, value)

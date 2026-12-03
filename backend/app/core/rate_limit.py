"""Small in-process fixed-window rate limiter.

Suitable for a single-worker development deployment and for login brute-force
protection. Multi-worker production deployments should swap this for Redis-backed
limiting; the interface is intentionally tiny so that change is isolated.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


@dataclass
class _Window:
    count: int = 0
    reset_at: float = 0.0


@dataclass
class MemoryRateLimiter:
    limit: int
    window_seconds: int
    _windows: dict[str, _Window] = field(default_factory=dict, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def hit(self, key: str) -> tuple[bool, int]:
        """Register one attempt; return (allowed, retry_after_seconds)."""

        now = time.monotonic()
        with self._lock:
            window = self._windows.get(key)
            if window is None or window.reset_at <= now:
                window = _Window(reset_at=now + self.window_seconds)
                self._windows[key] = window
            window.count += 1
            retry_after = max(0, int(window.reset_at - now))
            return window.count <= self.limit, retry_after

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._windows.clear()
            else:
                self._windows.pop(key, None)

    def blocked(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            window = self._windows.get(key)
            return bool(window and window.reset_at > now and window.count > self.limit)

"""Small in-process token bucket, keyed by client address."""

import math
import os
import threading
import time


class TokenBucket:
    MAX_KEYS = 4096

    def __init__(self, capacity: int, period: float, clock=time.monotonic):
        self.capacity = float(capacity)
        self.rate = capacity / period
        self.clock = clock
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def _tokens(self, key: str, now: float) -> float:
        tokens, updated = self._buckets.get(key, (self.capacity, now))
        return min(self.capacity, tokens + (now - updated) * self.rate)

    def retry_after(self, key: str) -> int:
        """Seconds until a token is available; 0 if one is available now."""

        with self._lock:
            tokens = self._tokens(key, self.clock())
        return 0 if tokens >= 1 else max(1, math.ceil((1 - tokens) / self.rate))

    def consume(self, key: str) -> int:
        """Take a token. Returns 0 on success, else seconds to wait."""

        with self._lock:
            now = self.clock()
            tokens = self._tokens(key, now)
            if tokens < 1:
                return max(1, math.ceil((1 - tokens) / self.rate))
            if len(self._buckets) >= self.MAX_KEYS and key not in self._buckets:
                self._buckets.pop(next(iter(self._buckets)))
            self._buckets[key] = (tokens - 1, now)
            return 0


def bucket_from_env(name: str, default: str) -> TokenBucket | None:
    """Parse ``<requests>/<seconds>``; ``0`` or ``off`` disables the limit."""

    value = os.environ.get(name, default).strip().lower()
    if value in {"0", "off", ""}:
        return None
    try:
        capacity, period = value.split("/", 1)
        capacity, period = int(capacity), float(period)
        if capacity <= 0 or period <= 0:
            raise ValueError
    except ValueError:
        raise ValueError(f"{name} must look like '30/60' or 'off'") from None
    return TokenBucket(capacity, period)

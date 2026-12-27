"""Sliding window rate. The caller supplies the time, so tests never sleep."""

from dataclasses import dataclass
from heapq import heappop, heappush

from .models import Event


@dataclass(frozen=True, slots=True)
class WindowStats:
    count: int  # events in the window
    total: float  # sum of their values
    rate: float  # total per second


class SlidingWindow:
    """Tracks events in the interval (now - size, now]."""

    def __init__(self, size: float) -> None:
        if not size > 0:
            raise ValueError("size must be positive")
        self.size = size
        self._pending: list[tuple[float, float]] = []  # not yet counted
        self._active: list[tuple[float, float]] = []  # inside the window
        self._total = 0.0
        self._now = float("-inf")

    def add(self, event: Event) -> None:
        """Accept events in any order."""
        heappush(self._pending, (event.timestamp, event.value))

    def stats(self, now: float) -> WindowStats:
        if now < self._now:
            raise ValueError("time must not go backwards")
        self._now = now

        # Bring in events whose time has arrived
        while self._pending and self._pending[0][0] <= now:
            item = heappop(self._pending)
            heappush(self._active, item)
            self._total += item[1]

        # Drop events that are too old
        while self._active and self._active[0][0] <= now - self.size:
            self._total -= heappop(self._active)[1]

        if not self._active:
            self._total = 0.0  # clear floating point leftovers

        return WindowStats(len(self._active), self._total, self._total / self.size)
